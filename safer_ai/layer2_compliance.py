
"""
Layer 2: I screen incoming payments for sanctions, PEPs, LEI validity,
and FATF Travel Rule requirements.

Important rule:
I always block a sanctioned party. No configuration or flag can override this.
"""

# I use this import to support modern Python type annotations.
from __future__ import annotations

# I use csv to read compliance records stored in CSV files.
import csv

# I use dataclass to create a class for storing compliance results.
# field helps me define default values for attributes.
from dataclasses import dataclass, field

# I use functools to cache frequently loaded compliance records.
import functools

# I use logging to record warnings and debugging information.
import logging

# I use Optional to indicate that a value can also be None.
from typing import Optional

# I import TransactionRequest because Layer 2 receives validated
# transaction information from Layer 1.
from safer_ai.layer1_input import TransactionRequest

# I import ROOT_DIR to locate project files.
# I import load_config to read configuration from YAML files.
from safer_ai.utils import ROOT_DIR, load_config


# I create a logger to record messages from this module.
logger = logging.getLogger(__name__)


@dataclass
class ComplianceResult:
    """
    I use this class to store the final result of compliance screening.

    It tells me whether a transaction passed, which checks found problems,
    and why the transaction was rejected or flagged.
    """

    # I store whether the transaction passed all mandatory compliance checks.
    passed: bool

    # I store explanations for blocks, failures, or warnings.
    # I use an empty list if there are no reasons initially.
    reasons: list[str] = field(default_factory=list)

    # I store whether a sanctioned person, entity, or jurisdiction was found.
    # False means no sanctions match has been detected.
    sanctions_hit: bool = False

    # I store whether the sender or receiver matched a PEP record.
    pep_hit: bool = False

    # I store whether the supplied LEI is valid.
    # True is the default when no LEI is provided.
    lei_valid: bool = True

    # I store whether the required FATF Travel Rule information is complete.
    fatf_complete: bool = True


@functools.lru_cache(maxsize=1)
def _load_sanctions_records() -> list[dict[str, str]]:
    """
    I use this function to load sanctioned people and organizations
    from the sanctions.csv file.

    I cache the result so I do not repeatedly read the same file.
    """

    # I build the path to the sanctions database inside the project.
    path = ROOT_DIR / "data" / "compliance" / "sanctions.csv"

    # I check whether the sanctions file actually exists.
    if not path.is_file():

        # I record a warning if the sanctions database is missing.
        logger.warning("Sanctions file not found at %s", path)

        # I return an empty list because no records could be loaded.
        return []

    # I create an empty list to store all sanctions records.
    records: list[dict[str, str]] = []

    # I open the CSV file in read mode using UTF-8 encoding.
    with open(path, "r", encoding="utf-8") as f:

        # I use DictReader to read each CSV row as a dictionary.
        # The column names become dictionary keys.
        reader = csv.DictReader(f)

        # I process every record in the sanctions file.
        for row in reader:

            # I remove unnecessary spaces from column names and values.
            # I replace empty or missing values with an empty string.
            records.append({k.strip(): (v.strip() if v else "") for k, v in row.items()})

    # I return all loaded sanctions records.
    return records


@functools.lru_cache(maxsize=1)
def _load_pep_records() -> list[dict[str, str]]:
    """
    I use this function to load Politically Exposed Person (PEP) records
    from the pep.csv file.

    I cache the records to avoid reading the same file repeatedly.
    """

    # I build the path to the PEP database.
    path = ROOT_DIR / "data" / "compliance" / "pep.csv"

    # I check whether the PEP database exists.
    if not path.is_file():

        # I record a warning if the file is missing.
        logger.warning("PEP file not found at %s", path)

        # I return an empty list because there are no records to load.
        return []

    # I create a list to store PEP records.
    records: list[dict[str, str]] = []

    # I open the PEP CSV file for reading.
    with open(path, "r", encoding="utf-8") as f:

        # I read each CSV row as a dictionary.
        reader = csv.DictReader(f)

        # I go through every PEP record.
        for row in reader:

            # I clean spaces from the column names and values.
            records.append({k.strip(): (v.strip() if v else "") for k, v in row.items()})

    # I return the loaded PEP records.
    return records


@functools.lru_cache(maxsize=1)
def _load_lei_valid_set() -> set[str]:
    """
    I use this function to load valid and active LEI codes.

    I store the codes in a set so I can quickly check whether
    a transaction's LEI exists in the loaded records.
    """

    # I build the path to the LEI validation CSV file.
    path = ROOT_DIR / "data" / "compliance" / "lei_valid.csv"

    # I check whether the LEI database exists.
    if not path.is_file():

        # I record a warning if the LEI file is missing.
        logger.warning("LEI file not found at %s", path)

        # I return an empty set because no valid LEIs could be loaded.
        return set()

    # I create an empty set to store valid LEI codes.
    valid_leis: set[str] = set()

    # I open the LEI CSV file.
    with open(path, "r", encoding="utf-8") as f:

        # I read each row as a dictionary.
        reader = csv.DictReader(f)

        # I check every LEI record.
        for row in reader:

            # I read the LEI code, remove spaces, and convert it to uppercase.
            lei = row.get("lei", "").strip().upper()

            # I read the LEI status and convert it to uppercase.
            status = row.get("status", "").strip().upper()

            # I accept the LEI if it has a code and its status is ACTIVE.
            # I also accept it when the status field is empty.
            if lei and (status == "ACTIVE" or not status):

                # I add the accepted LEI code to my set.
                valid_leis.add(lei)

    # I return all accepted LEI codes.
    return valid_leis


@functools.lru_cache(maxsize=1)
def _load_fatf_black_list() -> set[str]:
    """
    I use this function to load country codes that are on the
    FATF blacklist from corridors.yaml.

    I use a default list if the configuration cannot be loaded.
    """

    try:
        # I load the corridor configuration from the YAML file.
        cfg = load_config("config/corridors.yaml")

        # I read the FATF blacklist from the configuration.
        # If it is missing, I use KP, IR, and MM as default codes.
        black_list = cfg.get("fatf_black_list", ["KP", "IR", "MM"])

        # I clean every country code and convert it to uppercase.
        # I use a set to make membership checks efficient.
        return {str(c).strip().upper() for c in black_list}

    except Exception as exc:

        # I record a warning if the configuration cannot be loaded.
        logger.warning("Failed loading fatf_black_list from corridors config: %s", exc)

        # I return the default blacklist as a fallback.
        return {"KP", "IR", "MM"}


def run_compliance(tx: TransactionRequest) -> ComplianceResult:
    """
    I use this function to perform all Layer 2 compliance checks.

    I check:
    1. Sanctions and FATF-blacklisted jurisdictions.
    2. Politically Exposed Persons (PEPs).
    3. Legal Entity Identifier (LEI).
    4. FATF Travel Rule information.

    I always block detected sanctions matches.
    """

    # I create an empty list to store compliance messages.
    reasons: list[str] = []

    # I initially assume that no sanctions match has been found.
    sanctions_hit = False

    # I initially assume that no PEP match has been found.
    pep_hit = False

    # I initially assume that the LEI check is valid.
    lei_valid = True

    # I initially assume that FATF information is complete.
    fatf_complete = True

    # ---------------------------------------------------------
    # 1. FATF BLACKLIST JURISDICTION CHECK
    # ---------------------------------------------------------

    # I load the list of prohibited country codes.
    black_list = _load_fatf_black_list()

    # I convert the sender's country code to uppercase.
    sender_jur = tx.sender_jurisdiction.upper()

    # I convert the receiver's country code to uppercase.
    receiver_jur = tx.receiver_jurisdiction.upper()

    # I check whether either country appears in the blacklist.
    if sender_jur in black_list or receiver_jur in black_list:

        # I mark the transaction as a sanctions-related hit.
        sanctions_hit = True

        # I identify which country caused the blacklist match.
        hit_jur = sender_jur if sender_jur in black_list else receiver_jur

        # I add an explanation for blocking the transaction.
        reasons.append(
            f"FATF blacklisted jurisdiction block: {hit_jur} is prohibited from financial transmission"
        )

    # ---------------------------------------------------------
    # 2. ENTITY / NAME SANCTIONS SCREENING
    # ---------------------------------------------------------

    # I load the sanctions database.
    sanctions_records = _load_sanctions_records()

    # I prepare the transaction fields that I want to compare
    # against the names, IDs, aliases, and wallet addresses in the database.
    test_terms = [
        ("sender_id", tx.sender_id),
        ("receiver_id", tx.receiver_id),
        ("originator_name", tx.originator_name),
        ("beneficiary_name", tx.beneficiary_name),
    ]

    # I check every record in the sanctions database.
    for record in sanctions_records:

        # I read the sanctioned entity's name and convert it to lowercase.
        target_name = record.get("name", "").lower()

        # I read the sanctioned entity's ID and convert it to lowercase.
        target_id = record.get("entity_id", "").lower()

        # I split the aliases using | and clean each alias.
        aliases = [a.strip().lower() for a in record.get("aliases", "").split("|") if a.strip()]

        # I split and clean all wallet addresses linked to the entity.
        wallets = [
            w.strip().lower() for w in record.get("wallet_addresses", "").split("|") if w.strip()
        ]

        # I read the explanation for why this entity was sanctioned.
        reason_desc = record.get("reason", "Sanctioned Entity")

        # I create a list containing the main name and all aliases.
        all_target_strings = [target_name] + aliases

        # I also include the entity ID if it is available.
        if target_id:
            all_target_strings.append(target_id)

        # I include the entity's wallet addresses in the search list.
        all_target_strings.extend(wallets)

        # I compare each transaction field with the sanctions information.
        for field_name, term_val in test_terms:

            # I clean the transaction value and convert it to lowercase.
            val_clean = term_val.strip().lower()

            # I skip the comparison if the transaction value is empty.
            if not val_clean:
                continue

            # I compare the transaction value with every sanctions entry.
            for s_target in all_target_strings:

                # I skip empty names, IDs, aliases, or wallet addresses.
                if not s_target:
                    continue

                # I check whether one string appears inside the other.
                # This is substring matching, not exact matching.
                if (s_target in val_clean) or (val_clean in s_target and len(val_clean) >= 4):

                    # I mark the transaction as having a sanctions match.
                    sanctions_hit = True

                    # I create a message explaining which field matched.
                    msg = (
                        f"Sanctions hit on {field_name} ('{term_val}') "
                        f"matching '{record.get('name')}' ({reason_desc})"
                    )

                    # I add the message only if it is not already present.
                    if msg not in reasons:
                        reasons.append(msg)

                    # I stop checking other strings for this transaction field
                    # because I have already found a match for it.
                    break

    # ---------------------------------------------------------
    # 3. PEP SCREENING
    # ---------------------------------------------------------

    # I load the Politically Exposed Person records.
    pep_records = _load_pep_records()

    # I prepare the sender's and receiver's names for PEP comparison.
    pep_test_names = [
        ("originator_name", tx.originator_name.strip().lower()),
        ("beneficiary_name", tx.beneficiary_name.strip().lower()),
    ]

    # I compare the transaction names with every PEP record.
    for record in pep_records:

        # I read the PEP's name and convert it to lowercase.
        p_name = record.get("name", "").lower()

        # I read the person's political or official position.
        position = record.get("position", "Official")

        # I read the country associated with the PEP record.
        country = record.get("country", "")

        # I skip the record if it does not contain a name.
        if not p_name:
            continue

        # I compare the originator and beneficiary names with this PEP.
        for field_name, name_val in pep_test_names:

            # I skip the comparison if the transaction name is empty.
            if not name_val:
                continue

            # I check whether the PEP name and transaction name
            # contain one another.
            if (p_name in name_val) or (name_val in p_name and len(name_val) >= 4):

                # I mark the transaction as having a PEP match.
                pep_hit = True

                # I create a message explaining the PEP match.
                msg = (
                    f"PEP Advisory on {field_name} ('{name_val}'): "
                    f"Identified as {record.get('name')} ({position}, {country})"
                )

                # I add the advisory message only if it is not already present.
                if msg not in reasons:
                    reasons.append(msg)

    # ---------------------------------------------------------
    # 4. LEI VALIDATION
    # ---------------------------------------------------------

    # I check whether the transaction contains an LEI.
    if tx.lei:

        # I clean the LEI and convert it to uppercase.
        lei_code = tx.lei.strip().upper()

        # I load the set of valid LEI codes.
        valid_leis = _load_lei_valid_set()

        # I check whether the transaction's LEI exists in the valid LEI set.
        if lei_code not in valid_leis:

            # I mark the LEI as invalid if it is not found.
            lei_valid = False

            # I add an explanation for the failed LEI check.
            reasons.append(f"LEI validation failed: '{tx.lei}' not active in GLEIF registry")

    # ---------------------------------------------------------
    # 5. FATF TRAVEL RULE COMPLETENESS CHECK
    # ---------------------------------------------------------

    # I perform the Travel Rule information check for payments of $1,000 or more.
    if tx.amount >= 1000.0:

        # I create a list to store required fields that are missing.
        missing_fatf: list[str] = []

        # I check whether the originator's name is available.
        if not tx.originator_name:
            missing_fatf.append("originator_name")

        # I check whether the originator's address is available.
        if not tx.originator_address:
            missing_fatf.append("originator_address")

        # I check whether the beneficiary's name is available.
        if not tx.beneficiary_name:
            missing_fatf.append("beneficiary_name")

        # I check whether the beneficiary's address is available.
        if not tx.beneficiary_address:
            missing_fatf.append("beneficiary_address")

        # I check whether any required Travel Rule information is missing.
        if missing_fatf:

            # I mark the Travel Rule information as incomplete.
            fatf_complete = False

            # I add a message listing all missing required fields.
            reasons.append(
                f"FATF Travel Rule violation (amount >= $1,000 USD): "
                f"missing required fields: {', '.join(missing_fatf)}"
            )

    # ---------------------------------------------------------
    # 6. FINAL COMPLIANCE DECISION
    # ---------------------------------------------------------

    # I decide whether the transaction can pass compliance.
    #
    # I reject the transaction if:
    # - A sanctions match was found.
    # - Required FATF information is missing.
    # - A supplied LEI is invalid.
    #
    # A PEP match alone does not cause rejection in this implementation.
    passed = (not sanctions_hit) and fatf_complete and lei_valid

    # I add a success message when no issues were found and the transaction passed.
    if not reasons and passed:
        reasons.append("All compliance screening checks passed successfully")

    # I create and return the final compliance result.
    return ComplianceResult(

        # I store whether the transaction passed all mandatory checks.
        passed=passed,

        # I store all explanations and warning messages.
        reasons=reasons,

        # I store whether a sanctions match was found.
        sanctions_hit=sanctions_hit,

        # I store whether a PEP match was found.
        pep_hit=pep_hit,

        # I store whether the LEI validation passed.
        lei_valid=lei_valid,

        # I store whether the FATF information was complete.
        fatf_complete=fatf_complete,
    )

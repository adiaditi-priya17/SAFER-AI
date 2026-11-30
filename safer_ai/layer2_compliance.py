"""
Layer 2: Real-time compliance screening (Sanctions, PEP, LEI, and FATF Travel Rule).

SANCTIONED PARTY IS ALWAYS BLOCKED — no flags or configuration can override this.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import functools
import logging
from typing import Optional

from safer_ai.layer1_input import TransactionRequest
from safer_ai.utils import ROOT_DIR, load_config

logger = logging.getLogger(__name__)


@dataclass
class ComplianceResult:
    """
    Structured outcome of the Layer 2 compliance screening.

    Attributes:
        passed: True if transaction passes all mandatory gates, False if blocked.
        reasons: List of explanatory strings for rejections or warnings.
        sanctions_hit: True if sender, receiver, originator, or jurisdiction is sanctioned.
        pep_hit: True if originator or beneficiary is a Politically Exposed Person.
        lei_valid: True if LEI is valid or not provided.
        fatf_complete: True if mandatory FATF Travel Rule information is complete.
    """

    passed: bool
    reasons: list[str] = field(default_factory=list)
    sanctions_hit: bool = False
    pep_hit: bool = False
    lei_valid: bool = True
    fatf_complete: bool = True


@functools.lru_cache(maxsize=1)
def _load_sanctions_records() -> list[dict[str, str]]:
    """Load and cache sanctions list from data/compliance/sanctions.csv."""
    path = ROOT_DIR / "data" / "compliance" / "sanctions.csv"
    if not path.is_file():
        logger.warning("Sanctions file not found at %s", path)
        return []

    records: list[dict[str, str]] = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append({k.strip(): (v.strip() if v else "") for k, v in row.items()})
    return records


@functools.lru_cache(maxsize=1)
def _load_pep_records() -> list[dict[str, str]]:
    """Load and cache PEP list from data/compliance/pep.csv."""
    path = ROOT_DIR / "data" / "compliance" / "pep.csv"
    if not path.is_file():
        logger.warning("PEP file not found at %s", path)
        return []

    records: list[dict[str, str]] = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append({k.strip(): (v.strip() if v else "") for k, v in row.items()})
    return records


@functools.lru_cache(maxsize=1)
def _load_lei_valid_set() -> set[str]:
    """Load and cache active LEI codes from data/compliance/lei_valid.csv."""
    path = ROOT_DIR / "data" / "compliance" / "lei_valid.csv"
    if not path.is_file():
        logger.warning("LEI file not found at %s", path)
        return set()

    valid_leis: set[str] = set()
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            lei = row.get("lei", "").strip().upper()
            status = row.get("status", "").strip().upper()
            if lei and (status == "ACTIVE" or not status):
                valid_leis.add(lei)
    return valid_leis


@functools.lru_cache(maxsize=1)
def _load_fatf_black_list() -> set[str]:
    """Load and cache FATF blacklisted country codes from config/corridors.yaml."""
    try:
        cfg = load_config("config/corridors.yaml")
        black_list = cfg.get("fatf_black_list", ["KP", "IR", "MM"])
        return {str(c).strip().upper() for c in black_list}
    except Exception as exc:
        logger.warning("Failed loading fatf_black_list from corridors config: %s", exc)
        return {"KP", "IR", "MM"}


def run_compliance(tx: TransactionRequest) -> ComplianceResult:
    """
    Screen payment instruction against Sanctions, PEP, LEI, and FATF requirements.

    Rule Enforcement:
    1. Sanctioned Party / Blacklisted Country: IMMEDIATE HARD BLOCK.
       Cannot be bypassed by any configuration or flag.
    2. PEP Match: Warning logged, but passed remains True unless sanctioned.
    3. Invalid LEI: If LEI provided and not recognized, fail compliance.
    4. FATF Travel Rule: If amount >= 1000 USD, addresses and names must be populated.

    Args:
        tx: Incoming TransactionRequest.

    Returns:
        ComplianceResult detailing pass/fail state and reasons.
    """
    reasons: list[str] = []
    sanctions_hit = False
    pep_hit = False
    lei_valid = True
    fatf_complete = True

    # 1. FATF Blacklist Jurisdiction Check (Hard Sanctions Gate)
    black_list = _load_fatf_black_list()
    sender_jur = tx.sender_jurisdiction.upper()
    receiver_jur = tx.receiver_jurisdiction.upper()

    if sender_jur in black_list or receiver_jur in black_list:
        sanctions_hit = True
        hit_jur = sender_jur if sender_jur in black_list else receiver_jur
        reasons.append(
            f"FATF blacklisted jurisdiction block: {hit_jur} is prohibited from financial transmission"
        )

    # 2. Entity / Name Sanctions Screening (OFAC/UN/EU)
    sanctions_records = _load_sanctions_records()
    test_terms = [
        ("sender_id", tx.sender_id),
        ("receiver_id", tx.receiver_id),
        ("originator_name", tx.originator_name),
        ("beneficiary_name", tx.beneficiary_name),
    ]

    for record in sanctions_records:
        target_name = record.get("name", "").lower()
        target_id = record.get("entity_id", "").lower()
        aliases = [a.strip().lower() for a in record.get("aliases", "").split("|") if a.strip()]
        wallets = [
            w.strip().lower() for w in record.get("wallet_addresses", "").split("|") if w.strip()
        ]
        reason_desc = record.get("reason", "Sanctioned Entity")

        all_target_strings = [target_name] + aliases
        if target_id:
            all_target_strings.append(target_id)
        all_target_strings.extend(wallets)

        for field_name, term_val in test_terms:
            val_clean = term_val.strip().lower()
            if not val_clean:
                continue

            # Substring matching in both directions
            for s_target in all_target_strings:
                if not s_target:
                    continue
                if (s_target in val_clean) or (val_clean in s_target and len(val_clean) >= 4):
                    sanctions_hit = True
                    msg = (
                        f"Sanctions hit on {field_name} ('{term_val}') "
                        f"matching '{record.get('name')}' ({reason_desc})"
                    )
                    if msg not in reasons:
                        reasons.append(msg)
                    break

    # 3. PEP Screening (Politically Exposed Persons)
    pep_records = _load_pep_records()
    pep_test_names = [
        ("originator_name", tx.originator_name.strip().lower()),
        ("beneficiary_name", tx.beneficiary_name.strip().lower()),
    ]

    for record in pep_records:
        p_name = record.get("name", "").lower()
        position = record.get("position", "Official")
        country = record.get("country", "")
        if not p_name:
            continue

        for field_name, name_val in pep_test_names:
            if not name_val:
                continue
            if (p_name in name_val) or (name_val in p_name and len(name_val) >= 4):
                pep_hit = True
                msg = (
                    f"PEP Advisory on {field_name} ('{name_val}'): "
                    f"Identified as {record.get('name')} ({position}, {country})"
                )
                if msg not in reasons:
                    reasons.append(msg)

    # 4. LEI Validation
    if tx.lei:
        lei_code = tx.lei.strip().upper()
        valid_leis = _load_lei_valid_set()
        if lei_code not in valid_leis:
            lei_valid = False
            reasons.append(f"LEI validation failed: '{tx.lei}' not active in GLEIF registry")

    # 5. FATF Travel Rule Completeness (Threshold >= $1,000 USD)
    if tx.amount >= 1000.0:
        missing_fatf: list[str] = []
        if not tx.originator_name:
            missing_fatf.append("originator_name")
        if not tx.originator_address:
            missing_fatf.append("originator_address")
        if not tx.beneficiary_name:
            missing_fatf.append("beneficiary_name")
        if not tx.beneficiary_address:
            missing_fatf.append("beneficiary_address")

        if missing_fatf:
            fatf_complete = False
            reasons.append(
                f"FATF Travel Rule violation (amount >= $1,000 USD): "
                f"missing required fields: {', '.join(missing_fatf)}"
            )

    # Overall pass criteria:
    # Sanctions hit is ALWAYS blocking
    # Missing FATF fields on threshold >= 1000 USD is blocking
    # Invalid LEI is blocking
    # PEP alone does NOT block, but logs an advisory reason
    passed = (not sanctions_hit) and fatf_complete and lei_valid

    if not reasons and passed:
        reasons.append("All compliance screening checks passed successfully")

    return ComplianceResult(
        passed=passed,
        reasons=reasons,
        sanctions_hit=sanctions_hit,
        pep_hit=pep_hit,
        lei_valid=lei_valid,
        fatf_complete=fatf_complete,
    )


"""
I use this module to maintain a cryptographically verifiable,
tamper-evident audit log for SAFER-AI decisions.

Every audit entry is connected to the previous entry using SHA-256 hashing.
This allows me to detect unexpected changes to previously stored records.

I strictly prohibit Personally Identifiable Information (PII) in metadata.
"""

# I enable postponed evaluation of type annotations.
# This allows me to use modern type hints without requiring every referenced
# type to be evaluated immediately.
from __future__ import annotations

# I use asdict() to convert dataclass objects into dictionaries.
# I use dataclass to define structured audit records without manually
# writing repetitive initialization methods.
from dataclasses import asdict, dataclass

# I use datetime to generate timestamps for audit records.
# I use timezone to make sure every timestamp is recorded in UTC.
from datetime import datetime, timezone

# I use hashlib to calculate SHA-256 hashes.
# These hashes help me detect changes in audit records.
import hashlib

# I use json to serialize audit records into JSON format
# and read JSON records back from the audit log file.
import json

# I use logging to record important events, warnings and errors
# without relying on print statements.
import logging

# I use Path to work with file paths in a platform-independent way.
from pathlib import Path

# I use threading to protect audit log operations from simultaneous
# access by multiple threads within this Python process.
import threading

# I use Any for values whose types may vary.
# I use Optional for values that may contain either a particular type or None.
from typing import Any, Optional

# I use UUID generation to give every audit entry a unique identifier.
import uuid

# I import the project's root directory so that I can store the audit log
# in the SAFER-AI project instead of depending on the current working directory.
from safer_ai.utils import ROOT_DIR


# I create a logger for this module so I can record audit-related
# information, errors and warnings in the application's logging system.
logger = logging.getLogger(__name__)


# I use a dataclass to define the structure of one audit log entry.
# Every record follows this same structure, making the audit data consistent.
@dataclass
class AuditEntry:
    """
    I use this class to represent one individual record in the audit trail.

    Each object stores the decision information, its unique ID,
    the previous record's hash, its own hash and supporting metadata.
    """

    # I store a unique identifier for this audit entry.
    entry_id: str

    # I store the time when this audit entry was created, in UTC.
    timestamp: str

    # I store the transaction identifier associated with this decision.
    tx_id: str

    # I store the previous audit entry's hash.
    # For the first record, I use the special value "GENESIS".
    prev_hash: str

    # I store the SHA-256 hash calculated from this entry's contents.
    entry_hash: str

    # I store the decision made by SAFER-AI, such as approve or reject.
    decision: str

    # I store the associated route identifier when one is available.
    # If no route is associated with this entry, I store None.
    route_id: Optional[str]

    # I store additional pseudonymous decision information and evaluation data.
    # I must not place Personally Identifiable Information (PII) here.
    metadata: dict[str, Any]


# I define a helper function to calculate the SHA-256 hash of an audit entry.
# I use the same hashing procedure when creating entries and verifying them.
def compute_entry_hash(entry_dict: dict[str, Any]) -> str:
    """
    I calculate a deterministic SHA-256 hash from the audit entry.

    I deliberately exclude entry_hash from the calculation because
    the hash must be calculated from the entry's contents, not from itself.
    """

    # I create a new dictionary containing every field except entry_hash.
    # This prevents the hash from trying to include its own value.
    content = {k: v for k, v in entry_dict.items() if k != "entry_hash"}

    # I convert the dictionary into a compact JSON string.
    # sort_keys=True keeps dictionary keys in a consistent order.
    # separators=(",", ":") removes unnecessary spaces.
    # This gives the same logical record a consistent serialized representation.
    serialized = json.dumps(content, sort_keys=True, separators=(",", ":"))

    # I convert the JSON string into UTF-8 bytes because SHA-256
    # calculates hashes from bytes rather than directly from Python strings.
    # hexdigest() gives me the final hash as a readable hexadecimal string.
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


# I create the AuditLog class to manage the complete audit log.
# This class handles file initialization, reading, writing and verification.
class AuditLog:
    """
    I use this class as the main interface for the audit logging system.

    It maintains a hash-linked sequence of records on disk and uses
    a thread lock to coordinate operations within this Python process.
    """

    # I initialize the audit log object and decide where its records
    # should be stored.
    def __init__(self, path: Optional[str | Path] = None) -> None:
        """
        I initialize the audit log's file location and thread lock.

        If no custom path is provided, I use the default SAFER-AI data directory.
        """

        # I check whether the caller provided a custom file path.
        if path is None:

            # I use the project's root directory and store the log inside data.
            # The default file is named audit_log.jsonl.
            self.path = ROOT_DIR / "data" / "audit_log.jsonl"

        else:

            # I convert the provided string or Path into a Path object.
            p = Path(path)

            # I use an absolute path directly.
            # For a relative path, I resolve it relative to the project root.
            self.path = p if p.is_absolute() else ROOT_DIR / p

        # I create the parent directory if it does not already exist.
        # parents=True also creates missing parent directories.
        # exist_ok=True prevents an error if the directory already exists.
        self.path.parent.mkdir(parents=True, exist_ok=True)

        # I create a lock to coordinate access to the audit log
        # between threads using this AuditLog instance.
        self._lock = threading.Lock()

    # I define a method to read all valid audit records from the log file.
    def get_all(self) -> list[AuditEntry]:
        """
        I read the JSON-lines file and convert its records into AuditEntry objects.

        I return an empty list when the audit file does not exist.
        """

        # I acquire the lock before reading so another thread using this
        # instance cannot append or read simultaneously.
        with self._lock:

            # I check whether the audit log file actually exists.
            if not self.path.is_file():

                # I return an empty list because there are no stored records.
                return []

            # I create a list to hold the successfully parsed audit entries.
            entries: list[AuditEntry] = []

            # I open the audit file in read mode using UTF-8 encoding.
            with open(self.path, "r", encoding="utf-8") as f:

                # I read the file line by line.
                # enumerate(..., start=1) gives me human-readable line numbers.
                for line_idx, line in enumerate(f, start=1):

                    # I remove leading and trailing whitespace from the line.
                    line_str = line.strip()

                    # I skip empty lines because they do not contain records.
                    if not line_str:
                        continue

                    try:

                        # I convert the JSON text into a Python dictionary.
                        record = json.loads(line_str)

                        # I reconstruct an AuditEntry object from the dictionary.
                        # Required fields are accessed directly.
                        # Optional route_id and metadata fields use defaults.
                        entries.append(
                            AuditEntry(
                                entry_id=record["entry_id"],
                                timestamp=record["timestamp"],
                                tx_id=record["tx_id"],
                                prev_hash=record["prev_hash"],
                                entry_hash=record["entry_hash"],
                                decision=record["decision"],
                                route_id=record.get("route_id"),
                                metadata=record.get("metadata", {}),
                            )
                        )

                    except Exception as exc:

                        # I log the line number and error when a record
                        # cannot be parsed, so I can investigate corrupted data.
                        logger.error(
                            "Corrupted JSON line %d in audit log %s: %s",
                            line_idx,
                            self.path,
                            exc,
                        )

            # I return all records that were successfully parsed.
            return entries

    # I define append() to create and permanently add a new audit entry.
    def append(
        self,
        tx_id: str,
        decision: str,
        route_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuditEntry:
        """
        I append a new audit entry to the hash chain.

        I connect the new record to the previous record using its SHA-256 hash
        and return the newly created AuditEntry object.
        """

        # I make a shallow copy of the supplied metadata.
        # This prevents the top-level dictionary from being shared directly
        # with the caller.
        # If no metadata is provided, I start with an empty dictionary.
        safe_metadata = metadata.copy() if metadata else {}

        # I acquire the lock before inspecting the previous record
        # and writing the new one, so operations through this instance
        # do not interleave with each other.
        with self._lock:

            # I initially assume this is the first record in the chain.
            # The first record always points to the GENESIS marker.
            prev_hash = "GENESIS"

            # I check whether the log file exists and contains data.
            if self.path.is_file() and self.path.stat().st_size > 0:

                # I open the existing audit file in read mode.
                with open(self.path, "r", encoding="utf-8") as f:

                    # I use this variable to remember the last non-empty line.
                    last_line = ""

                    # I scan through the file to find its last non-empty line.
                    for line in f:
                        stripped = line.strip()

                        # I update last_line whenever I find a non-empty line.
                        if stripped:
                            last_line = stripped

                    # I only try to parse the previous record if a line was found.
                    if last_line:
                        try:

                            # I convert the last JSON line into a dictionary.
                            last_record = json.loads(last_line)

                            # I use the previous record's stored hash
                            # as the link for the new record.
                            # If the hash field is missing, I fall back to GENESIS.
                            prev_hash = last_record.get("entry_hash", "GENESIS")

                        except Exception as exc:

                            # I log an error if the last record cannot be parsed.
                            logger.error(
                                "Failed reading last record from audit log: %s", exc
                            )

            # I generate a unique ID for this audit record.
            # uuid4() creates a random UUID, and hex gives its hexadecimal form.
            # I keep only the first 12 hexadecimal characters and add the aud_ prefix.
            entry_id = f"aud_{uuid.uuid4().hex[:12]}"

            # I record the current UTC time in ISO 8601 string format.
            # UTC keeps timestamps consistent across different time zones.
            timestamp = datetime.now(timezone.utc).isoformat()

            # I create a dictionary containing all the new record's information.
            # I do not include entry_hash yet because I need to calculate it first.
            raw_dict: dict[str, Any] = {
                "entry_id": entry_id,
                "timestamp": timestamp,
                "tx_id": tx_id,
                "prev_hash": prev_hash,
                "decision": decision,
                "route_id": route_id,
                "metadata": safe_metadata,
            }

            # I calculate the SHA-256 hash of the record's contents.
            # compute_entry_hash() automatically excludes entry_hash.
            entry_hash = compute_entry_hash(raw_dict)

            # I add the calculated hash to the dictionary after computing it.
            raw_dict["entry_hash"] = entry_hash

            # I create the structured AuditEntry object that represents
            # the newly generated record in Python.
            entry = AuditEntry(
                entry_id=entry_id,
                timestamp=timestamp,
                tx_id=tx_id,
                prev_hash=prev_hash,
                entry_hash=entry_hash,
                decision=decision,
                route_id=route_id,
                metadata=safe_metadata,
            )

            # I convert the dataclass into a dictionary and serialize it
            # as compact JSON so I can store it in the JSON-lines file.
            line_str = json.dumps(asdict(entry), separators=(",", ":"))

            # I open the file in append mode so existing audit records
            # are preserved and the new record is added at the end.
            with open(self.path, "a", encoding="utf-8") as f:

                # I write exactly one JSON record followed by a newline.
                # This is the JSON Lines (JSONL) storage format.
                f.write(line_str + "\n")

            # I log a debug message after writing the new audit record.
            logger.debug(
                "Appended audit entry %s for tx %s (decision: %s)",
                entry_id,
                tx_id,
                decision,
            )

            # I return the newly created audit record to the caller.
            return entry

    # I define verify_chain() to check whether the stored audit records
    # still form a valid SHA-256 hash chain.
    def verify_chain(self) -> tuple[bool, list[str]]:
        """
        I verify both the contents and predecessor links of every audit record.

        I return:
        - True and an empty list when every parsed record passes verification.
        - False and a list of entry IDs when verification detects problems.
        """

        # I load all successfully parsed audit entries from the file.
        entries = self.get_all()

        # I consider an empty audit log valid because it has no records to check.
        if not entries:
            return True, []

        # I create a list to collect IDs of entries that fail verification.
        tampered_ids: list[str] = []

        # I expect the first record to link to the GENESIS marker.
        expected_prev_hash = "GENESIS"

        # I inspect each audit entry in chronological file order.
        for entry in entries:

            # I initially assume that the current record is valid.
            is_entry_valid = True

            # I convert the AuditEntry dataclass into a dictionary
            # so I can pass its contents to the hashing function.
            entry_dict = asdict(entry)

            # CHECK 1:
            # I verify that the current record points to the expected
            # previous record's hash.
            if entry.prev_hash != expected_prev_hash:

                # I log a warning if the predecessor link is incorrect.
                logger.warning(
                    "Prev hash mismatch on entry %s: got %s, expected %s",
                    entry.entry_id,
                    entry.prev_hash,
                    expected_prev_hash,
                )

                # I mark the current entry as invalid.
                is_entry_valid = False

            # CHECK 2:
            # I recalculate the current record's hash from its contents.
            computed = compute_entry_hash(entry_dict)

            # I compare the newly calculated hash with the stored hash.
            if entry.entry_hash != computed:

                # I log a warning if the stored hash does not match the
                # hash calculated from the current record's contents.
                logger.warning(
                    "Content hash mismatch on entry %s: got %s, computed %s",
                    entry.entry_id,
                    entry.entry_hash,
                    computed,
                )

                # I mark the current entry as invalid.
                is_entry_valid = False

            # I collect the current record's ID if either check failed.
            if not is_entry_valid:
                tampered_ids.append(entry.entry_id)

            # I update the expected predecessor hash for the next iteration.
            # The next entry must point to this entry's stored hash.
            expected_prev_hash = entry.entry_hash

        # I return the final verification result and the IDs of invalid entries.
        # The chain is valid only when no parsed entry failed either check.
        return len(tampered_ids) == 0, tampered_ids

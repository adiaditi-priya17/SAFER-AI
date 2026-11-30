"""
Cryptographically verifiable, tamper-evident audit log for SAFER-AI decisions.

Each entry is linked to its predecessor via SHA-256 chaining.
Personal Identifiable Information (PII) is strictly prohibited from metadata.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import threading
from typing import Any, Optional
import uuid

from safer_ai.utils import ROOT_DIR

logger = logging.getLogger(__name__)


@dataclass
class AuditEntry:
    """
    Individual record within the tamper-evident audit trail.

    Attributes:
        entry_id: Unique record identifier (UUID).
        timestamp: ISO 8601 timestamp in UTC.
        tx_id: Reference transaction identifier.
        prev_hash: SHA-256 entry_hash of the previous log record or 'GENESIS'.
        entry_hash: SHA-256 digest of this record's contents (excluding entry_hash).
        decision: Decision type ('auto_approve', 'manual_review', 'reject',
            'blocked', 'settled', 'failed').
        route_id: Associated routing identifier, or None.
        metadata: Pseudonymous decision metadata and evaluation statistics.
    """

    entry_id: str
    timestamp: str
    tx_id: str
    prev_hash: str
    entry_hash: str
    decision: str
    route_id: Optional[str]
    metadata: dict[str, Any]


def compute_entry_hash(entry_dict: dict[str, Any]) -> str:
    """
    Calculate the SHA-256 digest of an audit entry excluding its entry_hash field.

    Uses compact JSON representation with sorted keys for deterministic serialization.

    Args:
        entry_dict: Dictionary containing entry fields.

    Returns:
        Hexadecimal SHA-256 digest string.
    """
    content = {k: v for k, v in entry_dict.items() if k != "entry_hash"}
    serialized = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class AuditLog:
    """
    Thread-safe append-only audit log maintaining a hash-chained ledger on disk.
    """

    def __init__(self, path: Optional[str | Path] = None) -> None:
        """
        Initialize the audit log file path and local file lock.

        Args:
            path: Target JSON-lines file path. Defaults to ROOT_DIR/data/audit_log.jsonl.
        """
        if path is None:
            self.path = ROOT_DIR / "data" / "audit_log.jsonl"
        else:
            p = Path(path)
            self.path = p if p.is_absolute() else ROOT_DIR / p

        # Ensure parent directory exists
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def get_all(self) -> list[AuditEntry]:
        """
        Read all audit records from disk into memory.

        Returns:
            List of parsed AuditEntry objects in chronological sequence.
        """
        with self._lock:
            if not self.path.is_file():
                return []

            entries: list[AuditEntry] = []
            with open(self.path, "r", encoding="utf-8") as f:
                for line_idx, line in enumerate(f, start=1):
                    line_str = line.strip()
                    if not line_str:
                        continue
                    try:
                        record = json.loads(line_str)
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
                        logger.error(
                            "Corrupted JSON line %d in audit log %s: %s",
                            line_idx,
                            self.path,
                            exc,
                        )
            return entries

    def append(
        self,
        tx_id: str,
        decision: str,
        route_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AuditEntry:
        """
        Append a new verifiable entry to the chain in a thread-safe manner.

        Args:
            tx_id: Transaction ID being processed.
            decision: Outcome decision tag.
            route_id: Optional chosen route identifier.
            metadata: Pseudonymous metadata dictionary.

        Returns:
            The committed AuditEntry.
        """
        safe_metadata = metadata.copy() if metadata else {}

        with self._lock:
            # Determine predecessor hash
            prev_hash = "GENESIS"
            if self.path.is_file() and self.path.stat().st_size > 0:
                with open(self.path, "r", encoding="utf-8") as f:
                    last_line = ""
                    for line in f:
                        stripped = line.strip()
                        if stripped:
                            last_line = stripped
                    if last_line:
                        try:
                            last_record = json.loads(last_line)
                            prev_hash = last_record.get("entry_hash", "GENESIS")
                        except Exception as exc:
                            logger.error(
                                "Failed reading last record from audit log: %s", exc
                            )

            entry_id = f"aud_{uuid.uuid4().hex[:12]}"
            timestamp = datetime.now(timezone.utc).isoformat()

            raw_dict: dict[str, Any] = {
                "entry_id": entry_id,
                "timestamp": timestamp,
                "tx_id": tx_id,
                "prev_hash": prev_hash,
                "decision": decision,
                "route_id": route_id,
                "metadata": safe_metadata,
            }

            entry_hash = compute_entry_hash(raw_dict)
            raw_dict["entry_hash"] = entry_hash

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

            # Write single compact line atomically
            line_str = json.dumps(asdict(entry), separators=(",", ":"))
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line_str + "\n")

            logger.debug(
                "Appended audit entry %s for tx %s (decision: %s)",
                entry_id,
                tx_id,
                decision,
            )
            return entry

    def verify_chain(self) -> tuple[bool, list[str]]:
        """
        Verify the cryptographic integrity of the entire audit chain.

        Checks:
        1. Stored entry_hash matches computed hash of content.
        2. Stored prev_hash matches preceding entry's entry_hash (or 'GENESIS').

        Returns:
            Tuple of (is_valid: bool, tampered_entry_ids: list[str]).
        """
        entries = self.get_all()
        if not entries:
            return True, []

        tampered_ids: list[str] = []
        expected_prev_hash = "GENESIS"

        for entry in entries:
            is_entry_valid = True
            entry_dict = asdict(entry)

            # Check 1: prev_hash linkage
            if entry.prev_hash != expected_prev_hash:
                logger.warning(
                    "Prev hash mismatch on entry %s: got %s, expected %s",
                    entry.entry_id,
                    entry.prev_hash,
                    expected_prev_hash,
                )
                is_entry_valid = False

            # Check 2: recalculate content hash
            computed = compute_entry_hash(entry_dict)
            if entry.entry_hash != computed:
                logger.warning(
                    "Content hash mismatch on entry %s: got %s, computed %s",
                    entry.entry_id,
                    entry.entry_hash,
                    computed,
                )
                is_entry_valid = False

            if not is_entry_valid:
                tampered_ids.append(entry.entry_id)

            # Next entry must link to this entry's stored hash
            expected_prev_hash = entry.entry_hash

        return len(tampered_ids) == 0, tampered_ids

"""
Tests for SHA-256 tamper-evident cryptographic audit log chaining and verification.
"""

from __future__ import annotations

from pathlib import Path
import pytest

from safer_ai.audit_log import AuditEntry, AuditLog


def test_audit_chain_valid_after_append(tmp_audit_log: AuditLog) -> None:
    """A freshly written sequential audit log passes chain verification."""
    tmp_audit_log.append("TX001", "settled", "route_1", {"amount": 100.0})
    tmp_audit_log.append("TX002", "reject", None, {"reason": "high_risk"})
    tmp_audit_log.append("TX003", "auto_approve", "route_2", {"amount": 250.0})

    is_valid, tampered_ids = tmp_audit_log.verify_chain()
    assert is_valid is True, f"Audit chain verification failed: tampered {tampered_ids}"
    assert len(tampered_ids) == 0


def test_audit_tamper_detection(tmp_audit_log: AuditLog, tmp_path: Path) -> None:
    """Modifying metadata contents in an audit record causes verify_chain() to fail."""
    tmp_audit_log.append("TX001", "settled", "route_1", {"amount": 100.0})
    tmp_audit_log.append("TX002", "settled", "route_2", {"amount": 200.0})

    log_path = tmp_path / "test_audit.jsonl"
    content = log_path.read_text(encoding="utf-8")
    lines = content.strip().split("\n")

    # Tamper: mutate payload amount in the first entry
    tampered_line = lines[0].replace('"amount":100.0', '"amount":999.0', 1)
    if tampered_line == lines[0]:
        # Handle variations in spacing
        tampered_line = lines[0].replace("100.0", "999.0", 1)
    lines[0] = tampered_line
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Reload log from file and verify
    reloaded_log = AuditLog(str(log_path))
    is_valid, tampered_ids = reloaded_log.verify_chain()

    assert is_valid is False, "Tampered audit log must fail chain verification"
    assert len(tampered_ids) > 0, "Must report at least one tampered entry ID"


def test_audit_genesis_entry(tmp_audit_log: AuditLog) -> None:
    """The very first entry in a new audit log must have prev_hash == 'GENESIS'."""
    entry = tmp_audit_log.append("TX001", "settled", None, {"amount": 50.0})
    assert entry.prev_hash == "GENESIS", (
        f"Initial log record prev_hash should be 'GENESIS', got '{entry.prev_hash}'"
    )
    assert len(entry.entry_hash) == 64, "SHA-256 entry hash must be 64 hexadecimal chars"


def test_audit_chain_links(tmp_audit_log: AuditLog) -> None:
    """Each successive entry's prev_hash must equal the immediate predecessor's entry_hash."""
    e1 = tmp_audit_log.append("TX001", "settled", "route_a", {"amount": 10.0})
    e2 = tmp_audit_log.append("TX002", "settled", "route_b", {"amount": 20.0})
    e3 = tmp_audit_log.append("TX003", "manual_review", None, {"amount": 30.0})

    assert e2.prev_hash == e1.entry_hash, "Second entry must chain to first entry's hash"
    assert e3.prev_hash == e2.entry_hash, "Third entry must chain to second entry's hash"

    entries = tmp_audit_log.get_all()
    assert len(entries) == 3
    assert entries[0].entry_id == e1.entry_id
    assert entries[1].entry_id == e2.entry_id
    assert entries[2].entry_id == e3.entry_id


def test_empty_log_is_valid(tmp_audit_log: AuditLog) -> None:
    """An empty or uninitialized audit log verifies as valid with zero tampered records."""
    is_valid, tampered = tmp_audit_log.verify_chain()
    assert is_valid is True
    assert tampered == []

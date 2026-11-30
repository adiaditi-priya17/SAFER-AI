"""
Tests for Layer 2 compliance screening (Sanctions, PEP, FATF Travel Rule, and LEI).
"""

from __future__ import annotations

import pytest

from safer_ai.layer1_input import TransactionRequest, validate_iso20022
from safer_ai.layer2_compliance import ComplianceResult, run_compliance


def test_sanctioned_sender_always_blocked(sanctioned_tx: TransactionRequest) -> None:
    """Sanctioned party in sender_id / originator_name must always be blocked."""
    result = run_compliance(sanctioned_tx)
    assert result.passed is False, "Sanctioned sender must never pass compliance"
    assert result.sanctions_hit is True, "Sanctions hit flag must be True"
    assert any("sanction" in r.lower() for r in result.reasons), (
        f"Expected sanctions reason, got: {result.reasons}"
    )


def test_sanctioned_receiver_blocked(base_tx: TransactionRequest) -> None:
    """Sanctioned party in receiver_id or beneficiary_name must block the transaction."""
    tx = validate_iso20022({
        "sender_id": base_tx.sender_id,
        "receiver_id": "Acme Darknet Corp",
        "sender_jurisdiction": base_tx.sender_jurisdiction,
        "receiver_jurisdiction": base_tx.receiver_jurisdiction,
        "amount": base_tx.amount,
        "currency": base_tx.currency,
        "t_max": base_tx.t_max,
        "c_max": base_tx.c_max,
        "originator_name": base_tx.originator_name,
        "originator_address": base_tx.originator_address,
        "beneficiary_name": "Acme Darknet Corp",
        "beneficiary_address": "456 Test Rd, London",
        "purpose": base_tx.purpose,
    })
    result = run_compliance(tx)
    assert result.passed is False, "Sanctioned receiver must be blocked"
    assert result.sanctions_hit is True, "Sanctions hit must be True for receiver"
    assert any("sanction" in r.lower() for r in result.reasons)


def test_clean_transaction_passes_compliance(base_tx: TransactionRequest) -> None:
    """A clean, well-formed transaction with non-sanctioned parties passes compliance."""
    result = run_compliance(base_tx)
    assert result.passed is True, f"Clean transaction failed compliance: {result.reasons}"
    assert result.sanctions_hit is False
    assert result.fatf_complete is True
    assert result.lei_valid is True


def test_fatf_travel_rule_triggers_at_1000usd() -> None:
    """FATF Travel Rule requires complete originator and beneficiary addresses for tx >= $1,000."""
    tx_incomplete = validate_iso20022({
        "sender_id": "SENDER_001",
        "receiver_id": "RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1500.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Test",
        "originator_address": "",  # Missing mandatory address
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "456 Road",
        "purpose": "remittance",
    })
    result = run_compliance(tx_incomplete)
    assert result.fatf_complete is False, "Empty originator_address must fail FATF Travel Rule"
    assert result.passed is False, "Incomplete FATF fields must fail overall compliance"
    assert any("fatf" in r.lower() or "travel rule" in r.lower() for r in result.reasons)


def test_fatf_travel_rule_below_1000usd_passes_without_address() -> None:
    """Transactions below $1,000 threshold do not fail compliance when address is omitted."""
    tx_sub_threshold = validate_iso20022({
        "sender_id": "SENDER_001",
        "receiver_id": "RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 500.0,  # Below $1,000 FATF threshold
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Test",
        "originator_address": "",
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "",
        "purpose": "micro-payment",
    })
    result = run_compliance(tx_sub_threshold)
    assert result.fatf_complete is True
    assert result.passed is True


def test_pep_match_adds_warning_but_does_not_block() -> None:
    """A PEP match alone adds an advisory warning but does not block the transaction."""
    tx = validate_iso20022({
        "sender_id": "PEP_SENDER_001",
        "receiver_id": "RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Catherine Worthington Fictional",  # Present in pep.csv
        "originator_address": "100 Constitution Ave, Washington",
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "456 London Way",
        "purpose": "official transfer",
    })
    result = run_compliance(tx)
    assert result.pep_hit is True, "PEP hit flag must be True"
    assert result.sanctions_hit is False, "Party is PEP, not sanctioned"
    assert result.passed is True, "PEP match alone must not block transaction"
    assert any("pep" in r.lower() or "politically" in r.lower() for r in result.reasons)


@pytest.mark.parametrize("blacklisted_jur", ["KP", "IR", "MM"])
def test_fatf_blacklist_jurisdiction_blocked(blacklisted_jur: str) -> None:
    """Transactions to/from FATF blacklisted jurisdictions (KP, IR, MM) are hard-blocked."""
    tx = validate_iso20022({
        "sender_id": "SENDER_001",
        "receiver_id": "RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": blacklisted_jur,
        "amount": 500.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Test",
        "originator_address": "123 Main St",
        "beneficiary_name": "Local Entity",
        "beneficiary_address": "City Center",
        "purpose": "aid",
    })
    result = run_compliance(tx)
    assert result.passed is False, f"FATF blacklisted jurisdiction {blacklisted_jur} must be blocked"
    assert result.sanctions_hit is True
    assert any("blacklist" in r.lower() or "prohibited" in r.lower() for r in result.reasons)


def test_invalid_lei_blocks_transaction() -> None:
    """An unlisted or inactive LEI code must fail compliance."""
    tx = validate_iso20022({
        "sender_id": "SENDER_LEI",
        "receiver_id": "RECEIVER_LEI",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Corp",
        "originator_address": "123 St",
        "beneficiary_name": "Bob Ltd",
        "beneficiary_address": "456 St",
        "purpose": "commercial",
        "lei": "INVALID_LEI_9999999999",
    })
    result = run_compliance(tx)
    assert result.lei_valid is False
    assert result.passed is False
    assert any("lei" in r.lower() for r in result.reasons)

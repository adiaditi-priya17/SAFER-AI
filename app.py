"""
SAFER-AI: Secure, Adaptive, Fast Evaluation and Routing for Stablecoin Cross-Border Payments.
Main Streamlit Multi-Page Entrypoint.
"""

from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

# Ensure project root is available on sys.path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Page configuration
st.set_page_config(
    page_title="SAFER-AI — Home",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Shared UI and styling
from safer_ui_shared import (
    badge_html,
    check_model_trained,
    format_cost,
    format_latency,
    init_session_state,
    inject_custom_css,
    render_sidebar,
    render_synthetic_trace_banner,
)

# Inject custom CSS
inject_custom_css()

# Initialize session state
init_session_state()

# Safe imports from core safer_ai package
SAFER_AI_LOADED = False
IMPORT_ERROR_MSG = ""
try:
    from safer_ai.audit_log import AuditLog
    from safer_ai.layer1_input import TransactionRequest, build_features, validate_iso20022
    from safer_ai.layer2_compliance import run_compliance
    from safer_ai.layer3_risk import FraudDetector, RiskScorer, assess_risk
    from safer_ai.layer3_routing import enumerate_routes, optimise_route
    from safer_ai.layer4_settlement import pre_settlement_eval, settle
    from safer_ai.utils import ROOT_DIR as SAFER_ROOT_DIR, SYNTHETIC_TRACE_LABEL, load_config, normalize_weights

    SAFER_AI_LOADED = True
except ImportError as err:
    IMPORT_ERROR_MSG = str(err)

# Render Global Sidebar
render_sidebar()

# -----------------------------------------------------------------------------
# MAIN CONTENT AREA
# -----------------------------------------------------------------------------

# 1. Package / Model Status Alerts
if not SAFER_AI_LOADED:
    st.error(
        f"❌ **Core Package Import Error**: Could not load `safer_ai` package components ({IMPORT_ERROR_MSG}). "
        "Please check your Python environment and directory structure."
    )

if not check_model_trained():
    st.warning(
        "⚠️ **Model not trained — using fallback risk score (0.5)**. "
        "Run `python scripts/train_model.py` to train the XGBoost risk model on Elliptic & IBM AML data."
    )

# 3. Hero Header
st.markdown(
    """
    <div style="margin-top: 1rem; margin-bottom: 2rem;">
        <div class="page-header">🏠 Home — SAFER-AI Platform Overview</div>
        <div class="page-subheader">
            Research prototype for AI-governed, compliant, multi-objective cross-border stablecoin payments
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Getting Started guide
st.markdown(
    """
    <div class="safer-card" style="border-left:4px solid #7c3aed;margin-bottom:1.5rem;">
        <div style="font-size:1rem;font-weight:700;color:#c084fc;margin-bottom:0.75rem;">
            🚀 Quick Start — 5 Steps to See Everything Working
        </div>
        <div style="font-size:0.875rem;color:#e2e8f0;line-height:1.8;">
            <b>1.</b> Click <b>Transaction Pipeline</b> → select <b>💸 Urgent Remittance</b> preset → Run →
            see <span style="color:#10b981;">AUTO-APPROVE</span> + settlement hash.<br>
            <b>2.</b> Select <b>🚨 Structuring Pattern</b> preset → Run →
            see <span style="color:#f59e0b;">MANUAL REVIEW</span> (fraud flag: $9,500 is just below the $10k CTR threshold).<br>
            <b>3.</b> Go to <b>Manual Review</b> → enter notes → click Approve or Reject.<br>
            <b>4.</b> Select <b>⛔ Sanctioned Party</b> preset → Run →
            see <span style="color:#ef4444;">HARD BLOCK</span> at Layer II (no ML needed).<br>
            <b>5.</b> Go to <b>Experiments</b> → scroll to "Previously Generated Results" → download
            the routing table and PR-AUC curve.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 4. High-Level KPI Summary Cards
kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)

with kpi_col1:
    audit_count = 0
    if "audit_log" in st.session_state:
        try:
            audit_count = len(st.session_state.audit_log.get_all())
        except Exception:
            audit_count = 0
    st.metric("Audit Trail Records", f"{audit_count:,}", help="Cryptographically chained SHA-256 records")

with kpi_col2:
    q_len = len(st.session_state.get("review_queue", []))
    st.metric("Manual Review Queue", f"{q_len}", help="Transactions requiring human compliance adjudication")

with kpi_col3:
    n_chains = len(st.session_state.get("enabled_chains", []))
    st.metric("Active Settlement Chains", f"{n_chains}", help="Enabled L1, L2, and alt-L1 blockchain networks")

with kpi_col4:
    st.metric("Decision Gating", "Continuous ρ", help="Risk thresholds: τₐ auto-approve, τᵣ hard reject")

st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

# 5. Architecture Overview Cards (4 Layers)
st.markdown('<div class="section-title">📐 Four-Layer Pipeline Architecture</div>', unsafe_allow_html=True)

col_l1, col_l2 = st.columns(2)
with col_l1:
    st.markdown(
        f"""
        <div class="safer-card safer-card-accent">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem;">
                <span style="font-size:1.15rem; font-weight:700; color:#f0f6fc;">Layer I: Ingestion & ISO 20022</span>
                {badge_html("Standardized", "purple")}
            </div>
            <p style="color:#8b949e; font-size:0.88rem; line-height:1.5;">
                Ingests standardized payment requests compliant with <code>pacs.008</code> and <code>camt.054</code> message formats.
                Validates critical fields (amounts, jurisdictions, timestamps, counterparty legal identifiers) and engineers a 
                high-dimensional feature vector for downstream evaluation.
            </p>
            <div style="font-size:0.78rem; color:#a78bfa;">
                Key outputs: <code>TransactionRequest</code> object, normalized feature dictionary.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="safer-card safer-card-warning">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem;">
                <span style="font-size:1.15rem; font-weight:700; color:#f0f6fc;">Layer III: ML Risk & Routing</span>
                {badge_html("Multi-Objective", "warning")}
            </div>
            <p style="color:#8b949e; font-size:0.88rem; line-height:1.5;">
                Evaluates a continuous risk score ρ via trained gradient boosting estimators coupled with rule-based fraud detection
                (CTR structuring thresholds, velocity bursts). Simultaneously optimizes candidate blockchain execution paths across
                cost <i>C(r)</i>, latency <i>L(r)</i>, and failure probability <i>F(r)</i>.
            </p>
            <div style="font-size:0.78rem; color:#f59e0b;">
                Key outputs: Decision boundary (Auto-Approve, Review, Reject), optimal <code>Route</code> path.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_l2:
    st.markdown(
        f"""
        <div class="safer-card safer-card-danger">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem;">
                <span style="font-size:1.15rem; font-weight:700; color:#f0f6fc;">Layer II: Statutory Compliance</span>
                {badge_html("Hard Gate", "danger")}
            </div>
            <p style="color:#8b949e; font-size:0.88rem; line-height:1.5;">
                Non-bypassable statutory sanctions enforcement against OFAC, UN, and EU lists, complemented by PEP advisory screening,
                GLEIF Legal Entity Identifier (LEI) verification, and FATF Travel Rule completeness audits on cross-border transactions 
                exceeding $1,000 USD.
            </p>
            <div style="font-size:0.78rem; color:#ef4444;">
                Key rule: Sanctioned parties are <b>always blocked</b>. No ablation can override Layer II.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="safer-card safer-card-success">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem;">
                <span style="font-size:1.15rem; font-weight:700; color:#f0f6fc;">Layer IV: Settlement & Audit Log</span>
                {badge_html("SHA-256 Ledger", "success")}
            </div>
            <p style="color:#8b949e; font-size:0.88rem; line-height:1.5;">
                Simulates atomic on-chain execution with pre-settlement solvency, signature, and liquidity verification.
                Every decision and execution outcome is permanently inscribed into a tamper-evident SHA-256 hash-chained log 
                stripping raw PII to maintain cryptographic verifiability.
            </p>
            <div style="font-size:0.78rem; color:#10b981;">
                Key outputs: <code>tx_hash</code>, realized fees/latency, immutable chained entry.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)

# 6. Interactive Multi-Page Navigation Hub
st.markdown('<div class="section-title">🚀 Application Modules</div>', unsafe_allow_html=True)

nav_col1, nav_col2, nav_col3 = st.columns(3)

with nav_col1:
    st.markdown(
        """
        <div class="safer-card">
            <h4 style="margin-top:0; color:#c084fc;">1. Transaction Pipeline</h4>
            <p style="color:#8b949e; font-size:0.85rem;">
                Simulate individual cross-border payment instructions end-to-end. Includes 5 built-in presets: 
                Remittances, B2B wholesale, Structuring, Sanctioned parties, and Bridged corridors.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Pipeline →", key="btn_nav_tx", use_container_width=True):
        st.switch_page("pages/1_Transaction.py")

with nav_col2:
    st.markdown(
        """
        <div class="safer-card">
            <h4 style="margin-top:0; color:#38bdf8;">2. Manual Review Queue</h4>
            <p style="color:#8b949e; font-size:0.85rem;">
                Compliance operator review console. Adjudicate borderline transactions falling between τₐ and τᵣ 
                or flagged for structuring. Record human decisions for feedback retraining.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Review Console →", key="btn_nav_review", use_container_width=True):
        st.switch_page("pages/2_Manual_Review.py")

with nav_col3:
    st.markdown(
        """
        <div class="safer-card">
            <h4 style="margin-top:0; color:#34d399;">3. Batch Processing</h4>
            <p style="color:#8b949e; font-size:0.85rem;">
                High-throughput testing suite. Upload CSV transaction batches, map columns, evaluate pipeline metrics, 
                and export aggregate throughput and settlement statistics.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Batch Runner →", key="btn_nav_batch", use_container_width=True):
        st.switch_page("pages/3_Batch.py")

nav_col4, nav_col5 = st.columns(2)

with nav_col4:
    st.markdown(
        """
        <div class="safer-card">
            <h4 style="margin-top:0; color:#fbbf24;">4. Cryptographic Audit Log</h4>
            <p style="color:#8b949e; font-size:0.85rem;">
                Inspect the SHA-256 hash-chained immutable audit ledger. One-click mathematical chain verification 
                identifies any post-hoc tampering or corrupted records.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Verify Audit Ledger →", key="btn_nav_audit", use_container_width=True):
        st.switch_page("pages/4_Audit_Log.py")

with nav_col5:
    st.markdown(
        """
        <div class="safer-card">
            <h4 style="margin-top:0; color:#f43f5e;">5. Empirical Experiments</h4>
            <p style="color:#8b949e; font-size:0.85rem;">
                Reproduce Section VI experimental benchmarks from the SAFER-AI research paper: Routing baselines, 
                AML screening PR-AUC, architectural ablations, sensitivity sweeps, and feedback selection-bias drift.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Reproduce Experiments →", key="btn_nav_exp", use_container_width=True):
        st.switch_page("pages/5_Experiments.py")

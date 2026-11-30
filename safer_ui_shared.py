"""
Shared UI utilities, styling, and sidebar components for SAFER-AI Streamlit application.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Optional

import pandas as pd
import streamlit as st
import yaml

# Ensure project root is in sys.path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Standard synthetic trace banner label
SYNTHETIC_TRACE_LABEL = "⚠️ SYNTHETIC TRACE"

# Professional Dark Theme CSS
CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* Override Streamlit defaults */
html, body, [class*="css"] { 
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important; 
}
.stApp { 
    background-color: #0d1117; 
    color: #e2e8f0;
}
section[data-testid="stSidebar"] { 
    background-color: #0d1117 !important; 
    border-right: 1px solid #30363d !important; 
}
section[data-testid="stSidebar"] div[class*="stMarkdown"] h1,
section[data-testid="stSidebar"] div[class*="stMarkdown"] h2,
section[data-testid="stSidebar"] div[class*="stMarkdown"] h3 {
    color: #f0f6fc !important;
}
.main .block-container { 
    padding: 2rem 3rem; 
    max-width: 1250px; 
}

/* Cards */
.safer-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 12px;
    padding: 1.5rem;
    margin-bottom: 1.25rem;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
}
.safer-card-accent { 
    border-left: 4px solid #7c3aed !important; 
}
.safer-card-success { 
    border-left: 4px solid #10b981 !important; 
}
.safer-card-warning { 
    border-left: 4px solid #f59e0b !important; 
}
.safer-card-danger { 
    border-left: 4px solid #ef4444 !important; 
}

/* Badges */
.badge { 
    display: inline-block; 
    padding: 0.25em 0.85em; 
    border-radius: 999px; 
    font-size: 0.75rem; 
    font-weight: 600; 
    letter-spacing: 0.03em;
    vertical-align: middle;
}
.badge-success { background: #064e3b; color: #10b981; border: 1px solid #059669; }
.badge-warning { background: #451a03; color: #f59e0b; border: 1px solid #d97706; }
.badge-danger  { background: #450a0a; color: #ef4444; border: 1px solid #dc2626; }
.badge-info    { background: #1e3a5f; color: #3b82f6; border: 1px solid #2563eb; }
.badge-purple  { background: #2e1065; color: #a78bfa; border: 1px solid #7c3aed; }
.badge-synthetic { 
    background: #1c1917; 
    color: #fbbf24; 
    border: 1px solid #b45309; 
    font-weight: 600;
}

/* Headers */
.page-header { 
    font-size: 2rem; 
    font-weight: 700; 
    color: #f0f6fc; 
    margin-bottom: 0.25rem; 
    letter-spacing: -0.02em;
}
.page-subheader { 
    font-size: 0.95rem; 
    color: #8b949e; 
    margin-bottom: 1.75rem; 
}
.section-title {
    font-size: 1.15rem;
    font-weight: 600;
    color: #e2e8f0;
    margin-top: 1rem;
    margin-bottom: 0.75rem;
}

/* Metric overrides */
[data-testid="metric-container"] { 
    background: #161b22 !important; 
    border: 1px solid #30363d !important; 
    border-radius: 10px !important; 
    padding: 0.85rem 1.15rem !important; 
}
[data-testid="metric-container"] label { 
    color: #8b949e !important; 
    font-size: 0.78rem !important; 
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] { 
    color: #f0f6fc !important; 
    font-size: 1.5rem !important;
    font-weight: 700 !important;
}

/* Streamlit input overrides for dark theme */
.stTextInput input, .stNumberInput input, .stSelectbox select, .stTextArea textarea {
    background: #0d1117 !important;
    border: 1px solid #30363d !important;
    color: #f0f6fc !important;
    border-radius: 8px !important;
}
.stTextInput input:focus, .stNumberInput input:focus, .stSelectbox select:focus {
    border-color: #7c3aed !important;
    box-shadow: 0 0 0 1px #7c3aed !important;
}
.stSlider [data-baseweb="slider"] { 
    background: #30363d; 
}
div[data-testid="stDataFrame"] { 
    border: 1px solid #30363d; 
    border-radius: 10px; 
    overflow: hidden; 
}

/* Buttons */
.stButton button {
    border-radius: 8px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease-in-out;
}
.stButton button[kind="primary"] {
    background: linear-gradient(135deg, #7c3aed, #6d28d9) !important;
    border: 1px solid #8b5cf6 !important;
    color: #ffffff !important;
}
.stButton button[kind="primary"]:hover {
    background: linear-gradient(135deg, #8b5cf6, #7c3aed) !important;
    border-color: #a78bfa !important;
    box-shadow: 0 4px 14px rgba(124, 58, 237, 0.4);
}

/* Expander */
.streamlit-expanderHeader {
    background-color: #161b22 !important;
    border: 1px solid #30363d !important;
    border-radius: 8px !important;
    color: #e2e8f0 !important;
}

/* Alert boxes */
div[data-baseweb="notification"] {
    border-radius: 8px !important;
}

/* Logo styling */
.sidebar-logo {
    font-size: 1.6rem;
    font-weight: 800;
    background: linear-gradient(90deg, #c084fc, #7c3aed, #60a5fa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: -0.03em;
    margin-bottom: 0.2rem;
}
.sidebar-sub {
    font-size: 0.78rem;
    color: #8b949e;
    margin-bottom: 1.25rem;
    line-height: 1.3;
}
"""


def inject_custom_css() -> None:
    """Inject global CSS into the Streamlit application."""
    st.markdown(f"<style>{CUSTOM_CSS}</style>", unsafe_allow_html=True)


def render_synthetic_trace_banner() -> None:
    """Render the standard warning banner for synthetic trace calibration."""
    st.warning(
        "⚠️ **SYNTHETIC TRACE**: All routing metrics (gas fees, bridge fees, confirmation latency, "
        "and failure rates) are derived from synthetic trace distributions calibrated against "
        "published historical network benchmarks (2023–2024)."
    )


def synthetic_trace_badge_html() -> str:
    """Return an inline HTML badge for SYNTHETIC TRACE labelling."""
    return (
        '<span class="badge badge-synthetic" title="Routing metrics are synthetic traces '
        'calibrated against published 2023-2024 benchmarks">⚠️ SYNTHETIC TRACE</span>'
    )


def badge_html(text: str, badge_type: str = "info") -> str:
    """Generate HTML string for a colored pill badge."""
    valid_types = {"success", "warning", "danger", "info", "purple", "synthetic"}
    b_type = badge_type if badge_type in valid_types else "info"
    return f'<span class="badge badge-{b_type}">{text}</span>'


def format_latency(seconds: float) -> str:
    """Auto-format latency in seconds, minutes, or hours."""
    sec = float(seconds)
    if sec < 60:
        return f"{sec:.1f} s"
    if sec < 3600:
        mins = sec / 60.0
        return f"{mins:.1f} min"
    hrs = sec / 3600.0
    return f"{hrs:.1f} hrs"


def format_cost(usd: float) -> str:
    """Format cost with 4 decimal places for small fractions, 2 for normal amounts."""
    val = float(usd)
    if val < 0.10:
        return f"${val:.4f}"
    return f"${val:,.2f}"


def check_model_trained() -> bool:
    """Check if the ML risk model artifact exists on disk."""
    model_path = ROOT_DIR / "models" / "risk_model.pkl"
    return model_path.is_file() and model_path.stat().st_size > 0


def init_session_state() -> None:
    """
    Initialize global session state variables from configuration files.
    Ensures safe idempotency across multi-page navigation.
    """
    # 1. Load thresholds config
    thresholds_file = ROOT_DIR / "config" / "thresholds.yaml"
    thresholds_cfg = {}
    if thresholds_file.is_file():
        try:
            with open(thresholds_file, "r", encoding="utf-8") as f:
                thresholds_cfg = yaml.safe_load(f) or {}
        except Exception:
            thresholds_cfg = {}

    weights_cfg = thresholds_cfg.get("weights", {})
    defaults_cfg = thresholds_cfg.get("defaults", {})

    if "w1" not in st.session_state:
        st.session_state.w1 = float(weights_cfg.get("w1", 0.334))
    if "w2" not in st.session_state:
        st.session_state.w2 = float(weights_cfg.get("w2", 0.333))
    if "w3" not in st.session_state:
        st.session_state.w3 = float(weights_cfg.get("w3", 0.333))

    if "tau_a" not in st.session_state:
        st.session_state.tau_a = float(thresholds_cfg.get("tau_a", 0.30))
    if "tau_r" not in st.session_state:
        st.session_state.tau_r = float(thresholds_cfg.get("tau_r", 0.70))

    if "c_max" not in st.session_state:
        st.session_state.c_max = float(defaults_cfg.get("c_max_usd", 50.0))
    if "t_max" not in st.session_state:
        st.session_state.t_max = float(defaults_cfg.get("t_max_s", 3600.0))

    # 2. Enabled chains
    chains_file = ROOT_DIR / "config" / "chains.yaml"
    available_chains = ["ethereum_l1", "solana", "tron", "arbitrum", "optimism"]
    if chains_file.is_file():
        try:
            with open(chains_file, "r", encoding="utf-8") as f:
                c_data = yaml.safe_load(f) or {}
                loaded_chains = list(c_data.get("chains", {}).keys())
                if loaded_chains:
                    available_chains = loaded_chains
        except Exception:
            pass

    if "available_chains" not in st.session_state:
        st.session_state.available_chains = available_chains

    if "enabled_chains" not in st.session_state:
        st.session_state.enabled_chains = available_chains.copy()

    # 3. Ablations
    if "disable_fallback" not in st.session_state:
        st.session_state.disable_fallback = False
    if "disable_risk_gate" not in st.session_state:
        st.session_state.disable_risk_gate = False
    if "disable_fraud" not in st.session_state:
        st.session_state.disable_fraud = False

    # 4. Core instances (AuditLog, RiskScorer, FraudDetector)
    try:
        from safer_ai.audit_log import AuditLog
        from safer_ai.layer3_risk import FraudDetector, RiskScorer

        if "audit_log" not in st.session_state:
            st.session_state.audit_log = AuditLog()
        if "risk_scorer" not in st.session_state:
            st.session_state.risk_scorer = RiskScorer()
        if "fraud_detector" not in st.session_state:
            st.session_state.fraud_detector = FraudDetector()
    except Exception as exc:
        st.error(f"Failed loading core SAFER-AI components: {exc}")

    # 5. Review queue
    if "review_queue" not in st.session_state:
        st.session_state.review_queue = []

    # 6. Session metrics for reviews
    if "approved_today" not in st.session_state:
        st.session_state.approved_today = 0
    if "rejected_today" not in st.session_state:
        st.session_state.rejected_today = 0


def render_sidebar() -> None:
    """
    Render global SAFER-AI control panel in the sidebar.
    Includes weight sliders, threshold controls, chain filters, ablations, and system health.
    """
    init_session_state()

    with st.sidebar:
        # Title & Branding
        st.markdown('<div class="sidebar-logo">🛡️ SAFER-AI</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="sidebar-sub">Stablecoin Cross-Border Payment Simulation & Risk Engine</div>',
            unsafe_allow_html=True,
        )

        st.divider()

        # Quick navigation guide
        with st.expander("📖 Navigation Guide", expanded=False):
            st.markdown("""
**Pages (use the sidebar links above):**
- 🏠 **Home** — Overview & quick start
- 💸 **Transaction** — Run one payment end-to-end
- 🔍 **Manual Review** — Approve/reject flagged payments
- 📦 **Batch** — Upload CSV, run many at once
- 🔒 **Audit Log** — Full cryptographic history
- 🧪 **Experiments** — Run benchmarks & see results

**Controls below:**
- **Weights** — How to rank routes (cost vs speed vs safety)
- **Thresholds** — Where to draw approve/reject lines
- **Chains** — Which blockchains to consider
- **Ablations** — Turn off parts of the system to study their effect
""")

        st.divider()
        # Section: Objective Weights
        st.markdown("### ⚖️ Objective Weights")
        st.caption("Multi-objective routing cost, latency, and failure trade-offs")

        w1_val = st.slider(
            "Cost (w₁)",
            min_value=0.0,
            max_value=1.0,
            value=float(st.session_state.w1),
            step=0.01,
            key="slider_w1",
            help="Weight for transaction fee and FX spread cost minimization",
        )
        w2_val = st.slider(
            "Latency (w₂)",
            min_value=0.0,
            max_value=1.0,
            value=float(st.session_state.w2),
            step=0.01,
            key="slider_w2",
            help="Weight for end-to-end confirmation latency minimization",
        )
        w3_val = st.slider(
            "Failure Rate (w₃)",
            min_value=0.0,
            max_value=1.0,
            value=float(st.session_state.w3),
            step=0.01,
            key="slider_w3",
            help="Weight for execution failure risk minimization",
        )

        # Normalize weights
        try:
            from safer_ai.utils import normalize_weights

            norm_w1, norm_w2, norm_w3 = normalize_weights(w1_val, w2_val, w3_val)
        except Exception:
            tot = w1_val + w2_val + w3_val
            tot = tot if tot > 0 else 1.0
            norm_w1, norm_w2, norm_w3 = w1_val / tot, w2_val / tot, w3_val / tot

        st.session_state.w1 = norm_w1
        st.session_state.w2 = norm_w2
        st.session_state.w3 = norm_w3

        sum_val = w1_val + w2_val + w3_val
        st.markdown(
            f"<div style='font-size:0.75rem; color:#8b949e; margin-bottom:0.5rem;'>"
            f"Raw: <code>[{w1_val:.2f}, {w2_val:.2f}, {w3_val:.2f}]</code> → Normalized (sum=1): "
            f"<code>[{norm_w1:.2f}, {norm_w2:.2f}, {norm_w3:.2f}]</code>"
            f"<span style='color:#10b981;'> ✓ {norm_w1+norm_w2+norm_w3:.2f}</span></div>",
            unsafe_allow_html=True,
        )

        st.divider()

        # Section: Decision Thresholds
        st.markdown("### 🎯 Decision Thresholds")
        st.caption("Continuous risk score ρ gating policy boundaries")

        tau_a_val = st.slider(
            "Auto-Approve τₐ",
            min_value=0.0,
            max_value=0.50,
            value=float(st.session_state.tau_a),
            step=0.01,
            key="slider_tau_a",
            help="Transactions with ρ ≤ τₐ and no fraud flags are auto-approved",
        )
        tau_r_val = st.slider(
            "Reject τᵣ",
            min_value=float(tau_a_val),
            max_value=1.0,
            value=max(float(tau_a_val), float(st.session_state.tau_r)),
            step=0.01,
            key="slider_tau_r",
            help="Transactions with ρ > τᵣ are immediately rejected",
        )
        st.session_state.tau_a = tau_a_val
        st.session_state.tau_r = tau_r_val

        st.markdown(
            f"<div style='font-size:0.75rem; color:#8b949e; margin-bottom:0.5rem;'>"
            f"Approve: <code>ρ ≤ {tau_a_val:.2f}</code> | "
            f"Review: <code>{tau_a_val:.2f} &lt; ρ ≤ {tau_r_val:.2f}</code> | "
            f"Reject: <code>ρ &gt; {tau_r_val:.2f}</code></div>",
            unsafe_allow_html=True,
        )

        st.divider()

        # Section: Enabled Chains
        st.markdown("### 🔗 Enabled Chains")
        chain_display_map = {
            "ethereum_l1": "Ethereum L1",
            "solana": "Solana",
            "tron": "Tron",
            "arbitrum": "Arbitrum One (L2)",
            "optimism": "Optimism (L2)",
        }
        all_ids = st.session_state.available_chains
        selected_display = st.multiselect(
            "Select active networks",
            options=[chain_display_map.get(cid, cid) for cid in all_ids],
            default=[
                chain_display_map.get(cid, cid)
                for cid in st.session_state.enabled_chains
                if cid in all_ids
            ],
            key="chain_multiselect",
            help="Filter infrastructure paths available for routing",
        )
        # Convert back to IDs
        rev_map = {v: k for k, v in chain_display_map.items()}
        new_enabled = [rev_map.get(d, d) for d in selected_display]
        st.session_state.enabled_chains = new_enabled if new_enabled else all_ids

        st.divider()

        # Section: Ablations
        st.markdown("### 🔬 Ablations")
        st.session_state.disable_fallback = st.toggle(
            "Disable Fallback Routing",
            value=st.session_state.disable_fallback,
            help="Enforces hard failure when no route satisfies c_max and t_max constraints",
        )
        st.session_state.disable_risk_gate = st.toggle(
            "Disable Risk Gate",
            value=st.session_state.disable_risk_gate,
            help="Forces risk score ρ = 0.0, bypassing ML risk gating",
        )
        st.session_state.disable_fraud = st.toggle(
            "Disable Fraud Module",
            value=st.session_state.disable_fraud,
            help="Disables structuring avoidance and account velocity spike checks",
        )

        st.divider()

        # System Status
        is_model_ready = check_model_trained()
        if is_model_ready:
            st.markdown(
                '<div style="font-size:0.82rem; color:#10b981; font-weight:600;">'
                '🟢 ML Model Active (XGBoost)</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div style="font-size:0.82rem; color:#f59e0b; font-weight:600;">'
                '🟡 Fallback Risk Mode (0.50)</div>',
                unsafe_allow_html=True,
            )
            st.caption("Model not trained. Run <code>python scripts/train_model.py</code>")

        st.caption("SAFER-AI v1.0.0-research | IEEE S&P / ACM CCS Prototype")

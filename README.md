# SAFER-AI Research Prototype

**Stablecoin-Based Adaptive Fraud-Resistant Efficient Routing Using Artificial Intelligence for Cross-Border Payments**

A fully self-contained Python/Streamlit research prototype implementing the four-layer SAFER-AI pipeline. This is a **simulation only** — no real funds, no mainnet transactions, no real private keys.

---

## Quick Start (One Command)

```bash
# 1. Clone / navigate to the repo
cd safer-ai

# 2. Install Python dependencies (Python 3.11+ required)
pip install -r requirements.txt

# 3. Generate synthetic blockchain traces
python -m scripts.generate_traces

# 4. (Optional, recommended) Train the XGBoost risk model on Elliptic + IBM AML HI-Small
#    Takes 5–15 minutes. Skipping uses a fallback score of 0.50.
python scripts/train_model.py

# 5. Run tests (must all pass)
python -m pytest tests/ -v

# 6. Launch the interactive Streamlit UI
streamlit run app.py
```

Then open **http://localhost:8501** in your browser.

---

## Reproduce All Paper Results

```bash
python run_experiments.py
```

Outputs go to `results/` as CSV tables, Markdown, LaTeX, and 300 dpi PNG figures.

---

## Architecture

The prototype maps 1:1 to the four-layer pipeline in the paper:

| Layer | Module | Description |
|-------|--------|-------------|
| **I — Ingestion** | `safer_ai/layer1_input.py` | ISO 20022–style (pacs.008) field validation, feature engineering |
| **II — Compliance** | `safer_ai/layer2_compliance.py` | Sanctions (OFAC/UN), PEP screening, FATF Travel Rule, LEI check |
| **III — Risk + Routing** | `safer_ai/layer3_risk.py`, `layer3_routing.py` | ML risk score ρ (XGBoost), rule-based fraud detection, multi-objective route optimisation over C(r)/L(r)/F(r) |
| **IV — Settlement** | `safer_ai/layer4_settlement.py` | Pre-settlement checks, simulated on-chain execution, SHA-256 chained audit log |

**Supported chains:** Ethereum L1, Solana, Tron, Arbitrum One (L2), Optimism (L2)

**Stablecoins:** USDC, USDT, DAI

---

## Project Structure

```
safer-ai/
├── app.py                      # Streamlit entrypoint
├── safer_ui_shared.py          # Shared CSS, sidebar, utility functions
├── pages/
│   ├── 1_Transaction.py        # End-to-end single transaction pipeline
│   ├── 2_Manual_Review.py      # Compliance officer review console
│   ├── 3_Batch.py              # CSV batch upload and processing
│   ├── 4_Audit_Log.py          # SHA-256 chain audit log inspector
│   └── 5_Experiments.py        # Section VI paper benchmark runner
├── safer_ai/                   # Core Python package
│   ├── layer1_input.py         # ISO 20022 validation, feature builder
│   ├── layer2_compliance.py    # Sanctions/PEP/FATF/LEI compliance
│   ├── layer3_routing.py       # Route enumeration + multi-objective optimiser
│   ├── layer3_risk.py          # XGBoost risk scorer, fraud detector
│   ├── layer4_settlement.py    # Settlement simulation + audit log writer
│   ├── audit_log.py            # SHA-256 hash-chained ledger
│   ├── utils.py                # Config loader, seed setter, helpers
│   └── models/
│       ├── trainer.py          # Model training pipeline
│       └── inference.py        # Model inference wrapper
├── experiments/                # Section VI experiment modules
│   ├── routing_experiment.py
│   ├── screening_experiment.py
│   ├── ablation_experiment.py
│   ├── sensitivity_experiment.py
│   └── feedback_loop_experiment.py
├── scripts/
│   ├── generate_traces.py      # Synthetic blockchain trace generator
│   ├── train_model.py          # ML model training entrypoint
│   └── collect_traces.py       # (Placeholder) real on-chain trace fetcher
├── tests/                      # pytest suite (41 tests)
├── config/                     # All YAML configurations
│   ├── chains.yaml             # Chain fee/latency distributions
│   ├── corridors.yaml          # Jurisdiction pair availability
│   ├── fees.yaml               # FX spread, on/off-ramp, bridge fees
│   ├── ml.yaml                 # XGBoost hyperparameters
│   ├── experiment.yaml         # Experiment baselines and settings
│   └── thresholds.yaml         # Decision thresholds τₐ, τᵣ, weights w₁,w₂,w₃
├── data/
│   ├── elliptic/               # Elliptic Bitcoin transaction dataset (pre-loaded)
│   ├── ibm_aml/                # IBM AML synthetic transactions (HI-Small used)
│   ├── compliance/             # Mock sanctions.csv, pep.csv, lei_valid.csv
│   └── traces/                 # Generated synthetic on-chain traces
├── models/                     # Trained model artifacts (after training)
├── results/                    # Generated figures, tables, REPORT.md
├── requirements.txt
└── README.md
```

---

## Configuration

All settings are in `config/` YAML files and can be overridden at runtime via the sidebar in the Streamlit UI:

| Config | Key Settings |
|--------|-------------|
| `thresholds.yaml` | `tau_a` (auto-approve), `tau_r` (reject), weights `w1/w2/w3` |
| `chains.yaml` | Per-chain fee/latency distributions, enabled/disabled |
| `corridors.yaml` | Jurisdiction pair availability and corridor risk scores |
| `ml.yaml` | Model type (xgboost/lightgbm), hyperparameters, IBM split |
| `experiment.yaml` | Seeds, n_transactions, baseline strategies, sensitivity sweep bounds |

---

## Data Sources

| Dataset | Purpose | Notes |
|---------|---------|-------|
| Elliptic Bitcoin dataset | Fraud model training (Elliptic features) | Pre-loaded in `data/elliptic/` |
| IBM AML HI-Small | Fraud model training (AML patterns) | Pre-loaded in `data/ibm_aml/` |
| Synthetic traces | Routing C(r)/L(r)/F(r) computation | Generated by `scripts/generate_traces.py` |
| `data/compliance/*.csv` | Mock sanctions, PEP, LEI lists | Fictional entities only |

> **⚠️ SYNTHETIC TRACE**: All routing metrics are computed from synthetic distributions calibrated to published network benchmarks (2023–2024). Every result is clearly labeled as synthetic.

---

## Tests

```
41 tests / 41 passed
```

Coverage includes: constraint enforcement, threshold boundary logic, sanctioned-party blocking, audit chain tamper detection, fixed-seed reproducibility, and no-future-data-leakage checks.

---

## Assumptions

1. **IBM AML split**: HI-Small only (~450 MB). Medium/Large splits (~3–17 GB) are available but not used by default.
2. **Routing traces**: Synthetic. Real on-chain data can be fetched via `scripts/collect_traces.py` with API keys in `.env`.
3. **Times New Roman**: Attempted for publication figures; falls back to DejaVu Serif with a warning if unavailable.
4. **No real keys**: The `.env.example` shows API key placeholders. `FORCE_SYNTHETIC=true` by default.
5. **Fixed seeds**: All random seeds are fixed at `42` (configurable) for full reproducibility.

---

## Citation

> SAFER-AI: Stablecoin-Based Adaptive Fraud-Resistant Efficient Routing Using Artificial Intelligence for Cross-Border Payments. Research Prototype v1.0.0.

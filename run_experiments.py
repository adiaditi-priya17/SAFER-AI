"""
SAFER-AI Main Experiment Runner Script.

Orchestrates execution of all paper benchmarks:
- Routing Experiment: Multi-objective routing vs 4 baselines.
- Screening Experiment: Rule-only AML vs ML risk scoring.
- Ablation Study: Component isolation (fallback, risk gate, fraud module).
- Sensitivity Analysis: Routing weight simplex and policy threshold sweeps.
- Feedback Loop Experiment: Active learning selection bias simulation.

Outputs are compiled into the results/ directory, including figures,
LaTeX/Markdown tables, and a unified executive REPORT.md.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import logging
from pathlib import Path
import sys
from typing import Any

import pandas as pd
from tqdm import tqdm
import yaml

# Ensure repository root is on sys.path
_REPO_ROOT = Path(__file__).resolve().parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from experiments import save_figure, save_table
from experiments import (
    ablation_experiment,
    feedback_loop_experiment,
    routing_experiment,
    screening_experiment,
    sensitivity_experiment,
)
from safer_ai.utils import ROOT_DIR, SYNTHETIC_TRACE_LABEL, get_git_hash, load_config, set_seed

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_experiments")


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line execution arguments.

    Returns:
        Parsed arguments namespace.
    """
    parser = argparse.ArgumentParser(
        description="Run SAFER-AI experimental pipelines and generate publication reports."
    )
    parser.add_argument(
        "--experiments",
        type=str,
        default="all",
        choices=["all", "routing", "screening", "ablation", "sensitivity", "feedback"],
        help="Experiment module to execute (default: all).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Master random seed (default: 42).",
    )
    parser.add_argument(
        "--n-transactions",
        type=int,
        default=1000,
        help="Number of synthetic/test transactions per experiment run (default: 1000).",
    )
    return parser.parse_args()


def generate_report(
    results_dir: Path,
    tables: dict[str, pd.DataFrame],
    metrics: dict[str, Any],
    seed: int,
    git_hash: str,
    config: dict[str, Any],
) -> None:
    """
    Generate results/REPORT.md containing executive summary, caveats, and data tables.

    Args:
        results_dir: Path to output directory.
        tables: Dictionary of generated DataFrames.
        metrics: Dictionary of aggregated metrics.
        seed: Experiment seed used.
        git_hash: Repository commit hash.
        config: Full configuration dictionary.
    """
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    python_ver = sys.version.split()[0]
    seeds_list = config.get("general", {}).get("seeds", [seed, seed + 1, seed + 2, seed + 3, seed + 4])

    config_yaml_str = yaml.dump(config, default_flow_style=False, sort_keys=False)

    report_lines: list[str] = [
        "# SAFER-AI Experiment Report",
        "",
        f"**Date**: {now_str}  ",
        f"**Git Hash**: `{git_hash}`  ",
        f"**Master Seed**: {seed}  ",
        f"**Seeds Used**: {seeds_list}  ",
        f"**Python**: {python_ver}  ",
        "",
        "## ⚠️ Data Source Caveats",
        f"- **Routing Experiments**: {SYNTHETIC_TRACE_LABEL}. Blockchain gas fees, latencies, and bridge re-org "
        "probabilities are drawn from empirical parametric distributions fitted to historical Ethereum L1, "
        "Solana, Tron, Arbitrum, and Optimism RPC records.",
        "- **Screening Experiments**: AML screening results employ the Elliptic Bitcoin transaction graph "
        "and IBM AML datasets as domain proxies. Stablecoin smart-contract flows in multi-token cross-border "
        "corridors may exhibit distinct behavioral distributions.",
        "",
        "## Results",
        "",
    ]

    # 1. Routing Section
    if "routing_comparison" in tables:
        report_lines.extend(
            [
                "### Routing Experiment",
                f"Evaluation of SAFER-AI against 4 baselines over {len(seeds_list)} repeated runs with 95% confidence intervals:",
                "",
                tables["routing_comparison"].to_markdown(index=False),
                "",
            ]
        )

    # 2. Screening Section
    if "screening_comparison" in tables:
        report_lines.extend(
            [
                "### Screening Experiment",
                "Comparison of rule-only compliance filters against ML risk scoring:",
                "",
                tables["screening_comparison"].to_markdown(index=False),
                "",
                "> *Note: Elliptic/IBM AML data is Bitcoin/synthetic banking data, not stablecoin cross-border data. "
                "Results are approximate proxies.*",
                "",
            ]
        )

    # 3. Ablation Section
    if "ablation_comparison" in tables:
        report_lines.extend(
            [
                "### Ablation Study",
                "Component isolation analysis comparing Full SAFER-AI against ablated variants:",
                "",
                tables["ablation_comparison"].to_markdown(index=False),
                "",
            ]
        )

    # 4. Sensitivity Section
    if "sensitivity_weights" in tables or "sensitivity_thresholds" in tables:
        report_lines.extend(
            [
                "### Sensitivity Analysis",
                "Summary of multi-objective weight sweeps and threshold boundaries:",
                "",
            ]
        )
        if "sensitivity_weights" in tables:
            report_lines.extend(
                [
                    "**Weight Simplex Grid ($w_1 + w_2 + w_3 = 1.0$):**",
                    "",
                    tables["sensitivity_weights"].to_markdown(index=False),
                    "",
                ]
            )
        if "sensitivity_thresholds" in tables:
            report_lines.extend(
                [
                    "**Decision Threshold Grid ($\\\\tau_a, \\\\tau_r$):**",
                    "",
                    tables["sensitivity_thresholds"].to_markdown(index=False),
                    "",
                ]
            )

    # 5. Feedback Loop Section
    if "feedback_loop_metrics" in tables:
        report_lines.extend(
            [
                "### Feedback Loop Experiment",
                "Simulation of active learning selection bias across sequential retraining rounds:",
                "",
                tables["feedback_loop_metrics"].to_markdown(index=False),
                "",
            ]
        )

    # Limitations Section
    report_lines.extend(
        [
            "## Limitations",
            "1. **Parametric Routing Simulations**: On-chain congestion spikes and bridge settlement delays "
            "are modeled via parametric distributions rather than live RPC mempool traces.",
            "2. **AML Domain Shift**: The Elliptic benchmark reflects UTXO Bitcoin topology. Multi-hop stablecoin "
            "payments on account-based EVM/SVM networks may introduce different graph structural properties.",
            "3. **Selection Bias Upper Bound**: The feedback loop assumes rejected transactions are completely "
            "unobservable. In production, secondary review sampling or cross-institutional intelligence feeds "
            "partially mitigate this drift.",
            "",
            "## Configuration Snapshot",
            "```yaml",
            config_yaml_str.strip(),
            "```",
            "",
        ]
    )

    report_path = results_dir / "REPORT.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    logger.info("Generated unified executive report at %s", report_path)


def main() -> None:
    """
    Main entry point for command-line experiment execution.
    """
    args = parse_arguments()

    # 1. Load experiment configuration
    config_path = ROOT_DIR / "config" / "experiment.yaml"
    try:
        config = load_config(config_path)
    except Exception as exc:
        logger.error("Failed to load %s: %s", config_path, exc)
        config = {}

    # 1b. Pre-load all sub-configs and merge into config so that enumerate_routes,
    #     compute_C, compute_L, compute_F never hit the disk inside tight loops.
    for sub_key, sub_file in [
        ("chains", "config/chains.yaml"),
        ("corridors", "config/corridors.yaml"),
        ("fees", "config/fees.yaml"),
        ("thresholds", "config/thresholds.yaml"),
    ]:
        if sub_key not in config:
            try:
                config[sub_key] = load_config(ROOT_DIR / sub_file)
                logger.info("Pre-loaded config '%s' from %s", sub_key, sub_file)
            except Exception as exc:
                logger.warning("Could not pre-load %s: %s", sub_file, exc)

    # 2. Set seed
    set_seed(args.seed)

    # 3. Create results directory
    results_dir = ROOT_DIR / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    git_hash = get_git_hash()

    print("=" * 65)
    print("  SAFER-AI EXPERIMENT PIPELINE")
    print(f"  Git Commit: {git_hash} | Seed: {args.seed} | Transactions: {args.n_transactions}")
    print("=" * 65)

    exp_selection = args.experiments
    all_experiments = ["routing", "screening", "ablation", "sensitivity", "feedback"]
    if exp_selection == "all":
        to_run = all_experiments
    else:
        to_run = [exp_selection]

    all_tables: dict[str, pd.DataFrame] = {}
    all_metrics: dict[str, Any] = {}

    with tqdm(to_run, desc="Overall Progress", unit="exp") as pbar:
        for exp_name in pbar:
            pbar.set_description(f"Running {exp_name}")
            print(f"\n>>> Running {exp_name} experiment...")

            exp_result: dict[str, Any] = {}
            if exp_name == "routing":
                exp_result = routing_experiment.run(
                    seed=args.seed,
                    config=config,
                    n_transactions=args.n_transactions,
                )
            elif exp_name == "screening":
                exp_result = screening_experiment.run(
                    seed=args.seed,
                    config=config,
                    n_transactions=args.n_transactions,
                )
            elif exp_name == "ablation":
                exp_result = ablation_experiment.run(
                    seed=args.seed,
                    config=config,
                    n_transactions=args.n_transactions,
                )
            elif exp_name == "sensitivity":
                exp_result = sensitivity_experiment.run(
                    seed=args.seed,
                    config=config,
                    n_transactions=min(args.n_transactions, 200),
                )
            elif exp_name == "feedback":
                exp_result = feedback_loop_experiment.run(
                    seed=args.seed,
                    config=config,
                    n_transactions=args.n_transactions,
                )

            # Save generated tables (CSV, MD, LaTeX)
            tables = exp_result.get("tables", {})
            for tbl_name, df_tbl in tables.items():
                save_table(df_tbl, tbl_name, results_dir)
                all_tables[tbl_name] = df_tbl

            # Save generated figures (300 dpi, 3.5 inches)
            figures = exp_result.get("figures", {})
            for fig_name, fig_obj in figures.items():
                save_figure(fig_obj, fig_name, results_dir)

            # Record metrics
            metrics = exp_result.get("metrics", {})
            all_metrics.update(metrics)

            print(f"Summary metrics for {exp_name}:")
            for m_key, m_val in metrics.items():
                print(f"  - {m_key}: {m_val}")

    # Generate unified REPORT.md
    generate_report(results_dir, all_tables, all_metrics, args.seed, git_hash, config)

    print("\n" + "=" * 65)
    print("Results saved to results/ directory")
    print(f"Run complete. Git hash: {git_hash}")
    print("=" * 65)


if __name__ == "__main__":
    main()

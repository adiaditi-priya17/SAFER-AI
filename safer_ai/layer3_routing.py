"""
Layer 3: Multi-objective route enumeration, latency/cost/failure modeling, and routing optimization.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import functools
import logging
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from safer_ai.layer1_input import TransactionRequest
from safer_ai.utils import ROOT_DIR, SYNTHETIC_TRACE_LABEL, load_config, normalize_weights

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Trace file cache — reads each CSV at most once per process lifetime.
# Using a module-level dict keyed on the resolved Path string so that
# repeated calls to _load_chain_trace / _load_bridge_trace during experiment
# loops incur zero I/O after the first load.
# ---------------------------------------------------------------------------
_TRACE_CACHE: dict[str, pd.DataFrame] = {}


@dataclass
class Route:
    """
    Candidate settlement path through blockchain infrastructure.

    Attributes:
        route_id: Unique descriptor for this path.
        chain: Primary execution blockchain.
        stablecoin: Denominated asset (USDC, USDT, DAI).
        bridge: Optional cross-chain bridge identifier (or None for direct).
        hops: Ordered sequence of blockchain hops involved.
        C: Estimated total cost in USD.
        L: Estimated total latency in seconds.
        F: Estimated end-to-end failure probability (0.0 to 1.0).
    """

    route_id: str
    chain: str
    stablecoin: str
    bridge: Optional[str]
    hops: list[str]
    C: float
    L: float
    F: float


@dataclass
class RouteOptResult:
    """
    Outcome of multi-objective optimization across candidate routes.

    Attributes:
        best_route: Selected optimal route, or None if no feasible path exists.
        all_routes: All enumerated routes evaluated during optimization.
        rejection_reasons: Mapping from route_id to violated constraints.
        objective_scores: Mapping from route_id to normalized scalar objective score.
        exception_msg: Explanation message if fallbacks were triggered or optimization failed.
    """

    best_route: Optional[Route]
    all_routes: list[Route]
    rejection_reasons: dict[str, list[str]] = field(default_factory=dict)
    objective_scores: dict[str, float] = field(default_factory=dict)
    exception_msg: Optional[str] = None


def _load_chain_trace(chain_id: str, chains_cfg: Optional[dict[str, Any]] = None) -> pd.DataFrame:
    """
    Read real or synthetic transaction trace data for a chain.

    Falls back to synthetic config mean parameters if trace file is absent.
    Returns a single-row DataFrame of pre-aggregated mean statistics, cached
    in-memory for the process lifetime to avoid repeated disk I/O and DataFrame
    aggregation during experiment loops.
    """
    trace_path = ROOT_DIR / "data" / "traces" / f"{chain_id}.csv"
    cache_key = str(trace_path)
    if cache_key in _TRACE_CACHE:
        return _TRACE_CACHE[cache_key]

    if trace_path.is_file():
        try:
            raw_df = pd.read_csv(trace_path)
            # Pre-aggregate to a single-row summary — eliminates per-call .mean() overhead
            summary: dict[str, Any] = {}
            for col in ("gas_fee_usd", "confirmation_latency_s", "success"):
                if col in raw_df.columns and not raw_df[col].empty:
                    summary[col] = float(raw_df[col].mean())
            if "source" in raw_df.columns:
                summary["source"] = raw_df["source"].iloc[0]
            df = pd.DataFrame([summary])
            _TRACE_CACHE[cache_key] = df
            return df
        except Exception as exc:
            logger.warning("Error reading trace file %s: %s", trace_path, exc)

    logger.warning("%s: Missing trace data for chain '%s', using config mean", SYNTHETIC_TRACE_LABEL, chain_id)
    if chains_cfg is None:
        try:
            chains_cfg = load_config("config/chains.yaml")
        except Exception:
            chains_cfg = {}

    chain_info = chains_cfg.get("chains", {}).get(chain_id, {})
    gas_mean = float(chain_info.get("base_gas_fee_usd", {}).get("mean", 1.0))
    lat_mean = float(chain_info.get("confirmation_latency_s", {}).get("mean", 30.0))
    fail_rate = float(chain_info.get("failure_rate", 0.005))

    df = pd.DataFrame(
        [
            {
                "gas_fee_usd": gas_mean,
                "confirmation_latency_s": lat_mean,
                "success": 1 if fail_rate < 0.5 else 0,
                "source": SYNTHETIC_TRACE_LABEL,
            }
        ]
    )
    _TRACE_CACHE[cache_key] = df
    return df


def _load_bridge_trace(
    bridge_key: str, chains_cfg: Optional[dict[str, Any]] = None
) -> pd.DataFrame:
    """
    Read real or synthetic trace data for a cross-chain bridge.

    Results are cached in-memory for the process lifetime to avoid repeated disk I/O
    during experiment loops.
    """
    # Check key and ID variants
    possible_files = [
        ROOT_DIR / "data" / "traces" / f"{bridge_key}_bridge.csv",
        ROOT_DIR / "data" / "traces" / f"{bridge_key}.csv",
    ]
    for p in possible_files:
        cache_key = str(p)
        if cache_key in _TRACE_CACHE:
            return _TRACE_CACHE[cache_key]
        if p.is_file():
            try:
                raw_df = pd.read_csv(p)
                # Pre-aggregate to a single-row summary
                summary: dict[str, Any] = {}
                for col in ("bridge_fee_usd", "bridge_latency_s", "bridge_success"):
                    if col in raw_df.columns and not raw_df[col].empty:
                        summary[col] = float(raw_df[col].mean())
                if "source" in raw_df.columns:
                    summary["source"] = raw_df["source"].iloc[0]
                df = pd.DataFrame([summary])
                _TRACE_CACHE[cache_key] = df
                return df
            except Exception as exc:
                logger.warning("Error reading bridge trace %s: %s", p, exc)

    # Fallback cache key based on bridge_key
    fallback_key = f"__bridge_fallback__{bridge_key}"
    if fallback_key in _TRACE_CACHE:
        return _TRACE_CACHE[fallback_key]

    logger.warning(
        "%s: Missing trace data for bridge '%s', using config mean",
        SYNTHETIC_TRACE_LABEL,
        bridge_key,
    )
    if chains_cfg is None:
        try:
            chains_cfg = load_config("config/chains.yaml")
        except Exception:
            chains_cfg = {}

    bridges = chains_cfg.get("bridges", {})
    bridge_info = bridges.get(bridge_key)
    if not bridge_info:
        for b_name, b_data in bridges.items():
            if b_data.get("id") == bridge_key:
                bridge_info = b_data
                break

    fee_mean = float(bridge_info.get("fee_usd", {}).get("mean", 2.0)) if bridge_info else 2.0
    lat_mean = float(bridge_info.get("latency_s", {}).get("mean", 900.0)) if bridge_info else 900.0
    fail_rate = float(bridge_info.get("failure_rate", 0.01)) if bridge_info else 0.01

    df = pd.DataFrame(
        [
            {
                "bridge_fee_usd": fee_mean,
                "bridge_latency_s": lat_mean,
                "bridge_success": 1 if fail_rate < 0.5 else 0,
                "source": SYNTHETIC_TRACE_LABEL,
            }
        ]
    )
    _TRACE_CACHE[fallback_key] = df
    return df


def compute_C(
    chain: str,
    stablecoin: str,
    bridge: Optional[str],
    tx: TransactionRequest,
    trace_df: pd.DataFrame,
    fees_cfg: dict[str, Any],
    chains_cfg: Optional[dict[str, Any]] = None,
) -> float:
    """
    Compute total estimated cost C(r) in USD.

    Formula:
        C = mean(gas_fee) + fx_spread * amount + onramp_fee + offramp_fee
            + (bridge_fee_fraction * amount + bridge_fixed_fee if bridged)
            + slippage(amount)
    """
    # 1. Base gas fee — trace_df is a pre-aggregated single-row DataFrame; use scalar access.
    if "gas_fee_usd" in trace_df.columns and not trace_df["gas_fee_usd"].empty:
        gas_fee = float(trace_df["gas_fee_usd"].iat[0])
    else:
        gas_fee = 1.0

    # 2. FX spread fraction
    fx_spread_table = fees_cfg.get("fx_spread", {})
    fx_pair = f"{tx.currency}_{stablecoin}"
    fx_fraction = float(fx_spread_table.get(fx_pair, fx_spread_table.get("default", 0.0100)))
    fx_cost = fx_fraction * tx.amount

    # 3. Tiered On-ramp fee
    onramp_bands = fees_cfg.get("onramp_fee_usd", {}).get("bands", [])
    onramp_fee = 15.0
    for band in onramp_bands:
        max_amt = float(band.get("max_amount", float("inf")))
        if tx.amount <= max_amt:
            onramp_fee = float(band.get("fee", 15.0))
            break

    # 4. Tiered Off-ramp fee
    offramp_bands = fees_cfg.get("offramp_fee_usd", {}).get("bands", [])
    offramp_fee = 15.0
    for band in offramp_bands:
        max_amt = float(band.get("max_amount", float("inf")))
        if tx.amount <= max_amt:
            offramp_fee = float(band.get("fee", 15.0))
            break

    # 5. Bridge fee (if applicable)
    bridge_cost = 0.0
    if bridge:
        bridge_frac = float(fees_cfg.get("bridge_fee_fraction", 0.0010))
        b_trace = _load_bridge_trace(bridge, chains_cfg)
        if "bridge_fee_usd" in b_trace.columns and not b_trace["bridge_fee_usd"].empty:
            b_fixed = float(b_trace["bridge_fee_usd"].iat[0])
        else:
            b_fixed = 2.0
        bridge_cost = (bridge_frac * tx.amount) + b_fixed

    # 6. DEX slippage
    slippage_cfg = fees_cfg.get("slippage", {})
    thresh = float(slippage_cfg.get("threshold_usd", 50000.0))
    rate_per_dollar = float(slippage_cfg.get("rate_per_dollar", 0.000002))
    max_rate = float(slippage_cfg.get("max_rate", 0.0050))

    slippage_cost = 0.0
    if tx.amount > thresh:
        excess = tx.amount - thresh
        eff_rate = min(rate_per_dollar * excess, max_rate)
        slippage_cost = eff_rate * tx.amount

    total_cost = gas_fee + fx_cost + onramp_fee + offramp_fee + bridge_cost + slippage_cost
    return round(float(total_cost), 4)


def compute_cost_breakdown(
    chain: str,
    stablecoin: str,
    bridge: Optional[str],
    tx: TransactionRequest,
    trace_df: pd.DataFrame,
    fees_cfg: dict[str, Any],
    chains_cfg: Optional[dict[str, Any]] = None,
) -> dict[str, float]:
    """
    Return the individual cost components that sum to C(r).
    Keys: gas_fee, fx_spread, onramp_fee, offramp_fee, bridge_fee, slippage.
    """
    gas_fee = float(trace_df["gas_fee_usd"].iat[0]) if "gas_fee_usd" in trace_df.columns and not trace_df["gas_fee_usd"].empty else 1.0

    fx_spread_table = fees_cfg.get("fx_spread", {})
    fx_fraction = float(fx_spread_table.get(f"{tx.currency}_{stablecoin}", fx_spread_table.get("default", 0.01)))
    fx_cost = fx_fraction * tx.amount

    onramp_fee = 15.0
    for band in fees_cfg.get("onramp_fee_usd", {}).get("bands", []):
        if tx.amount <= float(band.get("max_amount", float("inf"))):
            onramp_fee = float(band.get("fee", 15.0))
            break

    offramp_fee = 15.0
    for band in fees_cfg.get("offramp_fee_usd", {}).get("bands", []):
        if tx.amount <= float(band.get("max_amount", float("inf"))):
            offramp_fee = float(band.get("fee", 15.0))
            break

    bridge_cost = 0.0
    if bridge:
        b_trace = _load_bridge_trace(bridge, chains_cfg)
        b_fixed = float(b_trace["bridge_fee_usd"].iat[0]) if "bridge_fee_usd" in b_trace.columns else 2.0
        bridge_cost = (float(fees_cfg.get("bridge_fee_fraction", 0.001)) * tx.amount) + b_fixed

    slippage_cfg = fees_cfg.get("slippage", {})
    thresh = float(slippage_cfg.get("threshold_usd", 50000.0))
    slippage_cost = 0.0
    if tx.amount > thresh:
        excess = tx.amount - thresh
        eff_rate = min(float(slippage_cfg.get("rate_per_dollar", 0.000002)) * excess, float(slippage_cfg.get("max_rate", 0.005)))
        slippage_cost = eff_rate * tx.amount

    return {
        "gas_fee": round(gas_fee, 4),
        "fx_spread": round(fx_cost, 4),
        "onramp_fee": round(onramp_fee, 4),
        "offramp_fee": round(offramp_fee, 4),
        "bridge_fee": round(bridge_cost, 4),
        "slippage": round(slippage_cost, 4),
    }


def compute_L(
    chain: str,
    bridge: Optional[str],
    trace_df: pd.DataFrame,
    fees_cfg: Optional[dict[str, Any]] = None,
    chains_cfg: Optional[dict[str, Any]] = None,
) -> float:
    """
    Compute total estimated settlement latency L(r) in seconds.

    Formula:
        L = mean(confirmation_latency_s) + mean(bridge_latency_s if bridged)
    """
    if "confirmation_latency_s" in trace_df.columns and not trace_df["confirmation_latency_s"].empty:
        latency = float(trace_df["confirmation_latency_s"].iat[0])
    else:
        latency = 30.0

    if bridge:
        b_trace = _load_bridge_trace(bridge, chains_cfg)
        if "bridge_latency_s" in b_trace.columns and not b_trace["bridge_latency_s"].empty:
            latency += float(b_trace["bridge_latency_s"].iat[0])
        else:
            latency += 900.0

    return round(float(latency), 2)


def compute_F(
    chain: str,
    bridge: Optional[str],
    trace_df: pd.DataFrame,
    chains_cfg: Optional[dict[str, Any]],
) -> float:
    """
    Compute total estimated failure probability F(r).

    Formula:
        F(r) = 1 - product(1 - F_i for each hop)
    """
    hops = [chain]
    bridge_failure_rate = 0.0

    if bridge and chains_cfg:
        bridges = chains_cfg.get("bridges", {})
        bridge_info = bridges.get(bridge)
        if not bridge_info:
            for b_k, b_v in bridges.items():
                if b_v.get("id") == bridge or b_k == bridge:
                    bridge_info = b_v
                    break
        if bridge_info:
            from_chain = bridge_info.get("from_chain")
            if from_chain and from_chain not in hops:
                hops.insert(0, from_chain)
            bridge_failure_rate = float(bridge_info.get("failure_rate", 0.010))

    hop_failure_rates: list[float] = []
    for hop in hops:
        chain_info = chains_cfg.get("chains", {}).get(hop, {}) if chains_cfg else {}
        f_rate = float(chain_info.get("failure_rate", 0.005))
        hop_failure_rates.append(f_rate)

    if bridge:
        hop_failure_rates.append(bridge_failure_rate)

    prob_success = 1.0
    for f_i in hop_failure_rates:
        clamped_f = min(max(f_i, 0.0), 1.0)
        prob_success *= (1.0 - clamped_f)

    return round(float(1.0 - prob_success), 5)


def enumerate_routes(tx: TransactionRequest, config: Optional[dict[str, Any]] = None) -> list[Route]:
    """
    Enumerate all valid direct and bridged routing paths supported by the corridor.

    Args:
        tx: TransactionRequest with corridor jurisdiction details.
        config: Combined configuration dictionary or None to load defaults.

    Returns:
        List of candidate Route instances.
    """
    if config is None:
        config = {}

    chains_cfg = config.get("chains") or load_config("config/chains.yaml")
    corridors_cfg = config.get("corridors") or load_config("config/corridors.yaml")
    fees_cfg = config.get("fees") or load_config("config/fees.yaml")

    # Corridor lookup
    corridors = corridors_cfg.get("corridors", {})
    sender_block = corridors.get(tx.sender_jurisdiction, {})
    corridor_entry = None
    if tx.receiver_jurisdiction in sender_block:
        corridor_entry = sender_block[tx.receiver_jurisdiction]
    elif "default" in sender_block:
        corridor_entry = sender_block["default"]
    else:
        corridor_entry = corridors.get("default", {}).get("default", {})

    on_ramp_chains = set(corridor_entry.get("on_ramp", []))
    off_ramp_chains = set(corridor_entry.get("off_ramp", []))

    routes: list[Route] = []
    chains_dict = chains_cfg.get("chains", {})
    bridges_dict = chains_cfg.get("bridges", {})

    for chain_id, chain_info in chains_dict.items():
        if not chain_info.get("enabled", True):
            continue

        stablecoins = chain_info.get("stablecoins", ["USDC"])

        for stablecoin in stablecoins:
            # 1. Direct path check
            if (chain_id in on_ramp_chains) and (chain_id in off_ramp_chains):
                trace_df = _load_chain_trace(chain_id, chains_cfg)
                c_val = compute_C(chain_id, stablecoin, None, tx, trace_df, fees_cfg, chains_cfg)
                l_val = compute_L(chain_id, None, trace_df, fees_cfg, chains_cfg)
                f_val = compute_F(chain_id, None, trace_df, chains_cfg)
                route_id = f"direct_{chain_id}_{stablecoin}"
                routes.append(
                    Route(
                        route_id=route_id,
                        chain=chain_id,
                        stablecoin=stablecoin,
                        bridge=None,
                        hops=[chain_id],
                        C=c_val,
                        L=l_val,
                        F=f_val,
                    )
                )

            # 2. Bridged path check
            # For each bridge whose target is this chain and is in off_ramp, with source in on_ramp
            for bridge_key, bridge_info in bridges_dict.items():
                from_chain = bridge_info.get("from_chain")
                to_chain = bridge_info.get("to_chain")
                bridge_id = bridge_info.get("id", bridge_key)

                if (
                    to_chain == chain_id
                    and to_chain in off_ramp_chains
                    and from_chain in on_ramp_chains
                ):
                    trace_df = _load_chain_trace(to_chain, chains_cfg)
                    c_val = compute_C(
                        to_chain, stablecoin, bridge_key, tx, trace_df, fees_cfg, chains_cfg
                    )
                    l_val = compute_L(to_chain, bridge_key, trace_df, fees_cfg, chains_cfg)
                    f_val = compute_F(to_chain, bridge_key, trace_df, chains_cfg)
                    route_id = f"bridged_{from_chain}_{to_chain}_{stablecoin}_{bridge_id}"
                    routes.append(
                        Route(
                            route_id=route_id,
                            chain=to_chain,
                            stablecoin=stablecoin,
                            bridge=bridge_id,
                            hops=[from_chain, to_chain],
                            C=c_val,
                            L=l_val,
                            F=f_val,
                        )
                    )

    return routes


def optimise_route(
    routes: list[Route],
    tx: TransactionRequest,
    weights: tuple[float, float, float],
    thresholds: dict[str, Any],
    flags: dict[str, Any],
) -> RouteOptResult:
    """
    Select the optimal execution route via multi-objective constrained scalarization.

    Objective:
        min w1 * (C / c_max) + w2 * (L / t_max) + w3 * F
    Subject to:
        C <= c_max
        L <= t_max
        F <= 0.50

    Args:
        routes: Evaluated candidate Route list.
        tx: Transaction constraints (c_max, t_max).
        weights: Raw objective weights (w1, w2, w3).
        thresholds: Decision thresholds dictionary.
        flags: Feature flags ('disable_fallback', 'disable_risk_gate', etc.).

    Returns:
        RouteOptResult containing the best route or fallback analysis.
    """
    if not routes:
        return RouteOptResult(
            best_route=None,
            all_routes=[],
            rejection_reasons={},
            objective_scores={},
            exception_msg="No viable routes discovered for corridor",
        )

    w1, w2, w3 = normalize_weights(*weights)
    rejection_reasons: dict[str, list[str]] = {}
    objective_scores: dict[str, float] = {}
    feasible_routes: list[Route] = []

    c_max = max(tx.c_max, 0.01)
    t_max = max(tx.t_max, 0.01)

    for route in routes:
        score = (w1 * (route.C / c_max)) + (w2 * (route.L / t_max)) + (w3 * route.F)
        objective_scores[route.route_id] = round(score, 5)

        reasons: list[str] = []
        if route.C > tx.c_max:
            reasons.append(f"Cost ${route.C:.2f} exceeds c_max ${tx.c_max:.2f}")
        if route.L > tx.t_max:
            reasons.append(f"Latency {route.L:.1f}s exceeds t_max {tx.t_max:.1f}s")
        if route.F > 0.50:
            reasons.append(f"Failure probability {route.F:.3f} exceeds tolerance 0.50")

        if reasons:
            rejection_reasons[route.route_id] = reasons
        else:
            feasible_routes.append(route)

    if feasible_routes:
        best = min(feasible_routes, key=lambda r: objective_scores[r.route_id])
        return RouteOptResult(
            best_route=best,
            all_routes=routes,
            rejection_reasons=rejection_reasons,
            objective_scores=objective_scores,
            exception_msg=None,
        )

    # No feasible routes — evaluate fallback policy
    disable_fallback = bool(flags.get("disable_fallback", False))
    if not disable_fallback:
        fallback = min(routes, key=lambda r: objective_scores[r.route_id])
        return RouteOptResult(
            best_route=fallback,
            all_routes=routes,
            rejection_reasons=rejection_reasons,
            objective_scores=objective_scores,
            exception_msg="No feasible route; using fallback",
        )

    return RouteOptResult(
        best_route=None,
        all_routes=routes,
        rejection_reasons=rejection_reasons,
        objective_scores=objective_scores,
        exception_msg="No feasible route and fallback disabled",
    )

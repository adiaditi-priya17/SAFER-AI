
"""
Layer 3: Multi-objective route enumeration, latency/cost/failure modeling,
and routing optimization.

I use this layer to find possible blockchain routes and select the
best route by comparing cost, time, and failure probability.
"""

# I enable postponed evaluation of type annotations.
# This helps Python handle type hints that refer to classes or types
# before they are fully evaluated.
from __future__ import annotations

# I use dataclass to create classes that mainly store data.
# field helps me create default values safely.
from dataclasses import dataclass, field

# I import functools. It is imported in the original code,
# although it is not currently used.
import functools

# I use logging to record warnings and errors.
import logging

# I use Path to work with file and folder paths.
from pathlib import Path

# I import Any and Optional for type hints.
from typing import Any, Optional

# I use pandas to read CSV files and work with tabular data.
import pandas as pd

# I import TransactionRequest from Layer 1.
# It contains the transaction details needed for route calculation.
from safer_ai.layer1_input import TransactionRequest

# I import shared project utilities:
# ROOT_DIR: project root directory.
# SYNTHETIC_TRACE_LABEL: label used when real trace data is missing.
# load_config: reads YAML configuration files.
# normalize_weights: converts objective weights into normalized weights.
from safer_ai.utils import (
    ROOT_DIR,
    SYNTHETIC_TRACE_LABEL,
    load_config,
    normalize_weights,
)

# I create a logger for recording messages from this module.
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# TRACE FILE CACHE
# ---------------------------------------------------------------------------

# I create a dictionary to store already-loaded blockchain trace data.
# The dictionary uses file paths as keys and pandas DataFrames as values.
#
# This prevents the same CSV file from being read repeatedly.
# Once a trace is loaded, I can reuse it from memory.
#
# The cache remains available while this Python process is running.
_TRACE_CACHE: dict[str, pd.DataFrame] = {}


# ---------------------------------------------------------------------------
# ROUTE DATA CLASS
# ---------------------------------------------------------------------------

@dataclass
class Route:
    """
    I use this class to represent one possible blockchain settlement route.

    A route describes how a transaction can travel through blockchain
    infrastructure.

    Attributes:
        route_id: Unique identifier for the route.
        chain: Main blockchain used for execution.
        stablecoin: Stablecoin used, such as USDC, USDT, or DAI.
        bridge: Cross-chain bridge, or None for a direct route.
        hops: Ordered list of blockchains involved.
        C: Estimated total cost in USD.
        L: Estimated total latency in seconds.
        F: Estimated probability of route failure, from 0 to 1.
    """

    # I store a unique name for identifying this route.
    route_id: str

    # I store the blockchain used by this route.
    chain: str

    # I store the stablecoin selected for this route.
    stablecoin: str

    # I store the bridge name when the route uses a bridge.
    # Optional means this value can also be None.
    bridge: Optional[str]

    # I store the sequence of blockchain hops.
    # A direct route may have only one chain.
    hops: list[str]

    # I store the estimated total transaction cost in USD.
    C: float

    # I store the estimated transaction completion time in seconds.
    L: float

    # I store the estimated probability of transaction failure.
    # For example, 0.05 means a 5% failure probability.
    F: float


# ---------------------------------------------------------------------------
# ROUTE OPTIMIZATION RESULT DATA CLASS
# ---------------------------------------------------------------------------

@dataclass
class RouteOptResult:
    """
    I use this class to store the final result of route optimization.

    It contains the selected route, all evaluated routes,
    rejection reasons, and objective scores.
    """

    # I store the best selected route.
    # None means that no route was selected.
    best_route: Optional[Route]

    # I store every route that was evaluated.
    all_routes: list[Route]

    # I store the reasons why individual routes were rejected.
    # Each route ID maps to a list of rejection messages.
    rejection_reasons: dict[str, list[str]] = field(default_factory=dict)

    # I store the calculated objective score for every route.
    objective_scores: dict[str, float] = field(default_factory=dict)

    # I store an optional message about fallback or optimization failure.
    exception_msg: Optional[str] = None


# ---------------------------------------------------------------------------
# LOAD BLOCKCHAIN TRACE DATA
# ---------------------------------------------------------------------------

def _load_chain_trace(
    chain_id: str,
    chains_cfg: Optional[dict[str, Any]] = None
) -> pd.DataFrame:
    """
    I load transaction performance data for a blockchain.

    I first try to read real trace data from a CSV file.

    If the CSV file is missing or cannot be read, I use average values
    from the blockchain configuration file instead.

    I cache the result so that I do not repeatedly read the same file.
    """

    # I construct the expected CSV file path for this blockchain.
    # Example: data/traces/ethereum.csv
    trace_path = ROOT_DIR / "data" / "traces" / f"{chain_id}.csv"

    # I convert the path into a string to use it as a cache key.
    cache_key = str(trace_path)

    # I check whether I have already loaded this file.
    if cache_key in _TRACE_CACHE:

        # I immediately return the cached DataFrame.
        return _TRACE_CACHE[cache_key]

    # I check whether the expected CSV file actually exists.
    if trace_path.is_file():

        try:
            # I read the CSV file into a pandas DataFrame.
            raw_df = pd.read_csv(trace_path)

            # I create a dictionary to store average statistics.
            summary: dict[str, Any] = {}

            # I calculate the average of the available performance columns.
            for col in (
                "gas_fee_usd",
                "confirmation_latency_s",
                "success"
            ):

                # I check that the column exists and contains data.
                if col in raw_df.columns and not raw_df[col].empty:

                    # I calculate its mean and convert it to a float.
                    summary[col] = float(raw_df[col].mean())

            # I preserve the source label if the CSV contains one.
            if "source" in raw_df.columns:
                summary["source"] = raw_df["source"].iloc[0]

            # I convert the summary dictionary into a one-row DataFrame.
            df = pd.DataFrame([summary])

            # I save the result in the cache.
            _TRACE_CACHE[cache_key] = df

            # I return the summarized blockchain statistics.
            return df

        except Exception as exc:

            # I record a warning if reading or processing the CSV fails.
            logger.warning(
                "Error reading trace file %s: %s",
                trace_path,
                exc
            )

    # I reach this point if the file is missing or could not be processed.
    # I warn that I will use synthetic configuration values.
    logger.warning(
        "%s: Missing trace data for chain '%s', using config mean",
        SYNTHETIC_TRACE_LABEL,
        chain_id
    )

    # I load the blockchain configuration if it was not supplied.
    if chains_cfg is None:

        try:
            chains_cfg = load_config("config/chains.yaml")

        except Exception:
            # I use an empty dictionary if configuration loading fails.
            chains_cfg = {}

    # I get the configuration details for the requested blockchain.
    chain_info = chains_cfg.get("chains", {}).get(chain_id, {})

    # I get the configured average gas fee.
    # I use 1.0 USD if the configuration does not provide a value.
    gas_mean = float(
        chain_info.get("base_gas_fee_usd", {}).get("mean", 1.0)
    )

    # I get the configured average confirmation time.
    # I use 30 seconds if no value is available.
    lat_mean = float(
        chain_info.get("confirmation_latency_s", {}).get("mean", 30.0)
    )

    # I get the configured failure rate.
    # I use 0.005, or 0.5%, if it is missing.
    fail_rate = float(chain_info.get("failure_rate", 0.005))

    # I create a one-row DataFrame containing the fallback values.
    df = pd.DataFrame(
        [
            {
                "gas_fee_usd": gas_mean,
                "confirmation_latency_s": lat_mean,

                # I convert the configured failure rate into a simple
                # success indicator: 1 when failure rate is below 50%,
                # otherwise 0.
                "success": 1 if fail_rate < 0.5 else 0,

                # I mark the values as synthetic rather than real trace data.
                "source": SYNTHETIC_TRACE_LABEL,
            }
        ]
    )

    # I cache the fallback DataFrame as well.
    _TRACE_CACHE[cache_key] = df

    # I return the fallback performance statistics.
    return df


# ---------------------------------------------------------------------------
# LOAD BRIDGE TRACE DATA
# ---------------------------------------------------------------------------

def _load_bridge_trace(
    bridge_key: str,
    chains_cfg: Optional[dict[str, Any]] = None
) -> pd.DataFrame:
    """
    I load performance statistics for a cross-chain bridge.

    I search for possible bridge CSV filenames.

    If no usable CSV exists, I use the bridge's configured average
    fee, latency, and failure rate.
    """

    # I prepare two possible filenames for the bridge.
    # This supports both naming conventions used by the project.
    possible_files = [
        ROOT_DIR / "data" / "traces" / f"{bridge_key}_bridge.csv",
        ROOT_DIR / "data" / "traces" / f"{bridge_key}.csv",
    ]

    # I check each possible bridge trace file.
    for p in possible_files:

        # I create a cache key from the current file path.
        cache_key = str(p)

        # I reuse previously loaded data when it is already cached.
        if cache_key in _TRACE_CACHE:
            return _TRACE_CACHE[cache_key]

        # I check whether this possible file exists.
        if p.is_file():

            try:
                # I read the bridge CSV file.
                raw_df = pd.read_csv(p)

                # I create a dictionary for average bridge statistics.
                summary: dict[str, Any] = {}

                # I calculate averages for available bridge columns.
                for col in (
                    "bridge_fee_usd",
                    "bridge_latency_s",
                    "bridge_success"
                ):

                    # I calculate the average when the column is available.
                    if col in raw_df.columns and not raw_df[col].empty:
                        summary[col] = float(raw_df[col].mean())

                # I retain the data source label when available.
                if "source" in raw_df.columns:
                    summary["source"] = raw_df["source"].iloc[0]

                # I convert the summary into a one-row DataFrame.
                df = pd.DataFrame([summary])

                # I save the DataFrame in memory.
                _TRACE_CACHE[cache_key] = df

                # I return the loaded bridge statistics.
                return df

            except Exception as exc:

                # I log a warning if the bridge CSV cannot be processed.
                logger.warning(
                    "Error reading bridge trace %s: %s",
                    p,
                    exc
                )

    # I create a separate cache key for synthetic bridge data.
    fallback_key = f"__bridge_fallback__{bridge_key}"

    # I reuse the synthetic fallback if I have already created it.
    if fallback_key in _TRACE_CACHE:
        return _TRACE_CACHE[fallback_key]

    # I warn that real bridge trace data is unavailable.
    logger.warning(
        "%s: Missing trace data for bridge '%s', using config mean",
        SYNTHETIC_TRACE_LABEL,
        bridge_key,
    )

    # I load the chain configuration when it was not supplied.
    if chains_cfg is None:

        try:
            chains_cfg = load_config("config/chains.yaml")

        except Exception:
            chains_cfg = {}

    # I get the bridges section from the configuration.
    bridges = chains_cfg.get("bridges", {})

    # I first try to find the bridge using its configuration key.
    bridge_info = bridges.get(bridge_key)

    # If the key did not match, I search using the bridge's ID.
    if not bridge_info:

        for b_name, b_data in bridges.items():

            if b_data.get("id") == bridge_key:
                bridge_info = b_data
                break

    # I get the average bridge fee from the configuration.
    # I use 2 USD if the bridge information is unavailable.
    fee_mean = (
        float(bridge_info.get("fee_usd", {}).get("mean", 2.0))
        if bridge_info else 2.0
    )

    # I get the average bridge latency.
    # I use 900 seconds, or 15 minutes, as the default.
    lat_mean = (
        float(bridge_info.get("latency_s", {}).get("mean", 900.0))
        if bridge_info else 900.0
    )

    # I get the configured bridge failure rate.
    # I use 1% when the value is unavailable.
    fail_rate = (
        float(bridge_info.get("failure_rate", 0.01))
        if bridge_info else 0.01
    )

    # I create a one-row DataFrame containing the fallback bridge values.
    df = pd.DataFrame(
        [
            {
                "bridge_fee_usd": fee_mean,
                "bridge_latency_s": lat_mean,

                # I convert the failure rate into a basic success indicator.
                "bridge_success": 1 if fail_rate < 0.5 else 0,

                # I identify this as synthetic data.
                "source": SYNTHETIC_TRACE_LABEL,
            }
        ]
    )

    # I cache the synthetic bridge statistics.
    _TRACE_CACHE[fallback_key] = df

    # I return the fallback bridge data.
    return df


# ---------------------------------------------------------------------------
# CALCULATE TOTAL TRANSACTION COST
# ---------------------------------------------------------------------------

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
    I calculate the estimated total cost C(r) of a route in USD.

    The cost includes:

    1. Blockchain gas fee.
    2. Currency conversion spread.
    3. On-ramp fee.
    4. Off-ramp fee.
    5. Bridge fee, when a bridge is used.
    6. DEX slippage, when the transaction amount is large.

    Formula:
        C = gas fee + FX cost + on-ramp fee + off-ramp fee
            + bridge cost + slippage cost
    """

    # 1. BASE GAS FEE

    # I check whether the trace DataFrame contains a gas fee.
    if "gas_fee_usd" in trace_df.columns and not trace_df["gas_fee_usd"].empty:

        # I read the first row's gas fee.
        # The trace loader has already calculated the average.
        gas_fee = float(trace_df["gas_fee_usd"].iat[0])

    else:

        # I use 1 USD when gas fee information is unavailable.
        gas_fee = 1.0

    # 2. FOREIGN EXCHANGE (FX) SPREAD

    # I get the FX spread configuration.
    fx_spread_table = fees_cfg.get("fx_spread", {})

    # I construct the currency pair.
    # Example: INR_USDC.
    fx_pair = f"{tx.currency}_{stablecoin}"

    # I get the specific currency-pair spread.
    # If the pair is missing, I use the default spread of 1%.
    fx_fraction = float(
        fx_spread_table.get(
            fx_pair,
            fx_spread_table.get("default", 0.0100)
        )
    )

    # I calculate the currency conversion cost.
    fx_cost = fx_fraction * tx.amount

    # 3. TIERED ON-RAMP FEE

    # I get the configured on-ramp fee bands.
    # Different transaction amounts can have different fees.
    onramp_bands = fees_cfg.get("onramp_fee_usd", {}).get("bands", [])

    # I start with a default on-ramp fee of 15 USD.
    onramp_fee = 15.0

    # I check the configured fee bands one by one.
    for band in onramp_bands:

        # I get the maximum transaction amount for this fee band.
        max_amt = float(band.get("max_amount", float("inf")))

        # I check whether the transaction amount fits this band.
        if tx.amount <= max_amt:

            # I use the fee configured for the matching band.
            onramp_fee = float(band.get("fee", 15.0))

            # I stop because I found the matching band.
            break

    # 4. TIERED OFF-RAMP FEE

    # I get the configured off-ramp fee bands.
    offramp_bands = fees_cfg.get("offramp_fee_usd", {}).get("bands", [])

    # I start with a default off-ramp fee of 15 USD.
    offramp_fee = 15.0

    # I search for the fee band that matches the transaction amount.
    for band in offramp_bands:

        # I read the maximum amount allowed in this band.
        max_amt = float(band.get("max_amount", float("inf")))

        if tx.amount <= max_amt:

            # I use the fee associated with the matching band.
            offramp_fee = float(band.get("fee", 15.0))

            # I stop checking further bands.
            break

    # 5. BRIDGE FEE

    # I initialize bridge cost to zero.
    # A direct route does not need a bridge.
    bridge_cost = 0.0

    # I calculate bridge costs only when a bridge is selected.
    if bridge:

        # I get the percentage-based bridge fee.
        # I use 0.1% when the configuration does not specify a value.
        bridge_frac = float(
            fees_cfg.get("bridge_fee_fraction", 0.0010)
        )

        # I load the bridge's trace data.
        b_trace = _load_bridge_trace(bridge, chains_cfg)

        # I read the fixed bridge fee if available.
        if (
            "bridge_fee_usd" in b_trace.columns
            and not b_trace["bridge_fee_usd"].empty
        ):
            b_fixed = float(b_trace["bridge_fee_usd"].iat[0])

        else:

            # I use 2 USD when fixed bridge fee data is unavailable.
            b_fixed = 2.0

        # I calculate percentage-based fee plus fixed fee.
        bridge_cost = (bridge_frac * tx.amount) + b_fixed

    # 6. DEX SLIPPAGE

    # I get the slippage configuration.
    slippage_cfg = fees_cfg.get("slippage", {})

    # I read the transaction amount above which slippage is applied.
    thresh = float(slippage_cfg.get("threshold_usd", 50000.0))

    # I read the slippage growth rate.
    rate_per_dollar = float(
        slippage_cfg.get("rate_per_dollar", 0.000002)
    )

    # I read the maximum allowed slippage rate.
    max_rate = float(slippage_cfg.get("max_rate", 0.0050))

    # I initially assume that slippage cost is zero.
    slippage_cost = 0.0

    # I apply slippage only when the transaction exceeds the threshold.
    if tx.amount > thresh:

        # I calculate how much the transaction exceeds the threshold.
        excess = tx.amount - thresh

        # I calculate the effective slippage rate.
        # min() ensures that the rate does not exceed max_rate.
        eff_rate = min(rate_per_dollar * excess, max_rate)

        # I calculate the monetary slippage cost.
        slippage_cost = eff_rate * tx.amount

    # I add every cost component to calculate the total route cost.
    total_cost = (
        gas_fee
        + fx_cost
        + onramp_fee
        + offramp_fee
        + bridge_cost
        + slippage_cost
    )

    # I return the total cost rounded to four decimal places.
    return round(float(total_cost), 4)


# ---------------------------------------------------------------------------
# CALCULATE INDIVIDUAL COST COMPONENTS
# ---------------------------------------------------------------------------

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
    I calculate the individual components of route cost.

    Unlike compute_C(), this function returns a dictionary
    so that I can see where the transaction cost comes from.
    """

    # I read the gas fee from the trace DataFrame.
    # I use 1 USD if the column is unavailable.
    gas_fee = (
        float(trace_df["gas_fee_usd"].iat[0])
        if "gas_fee_usd" in trace_df.columns
        and not trace_df["gas_fee_usd"].empty
        else 1.0
    )

    # I get the FX spread configuration.
    fx_spread_table = fees_cfg.get("fx_spread", {})

    # I find the spread for the transaction currency and stablecoin.
    # I use 1% as the default spread.
    fx_fraction = float(
        fx_spread_table.get(
            f"{tx.currency}_{stablecoin}",
            fx_spread_table.get("default", 0.01)
        )
    )

    # I calculate the currency conversion cost.
    fx_cost = fx_fraction * tx.amount

    # I initialize the on-ramp fee with its default value.
    onramp_fee = 15.0

    # I search for the matching on-ramp fee band.
    for band in fees_cfg.get("onramp_fee_usd", {}).get("bands", []):

        if tx.amount <= float(band.get("max_amount", float("inf"))):

            # I use the fee from the matching band.
            onramp_fee = float(band.get("fee", 15.0))
            break

    # I initialize the off-ramp fee.
    offramp_fee = 15.0

    # I search for the matching off-ramp fee band.
    for band in fees_cfg.get("offramp_fee_usd", {}).get("bands", []):

        if tx.amount <= float(band.get("max_amount", float("inf"))):

            # I use the fee from the matching band.
            offramp_fee = float(band.get("fee", 15.0))
            break

    # I assume there is no bridge fee initially.
    bridge_cost = 0.0

    # I calculate bridge cost only when the route uses a bridge.
    if bridge:

        # I load the bridge trace statistics.
        b_trace = _load_bridge_trace(bridge, chains_cfg)

        # I read the fixed bridge fee if the column exists.
        # Otherwise, I use 2 USD.
        b_fixed = (
            float(b_trace["bridge_fee_usd"].iat[0])
            if "bridge_fee_usd" in b_trace.columns
            else 2.0
        )

        # I add the percentage fee and fixed fee.
        bridge_cost = (
            float(fees_cfg.get("bridge_fee_fraction", 0.001))
            * tx.amount
        ) + b_fixed

    # I load the slippage configuration.
    slippage_cfg = fees_cfg.get("slippage", {})

    # I read the threshold above which slippage is applied.
    thresh = float(slippage_cfg.get("threshold_usd", 50000.0))

    # I initialize slippage cost to zero.
    slippage_cost = 0.0

    # I calculate slippage only when the amount exceeds the threshold.
    if tx.amount > thresh:

        # I calculate the amount above the threshold.
        excess = tx.amount - thresh

        # I calculate the slippage rate without exceeding its maximum.
        eff_rate = min(
            float(slippage_cfg.get("rate_per_dollar", 0.000002))
            * excess,
            float(slippage_cfg.get("max_rate", 0.005))
        )

        # I calculate the slippage cost.
        slippage_cost = eff_rate * tx.amount

    # I return every cost component separately.
    # I round each amount to four decimal places.
    return {
        "gas_fee": round(gas_fee, 4),
        "fx_spread": round(fx_cost, 4),
        "onramp_fee": round(onramp_fee, 4),
        "offramp_fee": round(offramp_fee, 4),
        "bridge_fee": round(bridge_cost, 4),
        "slippage": round(slippage_cost, 4),
    }


# ---------------------------------------------------------------------------
# CALCULATE ROUTE LATENCY
# ---------------------------------------------------------------------------

def compute_L(
    chain: str,
    bridge: Optional[str],
    trace_df: pd.DataFrame,
    fees_cfg: Optional[dict[str, Any]] = None,
    chains_cfg: Optional[dict[str, Any]] = None,
) -> float:
    """
    I calculate the estimated total settlement time L(r) in seconds.

    Formula:
        L = blockchain confirmation time
            + bridge latency, when a bridge is used
    """

    # I check whether blockchain confirmation latency is available.
    if (
        "confirmation_latency_s" in trace_df.columns
        and not trace_df["confirmation_latency_s"].empty
    ):

        # I read the average confirmation time.
        latency = float(trace_df["confirmation_latency_s"].iat[0])

    else:

        # I use 30 seconds when confirmation time is unavailable.
        latency = 30.0

    # I add bridge latency only when the route uses a bridge.
    if bridge:

        # I load the bridge trace data.
        b_trace = _load_bridge_trace(bridge, chains_cfg)

        # I check whether bridge latency is available.
        if (
            "bridge_latency_s" in b_trace.columns
            and not b_trace["bridge_latency_s"].empty
        ):

            # I add the bridge's average latency.
            latency += float(b_trace["bridge_latency_s"].iat[0])

        else:

            # I add 900 seconds as the fallback bridge latency.
            latency += 900.0

    # I return the total latency rounded to two decimal places.
    return round(float(latency), 2)


# ---------------------------------------------------------------------------
# CALCULATE ROUTE FAILURE PROBABILITY
# ---------------------------------------------------------------------------

def compute_F(
    chain: str,
    bridge: Optional[str],
    trace_df: pd.DataFrame,
    chains_cfg: Optional[dict[str, Any]],
) -> float:
    """
    I calculate the estimated probability that a route will fail.

    Formula:
        F(r) = 1 - product(1 - F_i)

    F_i represents the failure probability of each component.

    I combine the probabilities of the blockchain hops
    and the bridge, when one is used.
    """

    # I initially consider the destination blockchain as the only hop.
    hops = [chain]

    # I initialize bridge failure probability to zero.
    bridge_failure_rate = 0.0

    # I inspect bridge configuration when a bridge and configuration exist.
    if bridge and chains_cfg:

        # I get all configured bridges.
        bridges = chains_cfg.get("bridges", {})

        # I first try to find the bridge by its configuration key.
        bridge_info = bridges.get(bridge)

        # If it is not found, I search by bridge ID or key.
        if not bridge_info:

            for b_k, b_v in bridges.items():

                if b_v.get("id") == bridge or b_k == bridge:
                    bridge_info = b_v
                    break

        # I use the bridge details when a matching entry is found.
        if bridge_info:

            # I find the blockchain from which the bridge starts.
            from_chain = bridge_info.get("from_chain")

            # I add the source blockchain to the hop list if needed.
            if from_chain and from_chain not in hops:
                hops.insert(0, from_chain)

            # I read the bridge's failure probability.
            bridge_failure_rate = float(
                bridge_info.get("failure_rate", 0.010)
            )

    # I create a list to store failure probabilities for each hop.
    hop_failure_rates: list[float] = []

    # I calculate the failure probability of each blockchain.
    for hop in hops:

        # I get the configuration for the current blockchain.
        chain_info = (
            chains_cfg.get("chains", {}).get(hop, {})
            if chains_cfg else {}
        )

        # I read the blockchain failure rate.
        # I use 0.005, or 0.5%, when it is missing.
        f_rate = float(chain_info.get("failure_rate", 0.005))

        # I add the failure rate to the list.
        hop_failure_rates.append(f_rate)

    # I include bridge failure probability when a bridge is used.
    if bridge:
        hop_failure_rates.append(bridge_failure_rate)

    # I initially assume that every component succeeds.
    prob_success = 1.0

    # I calculate the combined probability of all components succeeding.
    for f_i in hop_failure_rates:

        # I keep each failure probability within the range 0 to 1.
        clamped_f = min(max(f_i, 0.0), 1.0)

        # I multiply the success probability of this component.
        prob_success *= (1.0 - clamped_f)

    # I calculate failure probability as one minus success probability.
    # I return the result rounded to five decimal places.
    return round(float(1.0 - prob_success), 5)


# ---------------------------------------------------------------------------
# ENUMERATE ALL POSSIBLE ROUTES
# ---------------------------------------------------------------------------

def enumerate_routes(
    tx: TransactionRequest,
    config: Optional[dict[str, Any]] = None
) -> list[Route]:
    """
    I discover all possible direct and bridged routes for a transaction.

    I use:
        - Transaction sender and receiver jurisdictions.
        - Supported on-ramp blockchains.
        - Supported off-ramp blockchains.
        - Enabled blockchains.
        - Supported stablecoins.
        - Configured bridges.

    I calculate cost, latency, and failure probability for every route.
    """

    # I create an empty configuration dictionary when none is provided.
    if config is None:
        config = {}

    # I load blockchain configuration if it was not supplied.
    chains_cfg = (
        config.get("chains")
        or load_config("config/chains.yaml")
    )

    # I load corridor configuration if it was not supplied.
    corridors_cfg = (
        config.get("corridors")
        or load_config("config/corridors.yaml")
    )

    # I load fee configuration if it was not supplied.
    fees_cfg = (
        config.get("fees")
        or load_config("config/fees.yaml")
    )

    # I get the corridor definitions.
    corridors = corridors_cfg.get("corridors", {})

    # I find the configuration for the sender's jurisdiction.
    sender_block = corridors.get(tx.sender_jurisdiction, {})

    # I initialize the selected corridor entry.
    corridor_entry = None

    # I first look for a specific sender-to-receiver corridor.
    if tx.receiver_jurisdiction in sender_block:

        corridor_entry = sender_block[tx.receiver_jurisdiction]

    # If no specific corridor exists, I try the sender's default corridor.
    elif "default" in sender_block:

        corridor_entry = sender_block["default"]

    # If that is also unavailable, I use the global default corridor.
    else:

        corridor_entry = corridors.get("default", {}).get("default", {})

    # I get the blockchains permitted for receiving funds.
    # These are the on-ramp chains.
    on_ramp_chains = set(corridor_entry.get("on_ramp", []))

    # I get the blockchains permitted for sending funds out.
    # These are the off-ramp chains.
    off_ramp_chains = set(corridor_entry.get("off_ramp", []))

    # I create an empty list to store all discovered routes.
    routes: list[Route] = []

    # I get the configured blockchain definitions.
    chains_dict = chains_cfg.get("chains", {})

    # I get the configured bridge definitions.
    bridges_dict = chains_cfg.get("bridges", {})

    # I examine every configured blockchain.
    for chain_id, chain_info in chains_dict.items():

        # I skip a blockchain if it is disabled.
        if not chain_info.get("enabled", True):
            continue

        # I get the stablecoins supported by this blockchain.
        # I use USDC if the configuration does not provide a list.
        stablecoins = chain_info.get("stablecoins", ["USDC"])

        # I evaluate each supported stablecoin separately.
        for stablecoin in stablecoins:

            # -----------------------------------------------------------
            # 1. DIRECT ROUTE
            # -----------------------------------------------------------

            # I can use a direct route when the same blockchain
            # supports both the on-ramp and off-ramp.
            if (
                (chain_id in on_ramp_chains)
                and (chain_id in off_ramp_chains)
            ):

                # I load performance statistics for this blockchain.
                trace_df = _load_chain_trace(chain_id, chains_cfg)

                # I calculate direct-route transaction cost.
                # I pass None because this route does not use a bridge.
                c_val = compute_C(
                    chain_id,
                    stablecoin,
                    None,
                    tx,
                    trace_df,
                    fees_cfg,
                    chains_cfg
                )

                # I calculate direct-route latency.
                l_val = compute_L(
                    chain_id,
                    None,
                    trace_df,
                    fees_cfg,
                    chains_cfg
                )

                # I calculate direct-route failure probability.
                f_val = compute_F(
                    chain_id,
                    None,
                    trace_df,
                    chains_cfg
                )

                # I create a unique identifier for the direct route.
                route_id = f"direct_{chain_id}_{stablecoin}"

                # I create and store the direct Route object.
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

            # -----------------------------------------------------------
            # 2. BRIDGED ROUTE
            # -----------------------------------------------------------

            # I check every configured bridge to discover possible
            # routes between different blockchains.
            for bridge_key, bridge_info in bridges_dict.items():

                # I get the source blockchain of the bridge.
                from_chain = bridge_info.get("from_chain")

                # I get the destination blockchain of the bridge.
                to_chain = bridge_info.get("to_chain")

                # I get the bridge ID.
                # I use its configuration key if no ID is provided.
                bridge_id = bridge_info.get("id", bridge_key)

                # I accept the bridge when:
                # 1. Its destination is the blockchain being examined.
                # 2. That destination is allowed as an off-ramp.
                # 3. Its source is allowed as an on-ramp.
                if (
                    to_chain == chain_id
                    and to_chain in off_ramp_chains
                    and from_chain in on_ramp_chains
                ):

                    # I load performance data for the destination chain.
                    trace_df = _load_chain_trace(to_chain, chains_cfg)

                    # I calculate the cost of the bridged route.
                    c_val = compute_C(
                        to_chain,
                        stablecoin,
                        bridge_key,
                        tx,
                        trace_df,
                        fees_cfg,
                        chains_cfg
                    )

                    # I calculate the latency of the bridged route.
                    l_val = compute_L(
                        to_chain,
                        bridge_key,
                        trace_df,
                        fees_cfg,
                        chains_cfg
                    )

                    # I calculate the bridged route's failure probability.
                    f_val = compute_F(
                        to_chain,
                        bridge_key,
                        trace_df,
                        chains_cfg
                    )

                    # I create a unique ID for this bridged route.
                    route_id = (
                        f"bridged_{from_chain}_{to_chain}_"
                        f"{stablecoin}_{bridge_id}"
                    )

                    # I create and store the bridged Route object.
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

    # I return every direct and bridged route that I discovered.
    return routes


# ---------------------------------------------------------------------------
# OPTIMIZE AND SELECT THE BEST ROUTE
# ---------------------------------------------------------------------------

def optimise_route(
    routes: list[Route],
    tx: TransactionRequest,
    weights: tuple[float, float, float],
    thresholds: dict[str, Any],
    flags: dict[str, Any],
) -> RouteOptResult:
    """
    I select the best route by comparing cost, latency, and failure risk.

    Objective:
        minimize:
            w1 * (C / c_max)
            + w2 * (L / t_max)
            + w3 * F

    Constraints:
        C <= c_max
        L <= t_max
        F <= 0.50

    A smaller objective score represents a better route
    according to the selected weights.
    """

    # I check whether route enumeration found any routes.
    if not routes:

        # I return a result explaining that no routes were discovered.
        return RouteOptResult(
            best_route=None,
            all_routes=[],
            rejection_reasons={},
            objective_scores={},
            exception_msg="No viable routes discovered for corridor",
        )

    # I normalize the three weights.
    # This makes their combined contribution comparable.
    w1, w2, w3 = normalize_weights(*weights)

    # I create a dictionary for route rejection reasons.
    rejection_reasons: dict[str, list[str]] = {}

    # I create a dictionary for objective scores.
    objective_scores: dict[str, float] = {}

    # I create a list to store routes that satisfy all constraints.
    feasible_routes: list[Route] = []

    # I read the maximum acceptable cost.
    # max() prevents division by zero or a very small denominator.
    c_max = max(tx.c_max, 0.01)

    # I read the maximum acceptable latency.
    # I also prevent division by zero here.
    t_max = max(tx.t_max, 0.01)

    # I calculate the objective score for every candidate route.
    for route in routes:

        # I calculate the weighted combination of:
        # normalized cost, normalized latency, and failure probability.
        score = (
            (w1 * (route.C / c_max))
            + (w2 * (route.L / t_max))
            + (w3 * route.F)
        )

        # I store the score rounded to five decimal places.
        objective_scores[route.route_id] = round(score, 5)

        # I create an empty list for this route's rejection messages.
        reasons: list[str] = []

        # I reject the route if its cost exceeds the transaction limit.
        if route.C > tx.c_max:

            reasons.append(
                f"Cost ${route.C:.2f} exceeds c_max ${tx.c_max:.2f}"
            )

        # I reject the route if its latency exceeds the time limit.
        if route.L > tx.t_max:

            reasons.append(
                f"Latency {route.L:.1f}s exceeds t_max {tx.t_max:.1f}s"
            )

        # I reject the route if its failure probability exceeds 50%.
        if route.F > 0.50:

            reasons.append(
                f"Failure probability {route.F:.3f} exceeds tolerance 0.50"
            )

        # I check whether any constraint was violated.
        if reasons:

            # I store all rejection reasons under this route's ID.
            rejection_reasons[route.route_id] = reasons

        else:

            # I consider this route feasible because it passed all checks.
            feasible_routes.append(route)

    # I check whether at least one feasible route exists.
    if feasible_routes:

        # I select the feasible route with the smallest objective score.
        best = min(
            feasible_routes,
            key=lambda r: objective_scores[r.route_id]
        )

        # I return the selected route and the evaluation results.
        return RouteOptResult(
            best_route=best,
            all_routes=routes,
            rejection_reasons=rejection_reasons,
            objective_scores=objective_scores,
            exception_msg=None,
        )

    # -------------------------------------------------------------------
    # FALLBACK POLICY
    # -------------------------------------------------------------------

    # I check whether fallback routing is disabled.
    # The default is False, meaning fallback is enabled.
    disable_fallback = bool(flags.get("disable_fallback", False))

    # I use a fallback when every route violates at least one constraint
    # and the configuration allows fallback.
    if not disable_fallback:

        # I select the route with the lowest objective score,
        # even though it did not satisfy all constraints.
        fallback = min(
            routes,
            key=lambda r: objective_scores[r.route_id]
        )

        # I return this route and clearly label it as a fallback.
        return RouteOptResult(
            best_route=fallback,
            all_routes=routes,
            rejection_reasons=rejection_reasons,
            objective_scores=objective_scores,
            exception_msg="No feasible route; using fallback",
        )

    # I reach this point when:
    # 1. No route satisfies all constraints.
    # 2. Fallback routing is disabled.

    # I return no selected route and explain why.
    return RouteOptResult(
        best_route=None,
        all_routes=routes,
        rejection_reasons=rejection_reasons,
        objective_scores=objective_scores,
        exception_msg="No feasible route and fallback disabled",
    )

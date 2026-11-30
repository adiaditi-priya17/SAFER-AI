"""
Real-time on-chain trace data collection script (Production API interface).

========================================================================================
IMPORTANT NOTICE: REAL DATA COLLECTION VS. SYNTHETIC TRACES
========================================================================================
This script provides the integration scaffolding to collect real, live execution traces
from public blockchain networks and cross-chain bridge indexers.

Collecting live network traces requires:
  1. Valid API keys or dedicated RPC nodes configured in your local `.env` file.
  2. Paid or rate-limited access to third-party providers (Etherscan, Arbiscan, Helius, TronGrid).
  3. Network connectivity to public web3 infrastructure.

DEFAULT BEHAVIOR:
  Because the SAFER-AI prototype is designed to run self-contained without requiring
  mainnet funds or external API keys, this script checks environment variables.
  If API keys are missing or if `FORCE_SYNTHETIC=true` is set, NO external HTTP calls
  are made, and the script guides you to use `scripts/generate_traces.py` instead.
========================================================================================
"""

from __future__ import annotations

import os
from pathlib import Path
import sys

# Optional python-dotenv support
try:
    from dotenv import load_dotenv

    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.is_file():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()
except ImportError:
    pass

from safer_ai.utils import ROOT_DIR, load_config


CHAIN_API_REGISTRY = {
    "ethereum_l1": {
        "provider": "Etherscan / Alchemy RPC",
        "env_var": "ETHERSCAN_API_KEY",
        "endpoint": "https://api.etherscan.io/api?module=gastracker&action=gasoracle",
        "doc": "Queries Ethereum EIP-1559 base fee, priority fee, and recent block times.",
    },
    "solana": {
        "provider": "Solana JSON-RPC / Helius",
        "env_var": "SOLANA_RPC_URL",
        "endpoint": "https://mainnet.helius-rpc.com/?api-key=<KEY>",
        "doc": "Queries getRecentPrioritizationFees and getRecentPerformanceSamples.",
    },
    "tron": {
        "provider": "TronGrid REST API",
        "env_var": "TRONGRID_API_KEY",
        "endpoint": "https://api.trongrid.io/v1/contracts/TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t/transactions",
        "doc": "Queries live USDT (TRC-20) transfers, bandwidth, and energy fees.",
    },
    "arbitrum": {
        "provider": "Arbiscan / Arbitrum One RPC",
        "env_var": "ARBISCAN_API_KEY",
        "endpoint": "https://api.arbiscan.io/api?module=proxy&action=eth_gasPrice",
        "doc": "Queries Arbitrum L2 execution gas fee and L1 calldata posting cost.",
    },
    "optimism": {
        "provider": "Optimism Etherscan / OP Mainnet RPC",
        "env_var": "OPTIMISM_ETHERSCAN_API_KEY",
        "endpoint": "https://api-optimistic.etherscan.io/api?module=proxy&action=eth_gasPrice",
        "doc": "Queries OP Stack rollup sequencing latency and L1 data availability overhead.",
    },
}

BRIDGE_API_REGISTRY = {
    "wormhole": {
        "provider": "Wormhole Scan API",
        "env_var": "WORMHOLE_API_KEY",
        "endpoint": "https://api.wormholescan.io/api/v1/operations",
        "doc": "Queries cross-chain VAA verification latency and guardian consensus status.",
    },
    "arbitrum_bridge": {
        "provider": "Arbitrum Bridge SDK / Nitro Rollup",
        "env_var": "ARBISCAN_API_KEY",
        "endpoint": "https://bridge.arbitrum.io/api",
        "doc": "Queries deposit finality and 7-day challenge period withdrawal queues.",
    },
}


def print_env_instructions() -> None:
    """
    Print actionable setup guide for .env keys.
    """
    print("\n" + "=" * 75)
    print("📋 SETUP INSTRUCTIONS FOR REAL ON-CHAIN DATA COLLECTION")
    print("=" * 75)
    print("To collect live execution telemetry, create a `.env` file in the project root:")
    print(f"Path: {ROOT_DIR / '.env'}\n")
    print("Add your provider API keys:")
    print("  # Core Blockchains")
    print("  ETHERSCAN_API_KEY=your_etherscan_api_key_here")
    print("  SOLANA_RPC_URL=https://mainnet.helius-rpc.com/?api-key=your_helius_key")
    print("  TRONGRID_API_KEY=your_trongrid_api_key_here")
    print("  ARBISCAN_API_KEY=your_arbiscan_api_key_here")
    print("  OPTIMISM_ETHERSCAN_API_KEY=your_optimism_api_key_here")
    print("  # Cross-chain bridges")
    print("  WORMHOLE_API_KEY=optional_wormhole_key")
    print("  # Set to false to allow live mainnet collection")
    print("  FORCE_SYNTHETIC=false")
    print("=" * 75 + "\n")


def main() -> None:
    print("🔍 SAFER-AI On-Chain Trace Collector Initialization...")

    force_synthetic = os.getenv("FORCE_SYNTHETIC", "true").strip().lower() in ("true", "1", "yes")

    print("\nScanning configured networks from config/chains.yaml:")
    chains_cfg = load_config("config/chains.yaml")
    chains = chains_cfg.get("chains", {})

    missing_keys = []
    available_keys = []

    for chain_id, c_data in chains.items():
        reg = CHAIN_API_REGISTRY.get(chain_id, {})
        env_var = reg.get("env_var", "")
        has_key = bool(os.getenv(env_var))

        status_icon = "🟢" if has_key else "⚪"
        print(f"\n  {status_icon} Chain: {c_data.get('display_name', chain_id)} ({chain_id})")
        print(f"     Provider: {reg.get('provider', 'Custom RPC')}")
        print(f"     API Variable: {env_var} -> {'[CONFIGURED]' if has_key else '[NOT SET]'}")
        print(f"     Target Endpoint: {reg.get('endpoint', 'N/A')}")
        print(f"     Details: {reg.get('doc', '')}")

        if has_key:
            available_keys.append(chain_id)
        else:
            missing_keys.append(chain_id)

    print("\nScanning configured cross-chain bridges:")
    for bridge_id, reg in BRIDGE_API_REGISTRY.items():
        env_var = reg.get("env_var", "")
        has_key = bool(os.getenv(env_var))
        status_icon = "🟢" if has_key else "⚪"
        print(f"  {status_icon} Bridge: {bridge_id} | Provider: {reg.get('provider')} | Endpoint: {reg.get('endpoint')}")

    if force_synthetic:
        print("\n⚠️  [SAFE MODE ACTIVE] FORCE_SYNTHETIC is set to 'true'.")
        print("   External network calls are DISABLED to ensure reproducible offline simulation.")
        print("   Using synthetic empirical traces generated from config/chains.yaml.")
        print("   Run `python scripts/generate_traces.py` to regenerate synthetic traces at any time.")
        print_env_instructions()
        return

    if missing_keys:
        print(f"\n⚠️  Missing API keys for: {', '.join(missing_keys)}")
        print("   Cannot initiate live collection without valid credentials.")
        print_env_instructions()
        return

    print("\n🚀 All required API keys detected. Live network query is ready to run.")


if __name__ == "__main__":
    main()

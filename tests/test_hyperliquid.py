"""Test Hyperliquid SDK connection"""

import os
from dotenv import load_dotenv
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants

load_dotenv()


def test_hyperliquid_info():
    """Test Hyperliquid Info API (no auth required)"""
    print("Testing Hyperliquid Info API...")

    # Initialize Info API (public)
    testnet = os.getenv("HYPERLIQUID_TESTNET", "true").lower() == "true"
    base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL
    print(f"  Using {'TESTNET' if testnet else 'MAINNET'}: {base_url}")

    info = Info(base_url=base_url, skip_ws=True)

    try:
        # Test: Get all mids (current prices)
        mids = info.all_mids()
        print(f"✓ Successfully fetched {len(mids)} market prices")
        print(f"  Example prices: {list(mids.items())[:3]}")

        # Test: Get BTC metadata
        meta = info.meta()
        btc_meta = next((m for m in meta["universe"] if m["name"] == "BTC"), None)
        if btc_meta:
            print(f"✓ BTC metadata: {btc_meta}")

        # Test: Get funding rate (last 24 hours)
        import time
        end_time = int(time.time() * 1000)
        start_time = end_time - (24 * 60 * 60 * 1000)  # 24 hours ago
        funding = info.funding_history("BTC", startTime=start_time, endTime=end_time)
        if funding:
            print(f"✓ BTC funding history: {len(funding)} entries in last 24h")
            if len(funding) > 0:
                print(f"  Latest funding rate: {funding[-1]}")

        return True
    except Exception as e:
        print(f"✗ Failed to connect to Hyperliquid Info API: {e}")
        return False


def test_hyperliquid_exchange():
    """Test Hyperliquid Exchange API (requires auth)"""
    print("\nTesting Hyperliquid Exchange API...")

    api_key = os.getenv("HYPERLIQUID_API_KEY")
    secret = os.getenv("HYPERLIQUID_SECRET")

    if not api_key or not secret:
        print("⚠ Skipping Exchange API test: API credentials not configured")
        print("  Please set HYPERLIQUID_API_KEY and HYPERLIQUID_SECRET in .env")
        return False

    testnet = os.getenv("HYPERLIQUID_TESTNET", "true").lower() == "true"
    base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

    try:
        # Initialize Exchange API
        exchange = Exchange(
            wallet_address=api_key,
            base_url=base_url,
            vault_address=None
        )

        # Test: Get user state (positions and balances)
        user_state = exchange.info.user_state(api_key)
        print(f"✓ Successfully authenticated")
        print(f"  Account value: ${user_state.get('marginSummary', {}).get('accountValue', 'N/A')}")
        print(f"  Positions: {len(user_state.get('assetPositions', []))}")

        return True
    except Exception as e:
        print(f"✗ Failed to connect to Hyperliquid Exchange API: {e}")
        print(f"  Error type: {type(e).__name__}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Hyperliquid SDK Connection Tests")
    print("=" * 60)

    # Test Info API (public)
    info_success = test_hyperliquid_info()

    # Test Exchange API (private)
    exchange_success = test_hyperliquid_exchange()

    print("\n" + "=" * 60)
    print("Test Summary:")
    print(f"  Info API: {'✓ PASS' if info_success else '✗ FAIL'}")
    print(f"  Exchange API: {'✓ PASS' if exchange_success else '⚠ SKIP/FAIL'}")
    print("=" * 60)

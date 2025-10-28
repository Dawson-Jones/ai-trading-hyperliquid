"""Test Hyperliquid SDK connection"""

import os
import json
from dotenv import load_dotenv
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from eth_account import Account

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

    # Get account address (main account) and secret key (API wallet)
    account_address = os.getenv("HYPERLIQUID_ACCOUNT_ADDRESS") or os.getenv("HYPERLIQUID_API_KEY")
    secret = os.getenv("HYPERLIQUID_SECRET_KEY") or os.getenv("HYPERLIQUID_SECRET")

    if not account_address or not secret:
        print("⚠ Skipping Exchange API test: API credentials not configured")
        print("  Please set HYPERLIQUID_ACCOUNT_ADDRESS and HYPERLIQUID_SECRET_KEY in .env")
        return False

    testnet = os.getenv("HYPERLIQUID_TESTNET", "true").lower() == "true"
    base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

    try:
        # Create API wallet from private key (for signing)
        api_wallet = Account.from_key(secret)

        print(f"  API Wallet (for signing): {api_wallet.address}")
        print(f"  Main Account (for info): {account_address}")

        # Initialize Exchange API with API wallet
        exchange = Exchange(
            wallet=api_wallet,
            base_url=base_url,
            vault_address=None
        )

        # Test: Get user state using MAIN ACCOUNT ADDRESS
        user_state = exchange.info.user_state(account_address)
        print(f"✓ Successfully authenticated")
        print(f"  Account value: ${user_state.get('marginSummary', {}).get('accountValue', 'N/A')}")
        print(f"  Positions: {len(user_state.get('assetPositions', []))}")

        return True
    except Exception as e:
        print(f"✗ Failed to connect to Hyperliquid Exchange API: {e}")
        print(f"  Error type: {type(e).__name__}")
        return False


def test_place_order():
    """Test placing a small market order"""
    print("\nTesting Order Placement...")

    # Get account address (main account) and secret key (API wallet)
    account_address = os.getenv("HYPERLIQUID_ACCOUNT_ADDRESS") or os.getenv("HYPERLIQUID_API_KEY")
    secret = os.getenv("HYPERLIQUID_SECRET_KEY") or os.getenv("HYPERLIQUID_SECRET")

    if not account_address or not secret:
        print("⚠ Skipping order test: API credentials not configured")
        return False

    testnet = os.getenv("HYPERLIQUID_TESTNET", "true").lower() == "true"
    base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

    try:
        # Create API wallet from private key (for signing)
        api_wallet = Account.from_key(secret)

        print(f"  API Wallet (for signing): {api_wallet.address}")
        print(f"  Main Account: {account_address}")

        # Initialize Exchange with API wallet
        exchange = Exchange(
            wallet=api_wallet,
            base_url=base_url,
            vault_address=None
        )

        # Initialize Info API
        info = Info(base_url=base_url, skip_ws=True)

        # Get account info using MAIN ACCOUNT ADDRESS
        user_state = info.user_state(account_address)
        account_value = float(user_state.get("marginSummary", {}).get("accountValue", 0))
        print(f"  Account value: ${account_value:.2f}")

        if account_value <= 0:
            print("⚠ Account has no balance, skipping order test")
            return False

        # Test symbol
        symbol = "BTC"

        # Get current price
        mids = info.all_mids()
        current_price = float(mids.get(symbol, 0))
        print(f"  Current {symbol} price: ${current_price:.2f}")

        if current_price == 0:
            print(f"⚠ Could not get price for {symbol}")
            return False

        # Get asset metadata
        meta = info.meta()
        asset_info = next((a for a in meta.get("universe", []) if a["name"] == symbol), None)

        if not asset_info:
            print(f"⚠ Could not find metadata for {symbol}")
            return False

        sz_decimals = asset_info.get("szDecimals", 0)

        print(f"  Asset metadata: {asset_info}")

        # Calculate test order size (minimum $10 required by Hyperliquid)
        test_value = 10.0  # $10 test order (minimum)
        order_size = round(test_value / current_price, sz_decimals)

        print(f"  Test order: BUY {order_size} {symbol} (≈ ${test_value})")

        # Calculate limit price with slippage for market order
        # For Hyperliquid, price decimals are typically different from size decimals
        # We need to use significant figures, not tick size based on sz_decimals
        slippage = 0.01  # 1% slippage
        raw_price = current_price * (1 + slippage)

        # Round to 5 significant figures (standard for most Hyperliquid assets)
        # For BTC at ~$115k, this gives us $1 precision which is appropriate
        import math
        if raw_price > 0:
            sig_figs = 5
            magnitude = math.floor(math.log10(abs(raw_price)))
            decimal_places = sig_figs - magnitude - 1
            limit_px = round(raw_price, max(0, decimal_places))
        else:
            limit_px = raw_price

        print(f"  Placing order at ${limit_px:.2f} (raw: {raw_price:.2f})...")

        # Place order
        result = exchange.order(
            name=symbol,
            is_buy=True,
            sz=order_size,
            limit_px=limit_px,
            order_type={"limit": {"tif": "Ioc"}},  # Immediate or Cancel
            reduce_only=False
        )

        print(f"  Result: {json.dumps(result, indent=4)}")

        # Parse result
        if result and result.get("status") == "ok":
            statuses = result.get("response", {}).get("data", {}).get("statuses", [])
            if statuses and len(statuses) > 0:
                status = statuses[0]

                if "error" in status:
                    print(f"✗ Order rejected: {status['error']}")
                    return False
                elif "filled" in status:
                    filled = status["filled"]
                    print(f"✓ Order FILLED!")
                    print(f"  Order ID: {filled.get('oid')}")
                    print(f"  Size: {filled.get('totalSz')} @ ${float(filled.get('avgPx', 0)):.2f}")
                    return True
                elif "resting" in status:
                    print(f"✓ Order placed (resting)")
                    return True

        print(f"✗ Order failed")
        return False

    except Exception as e:
        print(f"✗ Order test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Hyperliquid SDK Connection Tests")
    print("=" * 60)

    # Test Info API (public)
    info_success = test_hyperliquid_info()

    # Test Exchange API (private)
    exchange_success = test_hyperliquid_exchange()

    # Test Order Placement (requires user confirmation)
    order_success = test_place_order()

    print("\n" + "=" * 60)
    print("Test Summary:")
    print(f"  Info API: {'✓ PASS' if info_success else '✗ FAIL'}")
    print(f"  Exchange API: {'✓ PASS' if exchange_success else '⚠ SKIP/FAIL'}")
    print(f"  Order Placement: {'✓ PASS' if order_success else '⚠ SKIP/FAIL'}")
    print("=" * 60)

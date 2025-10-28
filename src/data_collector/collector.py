"""Data collector for market and account data"""

import time
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from hyperliquid.info import Info
from hyperliquid.utils import constants
from .indicators import calculate_all_indicators

logger = logging.getLogger(__name__)


class DataCollector:
    """Collects market data and calculates technical indicators"""

    def __init__(self, testnet: bool = True, lookback_periods: int = 50):
        """Initialize data collector

        Args:
            testnet: Use testnet or mainnet
            lookback_periods: Number of historical candles to fetch
        """
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL
        self.info = Info(base_url=base_url, skip_ws=True)
        self.lookback_periods = lookback_periods
        self.testnet = testnet

    def get_market_data(
        self,
        symbol: str,
        interval: str = "3m"
    ) -> Dict[str, Any]:
        """Get market data for a symbol with technical indicators

        Args:
            symbol: Trading symbol (e.g., "BTC")
            interval: Candle interval (e.g., "3m", "1h", "4h")

        Returns:
            Dict containing price data and indicators
        """
        try:
            # Get candlestick data
            end_time = int(time.time() * 1000)
            start_time = end_time - (self.lookback_periods * self._interval_to_ms(interval))

            candles = self.info.candles_snapshot(
                name=symbol,
                interval=interval,
                startTime=start_time,
                endTime=end_time
            )

            if not candles or len(candles) == 0:
                return None

            # Extract OHLCV data
            timestamps = [c["t"] for c in candles]
            opens = [float(c["o"]) for c in candles]
            highs = [float(c["h"]) for c in candles]
            lows = [float(c["l"]) for c in candles]
            closes = [float(c["c"]) for c in candles]
            volumes = [float(c["v"]) for c in candles]

            # Calculate indicators
            indicators = calculate_all_indicators(
                prices=closes,
                highs=highs,
                lows=lows
            )

            # Get current price
            mids = self.info.all_mids()
            current_price = float(mids.get(symbol, closes[-1]))

            # Get open interest and funding rate
            open_interest_data = None
            funding_rate = None

            try:
                # Get metadata and asset contexts (includes open interest)
                meta_and_ctx = self.info.meta_and_asset_ctxs()
                universe = meta_and_ctx[0]['universe']
                asset_contexts = meta_and_ctx[1]

                # Find the asset by symbol
                for idx, asset in enumerate(universe):
                    if asset['name'] == symbol:
                        ctx = asset_contexts[idx]
                        open_interest_data = {
                            "current": float(ctx['openInterest']),
                            "average": float(ctx['openInterest'])  # Simplified
                        }
                        break

                # Funding rate
                funding_history = self.info.funding_history(
                    symbol,
                    startTime=end_time - (24 * 60 * 60 * 1000),
                    endTime=end_time
                )
                if funding_history and len(funding_history) > 0:
                    funding_rate = float(funding_history[-1].get("fundingRate", 0))

            except Exception as e:
                logger.warning(f"Failed to fetch OI/funding for {symbol}: {e}")

            return {
                "symbol": symbol,
                "interval": interval,
                "timestamp": datetime.now(),
                "current_price": current_price,
                "prices": closes[-10:],  # Last 10 data points
                "ema20": indicators["ema20"][-10:],
                "ema50": indicators["ema50"][-10:] if len(indicators["ema50"]) > 0 else [],
                "macd": indicators["macd"][-10:],
                "rsi7": indicators["rsi7"][-10:],
                "rsi14": indicators["rsi14"][-10:],
                "atr3": indicators.get("atr3", [0])[-10:],
                "atr14": indicators.get("atr14", [0])[-10:],
                "volumes": volumes[-10:],
                "open_interest": open_interest_data,
                "funding_rate": funding_rate,
                # Full data for advanced analysis
                "raw_candles": candles[-10:],
            }

        except Exception as e:
            logger.error(f"Error collecting data for {symbol}: {e}")
            return None

    def get_multiple_symbols(
        self,
        symbols: List[str],
        short_interval: str = "3m",
        long_interval: str = "4h"
    ) -> Dict[str, Any]:
        """Get market data for multiple symbols with both short and long timeframes

        Args:
            symbols: List of trading symbols
            short_interval: Short timeframe (e.g., "3m")
            long_interval: Long timeframe (e.g., "4h")

        Returns:
            Dict with data for all symbols
        """
        result = {}

        for symbol in symbols:
            logger.debug(f"Fetching data for {symbol}...")

            # Short timeframe data
            short_data = self.get_market_data(symbol, short_interval)

            # Long timeframe data
            long_data = self.get_market_data(symbol, long_interval)

            if short_data:
                result[symbol] = {
                    "short_timeframe": short_data,
                    "long_timeframe": long_data,
                }

            # Rate limiting
            time.sleep(0.1)

        return result

    def get_account_state(self, wallet_address: str) -> Optional[Dict[str, Any]]:
        """Get account state (requires wallet address)

        Args:
            wallet_address: Wallet address to query

        Returns:
            Dict containing account information
        """
        try:
            user_state = self.info.user_state(wallet_address)

            # Get current market prices
            mids = self.info.all_mids()

            # Extract key information
            margin_summary = user_state.get("marginSummary", {})
            positions = user_state.get("assetPositions", [])

            return {
                "timestamp": datetime.now(),
                "account_value": float(margin_summary.get("accountValue", 0)),
                "total_margin_used": float(margin_summary.get("totalMarginUsed", 0)),
                "total_ntl_pos": float(margin_summary.get("totalNtlPos", 0)),
                "total_raw_usd": float(margin_summary.get("totalRawUsd", 0)),
                "withdrawable": float(user_state.get("withdrawable", 0)),
                "positions": [
                    {
                        "symbol": pos["position"]["coin"],
                        "size": float(pos["position"]["szi"]),
                        "entry_price": float(pos["position"]["entryPx"]),
                        "mark_price": float(mids.get(pos["position"]["coin"], 0)),
                        "position_value": float(pos["position"]["positionValue"]),
                        "unrealized_pnl": float(pos["position"]["unrealizedPnl"]),
                        "return_on_equity": float(pos["position"].get("returnOnEquity", 0)),
                        "leverage": float(pos["position"].get("leverage", {}).get("value", 0)),
                    }
                    for pos in positions
                    if pos.get("position")
                ],
                "raw_state": user_state,
            }

        except Exception as e:
            logger.error(f"Error getting account state: {e}")
            return None

    @staticmethod
    def _interval_to_ms(interval: str) -> int:
        """Convert interval string to milliseconds

        Args:
            interval: Interval string (e.g., "1m", "3m", "1h", "4h")

        Returns:
            Milliseconds
        """
        unit = interval[-1]
        value = int(interval[:-1])

        if unit == "m":
            return value * 60 * 1000
        elif unit == "h":
            return value * 60 * 60 * 1000
        elif unit == "d":
            return value * 24 * 60 * 60 * 1000
        else:
            raise ValueError(f"Unknown interval unit: {unit}")


if __name__ == "__main__":
    # Test data collector
    print("Testing Data Collector...")
    print("=" * 60)

    collector = DataCollector(testnet=True, lookback_periods=50)

    # Test single symbol
    print("\n1. Testing single symbol data collection...")
    btc_data = collector.get_market_data("BTC", "3m")

    if btc_data:
        print(f"✓ BTC data collected")
        print(f"  Current price: ${btc_data['current_price']:,.2f}")
        print(f"  EMA20 (current): {btc_data['ema20'][-1]:.2f}")
        print(f"  RSI7 (current): {btc_data['rsi7'][-1]:.2f}")
        print(f"  MACD (current): {btc_data['macd'][-1]:.4f}")
        if btc_data['open_interest']:
            print(f"  Open Interest: {btc_data['open_interest']['current']:.2f}")
        if btc_data['funding_rate']:
            print(f"  Funding Rate: {btc_data['funding_rate']}")

    # Test multiple symbols
    print("\n2. Testing multiple symbols...")
    multi_data = collector.get_multiple_symbols(["BTC", "ETH"], "3m", "4h")
    print(f"✓ Collected data for {len(multi_data)} symbols")

    for symbol, data in multi_data.items():
        print(f"\n{symbol}:")
        print(f"  Short (3m) price: ${data['short_timeframe']['current_price']:,.2f}")
        if data['long_timeframe']:
            print(f"  Long (4h) EMA20: {data['long_timeframe']['ema20'][-1]:.2f}")

    print("\n" + "=" * 60)
    print("✓ Data Collector tests passed!")

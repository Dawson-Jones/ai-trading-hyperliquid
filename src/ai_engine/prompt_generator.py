"""Prompt generator for AI trading decisions"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta


class PromptGenerator:
    """Generates prompts for AI trading decisions"""

    def __init__(self, start_time: datetime = None):
        """Initialize prompt generator

        Args:
            start_time: Trading start time (for calculating elapsed minutes)
        """
        self.start_time = start_time or datetime.now()
        self.invocation_count = 0

    def generate_trading_prompt(
        self,
        market_data: Dict[str, Any],
        account_state: Optional[Dict[str, Any]] = None,
        initial_account_value: Optional[float] = None,
    ) -> str:
        """Generate full trading prompt from market and account data

        Args:
            market_data: Dict containing market data for all symbols
            account_state: Optional account state data
            initial_account_value: Initial account value for calculating returns

        Returns:
            Formatted prompt string
        """
        self.invocation_count += 1

        # Calculate elapsed time
        elapsed = datetime.now() - self.start_time
        elapsed_minutes = int(elapsed.total_seconds() / 60)

        # Build prompt
        prompt_parts = []

        # Header
        prompt_parts.append(self._generate_header(elapsed_minutes))

        # Market data for each coin
        prompt_parts.append("\n## CURRENT MARKET STATE FOR ALL COINS")

        for symbol, data in market_data.items():
            prompt_parts.append(self._generate_coin_section(symbol, data))

        # Account information
        if account_state:
            prompt_parts.append(self._generate_account_section(account_state, initial_account_value))

        return "\n".join(prompt_parts)

    def _generate_header(self, elapsed_minutes: int) -> str:
        """Generate prompt header"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")

        return f"""It has been {elapsed_minutes} minutes since you started trading. The current time is {current_time} and you've been invoked {self.invocation_count} times. Below, we are providing you with a variety of state data, price data, and predictive signals so you can discover alpha. Below that is your current account information, value, performance, positions, etc.
***ALL OF THE PRICE OR SIGNAL DATA BELOW IS ORDERED: OLDEST → NEWEST***

**Timeframes note:** Unless stated otherwise in a section title, intraday series are provided at **3‑minute intervals**. If a coin uses a different interval, it is explicitly stated in that coin's section.

---"""

    def _generate_coin_section(self, symbol: str, data: Dict[str, Any]) -> str:
        """Generate market data section for a single coin"""
        short_tf = data.get("short_timeframe", {})
        long_tf = data.get("long_timeframe", {})

        if not short_tf:
            return f"\n### {symbol} DATA\n(No data available)\n"

        # Current values
        current_price = short_tf.get("current_price", 0)
        current_ema20 = short_tf.get("ema20", [0])[-1]
        current_macd = short_tf.get("macd", [0])[-1]
        current_rsi7 = short_tf.get("rsi7", [50])[-1]

        # Format lists
        prices = self._format_list(short_tf.get("prices", []))
        ema20_list = self._format_list(short_tf.get("ema20", []))
        macd_list = self._format_list(short_tf.get("macd", []))
        rsi7_list = self._format_list(short_tf.get("rsi7", []))
        rsi14_list = self._format_list(short_tf.get("rsi14", []))

        section = f"""
### ALL {symbol} DATA
current_price = {current_price:.2f}, current_ema20 = {current_ema20:.3f}, current_macd = {current_macd:.3f}, current_rsi (7 period) = {current_rsi7:.2f}
"""

        # Open interest and funding rate
        oi = short_tf.get("open_interest")
        funding = short_tf.get("funding_rate")

        if oi or funding:
            section += f"In addition, here is the latest {symbol} open interest and funding rate for perps (the instrument you are trading): \n"
            if oi:
                section += f"Open Interest: Latest: {oi['current']:.2f}  Average: {oi['average']:.2f}\n"
            if funding:
                section += f"Funding Rate: {funding}\n"

        # Intraday series
        section += f"""**Intraday series (by minute, oldest → latest):**
Mid prices: {prices}
EMA indicators (20‑period): {ema20_list}
MACD indicators: {macd_list}
RSI indicators (7‑Period): {rsi7_list}
RSI indicators (14‑Period): {rsi14_list}
"""

        # Longer-term context
        if long_tf:
            ema20_4h = long_tf.get("ema20", [0])[-1]
            ema50_4h = long_tf.get("ema50", [0])[-1] if long_tf.get("ema50") else 0
            atr3 = long_tf.get("atr3", [0])[-1]
            atr14 = long_tf.get("atr14", [0])[-1]
            volume = long_tf.get("volumes", [0])[-1]
            avg_volume = sum(long_tf.get("volumes", [1])) / max(len(long_tf.get("volumes", [1])), 1)
            macd_4h = self._format_list(long_tf.get("macd", [])[-10:])
            rsi14_4h = self._format_list(long_tf.get("rsi14", [])[-10:])

            section += f"""**Longer‑term context (4‑hour timeframe):**
20‑Period EMA: {ema20_4h:.2f} vs. 50‑Period EMA: {ema50_4h:.3f}
3‑Period ATR: {atr3:.3f} vs. 14‑Period ATR: {atr14:.3f}
Current Volume: {volume:.3f} vs. Average Volume: {avg_volume:.3f}
MACD indicators: {macd_4h}
RSI indicators (14‑Period): {rsi14_4h}
"""

        return section

    def _generate_account_section(self, account_state: Dict[str, Any], initial_account_value: Optional[float] = None) -> str:
        """Generate account information section"""
        account_value = account_state.get("account_value", 0)
        withdrawable = account_state.get("withdrawable", 0)
        positions = account_state.get("positions", [])

        # Calculate total return: (current - initial) / initial * 100
        if not initial_account_value or initial_account_value <= 0:
            raise ValueError("initial_account_value is required and must be positive")

        total_return_pct = ((account_value - initial_account_value) / initial_account_value) * 100

        section = f"""

## HERE IS YOUR ACCOUNT INFORMATION & PERFORMANCE
Current Total Return (percent): {total_return_pct:.2f}%
Available Cash: {withdrawable:.2f}
**Current Account Value:** {account_value:.2f}
"""

        if positions:
            section += "Current live positions & performance:\n"
            for pos in positions:
                # Get current price from market data if available
                symbol = pos.get("symbol", "")
                current_price = pos.get("mark_price", pos.get("entry_price", 0))

                # Calculate liquidation price (simplified estimate)
                entry_price = pos.get("entry_price", 0)
                leverage = pos.get("leverage", 1)
                size = pos.get("size", 0)
                is_long = size > 0

                # Liquidation price estimate: entry_price * (1 - 1/leverage) for long
                # or entry_price * (1 + 1/leverage) for short
                if is_long:
                    liquidation_price = entry_price * (1 - 0.96 / leverage)  # 96% to account for fees
                else:
                    liquidation_price = entry_price * (1 + 0.96 / leverage)

                # Calculate notional value
                notional_usd = abs(size) * current_price

                # Exit plan (simplified - can be enhanced)
                if is_long:
                    stop_loss = entry_price * 0.98  # 2% below entry
                    profit_target = entry_price * 1.04  # 4% above entry
                    invalidation = entry_price * 0.95
                else:
                    stop_loss = entry_price * 1.02
                    profit_target = entry_price * 0.96
                    invalidation = entry_price * 1.05

                risk_usd = abs(size) * abs(entry_price - stop_loss)

                pos_dict = {
                    "symbol": symbol,
                    "quantity": size,
                    "entry_price": entry_price,
                    "current_price": current_price,
                    "liquidation_price": round(liquidation_price, 2),
                    "unrealized_pnl": pos.get("unrealized_pnl", 0),
                    "leverage": leverage,
                    "exit_plan": {
                        "invalidation_condition": f"4-hour close {'below' if is_long else 'above'} {invalidation:.0f}",
                        "profit_target": round(profit_target, 2),
                        "stop_loss": round(stop_loss, 2),
                    },
                    "confidence": 0.75,  # Default confidence, can be calculated based on indicators
                    "risk_usd": round(risk_usd, 2),
                    "sl_oid": pos.get("sl_oid", None),
                    "tp_oid": pos.get("tp_oid", None),
                    "wait_for_fill": False,
                    "entry_oid": pos.get("entry_oid", None),
                    "notional_usd": round(notional_usd, 2),
                }
                section += f"{pos_dict}\n"
        else:
            section += "Current live positions: None\n"

        # Sharpe ratio (simplified - requires historical returns)
        # For now, use a placeholder calculation
        sharpe_ratio = total_return_pct / 100 if total_return_pct > 0 else 0.0
        section += f"Sharpe Ratio: {sharpe_ratio:.3f}\n"

        return section

    @staticmethod
    def _format_list(values: List[float], decimals: int = 3) -> str:
        """Format a list of values for display

        Args:
            values: List of numbers
            decimals: Number of decimal places

        Returns:
            Formatted string like [1.234, 5.678, ...]
        """
        if not values:
            return "[]"

        formatted = [f"{v:.{decimals}f}" for v in values]
        return "[" + ", ".join(formatted) + "]"


if __name__ == "__main__":
    # Test prompt generator
    print("Testing Prompt Generator...")
    print("=" * 80)

    # Mock data
    mock_market_data = {
        "BTC": {
            "short_timeframe": {
                "current_price": 111749.5,
                "prices": [111450.5, 111432.0, 111474.0, 111541.0, 111635.0,
                          111651.5, 111653.0, 111717.0, 111741.5, 111749.5],
                "ema20": [111383.126, 111387.78, 111397.23, 111410.922, 111433.406,
                         111455.177, 111474.017, 111496.968, 111518.399, 111540.457],
                "macd": [12.096, 14.197, 20.069, 28.749, 43.677,
                        56.072, 64.426, 75.183, 83.313, 90.966],
                "rsi7": [77.076, 63.043, 73.656, 80.176, 87.348,
                        88.061, 84.719, 88.291, 88.64, 90.03],
                "rsi14": [67.131, 61.423, 67.131, 71.578, 77.899,
                         78.624, 76.993, 80.061, 80.379, 81.641],
                "open_interest": {"current": 28731.73, "average": 28588.94},
                "funding_rate": 0.0000125,
            },
            "long_timeframe": {
                "ema20": [110388.95] * 10,
                "ema50": [110183.556] * 10,
                "atr3": [266.901] * 10,
                "atr14": [739.273] * 10,
                "volumes": [1.026, 2.1, 3.5, 4.2, 5.0, 4.8, 3.9, 4.5, 4.2, 4.0],
                "macd": [183.649, 296.291, 396.643, 385.949, 413.696,
                        463.826, 498.613, 557.919, 601.934, 615.04],
                "rsi14": [56.349, 59.06, 59.921, 53.307, 55.817,
                         57.812, 57.861, 60.232, 60.48, 59.008],
            }
        }
    }

    mock_account = {
        "account_value": 17703.79,
        "withdrawable": 97.8,
        "positions": [
            {
                "symbol": "BTC",
                "size": 1.96,
                "entry_price": 107993.0,
                "unrealized_pnl": 7362.74,
                "leverage": 20,
            }
        ]
    }

    # Generate prompt
    generator = PromptGenerator(start_time=datetime.now() - timedelta(minutes=4654))
    prompt = generator.generate_trading_prompt(mock_market_data, mock_account)

    print(prompt)
    print("\n" + "=" * 80)
    print("✓ Prompt generation successful!")
    print(f"Prompt length: {len(prompt)} characters")

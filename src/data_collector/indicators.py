"""Technical indicators calculation"""

import pandas as pd
import pandas_ta as ta
from typing import Dict, List, Any


def calculate_ema(prices: List[float], period: int = 20) -> List[float]:
    """Calculate Exponential Moving Average

    Args:
        prices: List of prices
        period: EMA period

    Returns:
        List of EMA values
    """
    if len(prices) < period:
        return [0.0] * len(prices)

    df = pd.DataFrame({"price": prices})
    ema = ta.ema(df["price"], length=period)

    if ema is None:
        return [0.0] * len(prices)

    return ema.fillna(0).tolist()


def calculate_macd(
    prices: List[float],
    fast: int = 12,
    slow: int = 26,
    signal: int = 9
) -> List[float]:
    """Calculate MACD (Moving Average Convergence Divergence)

    Args:
        prices: List of prices
        fast: Fast EMA period
        slow: Slow EMA period
        signal: Signal line period

    Returns:
        List of MACD values (histogram)
    """
    df = pd.DataFrame({"price": prices})
    macd = ta.macd(df["price"], fast=fast, slow=slow, signal=signal)
    if macd is not None:
        # Return MACD histogram (MACD - Signal)
        return macd[f"MACDh_{fast}_{slow}_{signal}"].fillna(0).tolist()
    return [0.0] * len(prices)


def calculate_rsi(prices: List[float], period: int = 14) -> List[float]:
    """Calculate Relative Strength Index

    Args:
        prices: List of prices
        period: RSI period

    Returns:
        List of RSI values (0-100)
    """
    if len(prices) < period + 1:
        return [50.0] * len(prices)

    df = pd.DataFrame({"price": prices})
    rsi = ta.rsi(df["price"], length=period)

    if rsi is None:
        return [50.0] * len(prices)

    return rsi.fillna(50).tolist()


def calculate_atr(
    highs: List[float],
    lows: List[float],
    closes: List[float],
    period: int = 14
) -> List[float]:
    """Calculate Average True Range

    Args:
        highs: List of high prices
        lows: List of low prices
        closes: List of close prices
        period: ATR period

    Returns:
        List of ATR values
    """
    df = pd.DataFrame({
        "high": highs,
        "low": lows,
        "close": closes
    })
    atr = ta.atr(df["high"], df["low"], df["close"], length=period)
    return atr.fillna(0).tolist()


def calculate_all_indicators(
    prices: List[float],
    highs: List[float] = None,
    lows: List[float] = None,
    config: Dict[str, int] = None
) -> Dict[str, Any]:
    """Calculate all technical indicators for a price series

    Args:
        prices: List of prices (closes)
        highs: Optional list of high prices (for ATR)
        lows: Optional list of low prices (for ATR)
        config: Optional config dict with periods

    Returns:
        Dict containing all indicator values
    """
    if config is None:
        config = {
            "ema_short": 20,
            "ema_long": 50,
            "rsi_short": 7,
            "rsi_long": 14,
            "macd_fast": 12,
            "macd_slow": 26,
            "macd_signal": 9,
            "atr_short": 3,
            "atr_long": 14,
        }

    indicators = {
        "ema20": calculate_ema(prices, config["ema_short"]),
        "ema50": calculate_ema(prices, config["ema_long"]),
        "macd": calculate_macd(
            prices,
            config["macd_fast"],
            config["macd_slow"],
            config["macd_signal"]
        ),
        "rsi7": calculate_rsi(prices, config["rsi_short"]),
        "rsi14": calculate_rsi(prices, config["rsi_long"]),
    }

    # Calculate ATR if OHLC data available
    if highs is not None and lows is not None:
        indicators["atr3"] = calculate_atr(highs, lows, prices, config["atr_short"])
        indicators["atr14"] = calculate_atr(highs, lows, prices, config["atr_long"])

    return indicators


if __name__ == "__main__":
    # Test indicators with sample data
    sample_prices = [
        111450.5, 111432.0, 111474.0, 111541.0, 111635.0,
        111651.5, 111653.0, 111717.0, 111741.5, 111749.5
    ] * 3  # Repeat to have more data points

    print("Testing indicator calculations...")
    indicators = calculate_all_indicators(sample_prices)

    print(f"EMA20 (last 5): {indicators['ema20'][-5:]}")
    print(f"MACD (last 5): {indicators['macd'][-5:]}")
    print(f"RSI7 (last 5): {indicators['rsi7'][-5:]}")
    print(f"RSI14 (last 5): {indicators['rsi14'][-5:]}")
    print("✓ Indicator calculations working!")

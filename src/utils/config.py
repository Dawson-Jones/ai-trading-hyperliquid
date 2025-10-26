"""Configuration management"""

import os
import yaml
from pathlib import Path
from typing import Any, Dict
from dotenv import load_dotenv


class Config:
    """Configuration manager for the trading system"""

    def __init__(self, config_path: str = "./config.yaml", env_path: str = ".env"):
        """Initialize configuration

        Args:
            config_path: Path to YAML config file
            env_path: Path to .env file
        """
        # Load environment variables
        load_dotenv(env_path)

        # Load YAML config
        with open(config_path, "r") as f:
            self._config = yaml.safe_load(f)

        # Environment variables (sensitive data)
        self.hyperliquid_api_key = os.getenv("HYPERLIQUID_API_KEY")
        self.hyperliquid_secret = os.getenv("HYPERLIQUID_SECRET")
        self.hyperliquid_testnet = os.getenv("HYPERLIQUID_TESTNET", "true").lower() == "true"

        self.qwen_api_key = os.getenv("QWEN_API_KEY")
        self.qwen_model = os.getenv("QWEN_MODEL", "qwen3-max")
        self.qwen_api_base = os.getenv("QWEN_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")

        # Override from env if present
        self.trading_interval_minutes = int(os.getenv("TRADING_INTERVAL_MINUTES",
                                                       self._config["trading"]["interval_minutes"]))
        self.database_path = os.getenv("DATABASE_PATH",
                                       self._config["database"]["path"])

    @property
    def symbols(self) -> list[str]:
        """Get trading symbols"""
        return self._config["trading"]["symbols"]

    @property
    def risk_management(self) -> Dict[str, Any]:
        """Get risk management settings"""
        return self._config["trading"]["risk_management"]

    @property
    def indicators(self) -> Dict[str, Any]:
        """Get technical indicator settings"""
        return self._config["trading"]["indicators"]

    @property
    def ai_config(self) -> Dict[str, Any]:
        """Get AI model configuration"""
        return self._config["ai"]

    @property
    def logging_config(self) -> Dict[str, Any]:
        """Get logging configuration"""
        return self._config["logging"]

    @property
    def alerts_config(self) -> Dict[str, Any]:
        """Get alerts configuration"""
        return self._config["alerts"]

    def get(self, key: str, default: Any = None) -> Any:
        """Get nested config value by dot notation

        Example: config.get("trading.symbols")
        """
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default
        return value

    def validate(self) -> bool:
        """Validate required configuration

        Returns:
            True if valid, raises ValueError otherwise
        """
        # Check required API keys
        if not self.qwen_api_key:
            raise ValueError("QWEN_API_KEY not set")

        # Hyperliquid keys are optional (for view-only mode)
        if not self.hyperliquid_api_key:
            print("⚠️  Warning: HYPERLIQUID_API_KEY not set (running in view-only mode)")
        if not self.hyperliquid_secret:
            print("⚠️  Warning: HYPERLIQUID_SECRET not set (cannot execute real trades)")

        # Check symbols
        if not self.symbols or len(self.symbols) == 0:
            raise ValueError("No trading symbols configured")

        # Check risk management
        risk = self.risk_management
        if risk["max_leverage"] < risk["min_leverage"]:
            raise ValueError("max_leverage must be >= min_leverage")

        print("✓ Configuration validated successfully")
        return True


if __name__ == "__main__":
    # Test configuration loading
    config = Config()
    print(f"Symbols: {config.symbols}")
    print(f"Risk management: {config.risk_management}")
    print(f"Indicators: {config.indicators}")
    print(f"Testnet mode: {config.hyperliquid_testnet}")

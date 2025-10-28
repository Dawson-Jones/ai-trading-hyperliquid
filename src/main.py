"""Main trading system - Integrates all modules"""

import time
import asyncio
from datetime import datetime
from typing import Dict, Any

from utils.config import Config
from utils.logger import setup_logger
from database.models import (
    init_database,
    get_db_connection,
    save_ai_decision,
    save_trade,
    save_market_snapshot,
    save_account_snapshot,
    get_system_state,
    set_system_state,
)
from data_collector.collector import DataCollector
from ai_engine.prompt_generator import PromptGenerator
from ai_engine.engine import AIEngine
from trade_executor import TradeExecutor


class TradingSystem:
    """Main trading system orchestrator"""

    def __init__(self, config_path: str = "./config.yaml", env_path: str = ".env"):
        """Initialize trading system

        Args:
            config_path: Path to config file
            env_path: Path to .env file
        """
        # Load configuration
        self.config = Config(config_path, env_path)
        self.config.validate()

        # Setup logger
        log_config = self.config.logging_config
        self.logger = setup_logger(
            level=log_config["level"],
            log_path=log_config["path"],
            max_file_size_mb=log_config["max_file_size_mb"],
            backup_count=log_config["backup_count"],
        )

        self.logger.info("=" * 80)
        self.logger.info("AI Crypto Trading System Starting...")
        self.logger.info("=" * 80)

        # Initialize database
        init_database(self.config.database_path)
        self.db_conn = get_db_connection(self.config.database_path)

        # Initialize components
        self.data_collector = DataCollector(
            testnet=self.config.hyperliquid_testnet,
            lookback_periods=50,
        )

        self.prompt_generator = PromptGenerator(start_time=datetime.now())

        # Filter ai_config to only include parameters accepted by AIEngine
        ai_config = self.config.ai_config.copy()
        allowed_params = ['temperature', 'max_tokens', 'retry_attempts']
        filtered_ai_config = {k: v for k, v in ai_config.items() if k in allowed_params}

        self.ai_engine = AIEngine(
            api_key=self.config.qwen_api_key,
            model=self.config.qwen_model,
            api_base=self.config.qwen_api_base,
            **filtered_ai_config,
        )

        # Trade Executor
        self.executor = TradeExecutor(
            account_address=self.config.hyperliquid_account_address,
            secret_key=self.config.hyperliquid_secret_key,
            testnet=self.config.hyperliquid_testnet,
        )

        # State
        self.running = False
        self.iteration = 0

        # Initialize initial account value if not set
        initial_value = get_system_state(self.db_conn, "initial_account_value")
        if not initial_value:
            # Get current account value
            account_state = self.data_collector.get_account_state(self.config.hyperliquid_account_address)
            if account_state:
                initial_val = account_state["account_value"]
                set_system_state(self.db_conn, "initial_account_value", str(initial_val))
                self.logger.info(f"✓ Initial account value recorded: ${initial_val:.2f}")
        else:
            self.logger.info(f"✓ Using existing initial account value: ${float(initial_value):.2f}")

        self.logger.info("✓ All components initialized")

    async def run_single_iteration(self) -> None:
        """Run a single trading iteration"""
        self.iteration += 1
        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"Iteration #{self.iteration} - {datetime.now()}")
        self.logger.info(f"{'='*80}")

        try:
            # Step 1: Collect market data
            self.logger.info("📊 Step 1: Collecting market data...")
            market_data = self.data_collector.get_multiple_symbols(
                symbols=self.config.symbols,
                short_interval=self.config.indicators["short_timeframe"],
                long_interval=self.config.indicators["long_timeframe"],
            )

            if not market_data:
                self.logger.warning("No market data collected, skipping iteration")
                return

            self.logger.info(f"✓ Collected data for {len(market_data)} symbols")

            # Step 2: Get account state
            account_state = None
            if self.config.hyperliquid_account_address:
                try:
                    account_state = self.data_collector.get_account_state(
                        self.config.hyperliquid_account_address
                    )
                    if account_state:
                        self.logger.info(f"✓ Account value: ${account_state['account_value']:.2f}")
                except Exception as e:
                    self.logger.warning(f"Could not fetch account state: {e}")

            # Step 3: Generate prompt for AI
            self.logger.info("🤖 Step 2: Generating AI prompt...")

            # Get initial account value for return calculation
            initial_value_str = get_system_state(self.db_conn, "initial_account_value")
            initial_value = float(initial_value_str) if initial_value_str else None

            prompt = self.prompt_generator.generate_trading_prompt(
                market_data=market_data,
                account_state=account_state,
                initial_account_value=initial_value,
            )
            self.logger.info(f"✓ Prompt generated ({len(prompt)} chars)")
            self.logger.debug(prompt)

            # Step 4: Get AI decision
            self.logger.info("🧠 Step 3: Getting AI decision...")
            decision = self.ai_engine.get_trading_decision(prompt)

            if not decision:
                self.logger.error("Failed to get valid AI decision")
                return

            self.logger.info(f"✓ AI Decision: {decision['action'].upper()}")
            self.logger.info(f"  Symbol: {decision.get('symbol', 'N/A')}")
            self.logger.info(f"  Reasoning: {decision.get('reasoning', '')[:100]}...")

            # Step 5: Save AI decision to database
            conn = get_db_connection(self.config.database_path)
            decision_id = save_ai_decision(
                conn,
                timestamp=datetime.now(),
                invocation_count=self.iteration,
                model_response=decision.get("raw_response", ""),
                parsed_action=decision["action"],
                target_symbol=decision.get("symbol"),
                reasoning=decision.get("reasoning"),
                confidence=decision.get("confidence"),
            )
            self.logger.info(f"✓ Decision saved (ID: {decision_id})")

            # Step 6: Execute trade (if not hold)
            if decision["action"] != "hold":
                self.logger.info(f"💼 Step 4: Executing trade...")
                self.logger.info(f"  Action: {decision['action'].upper()} {decision.get('quantity', '')} {decision.get('symbol', '')} at {decision.get('price', 'market price')}")

                # Execute decision
                result = await self.executor.execute_decision(decision)

                # Determine trade status based on result
                if result.get("success"):
                    trade_status = "filled"
                    self.logger.info(f"✓ Trade executed successfully")
                    self.logger.info(f"  Order ID: {result.get('order_id', 'N/A')}")
                    self.logger.info(f"  Executed at: {result.get('price', 'N/A')}")
                else:
                    trade_status = "failed"
                    error_msg = result.get("error", "Unknown error")
                    self.logger.error(f"✗ Trade failed: {error_msg}")

                    # Log full error details for debugging
                    if "result" in result:
                        self.logger.error(f"  Full response: {result['result']}")

                # Save trade to database
                trade_id = save_trade(
                    conn,
                    decision_id=decision_id,
                    symbol=decision.get("symbol", ""),
                    action=decision["action"],
                    quantity=decision.get("quantity"),
                    price=result.get("price") if result.get("success") else decision.get("price"),
                    leverage=decision.get("leverage"),
                    stop_loss=decision.get("stop_loss"),
                    take_profit=decision.get("take_profit"),
                    status=trade_status,
                    error_message=result.get("error"),
                    executed_at=datetime.now(),
                )
                self.logger.info(f"Trade saved to database (ID: {trade_id})")
            else:
                self.logger.info("⏸  No trade action (HOLD)")

            # Step 7: Save market snapshots
            for symbol, data in market_data.items():
                short_tf = data.get("short_timeframe", {})
                if short_tf:
                    save_market_snapshot(
                        conn,
                        timestamp=datetime.now(),
                        symbol=symbol,
                        price=short_tf.get("current_price"),
                        ema20=short_tf.get("ema20", [0])[-1],
                        macd=short_tf.get("macd", [0])[-1],
                        rsi7=short_tf.get("rsi7", [0])[-1],
                        rsi14=short_tf.get("rsi14", [0])[-1],
                    )

            # Step 8: Save account snapshot
            if account_state:
                save_account_snapshot(
                    conn,
                    timestamp=datetime.now(),
                    total_value=account_state["account_value"],
                    available_cash=account_state.get("withdrawable", 0),
                    positions=str(account_state.get("positions", [])),
                )

            conn.close()

            self.logger.info(f"✅ Iteration #{self.iteration} completed successfully")

        except Exception as e:
            self.logger.error(f"Error in iteration #{self.iteration}: {e}", exc_info=True)

    async def run(self):
        """Main trading loop"""
        self.running = True
        interval_seconds = self.config.trading_interval_minutes * 60
        self.logger.info(f"\n🚀 Starting trading loop (interval: {self.config.trading_interval_minutes}min)")

        while self.running:
            try:
                await self.run_single_iteration()

                # Wait for next iteration
                self.logger.info(f"\n⏰ Waiting {self.config.trading_interval_minutes} minutes for next iteration...")
                await asyncio.sleep(interval_seconds)

            except KeyboardInterrupt:
                self.logger.info("\n⚠️  Keyboard interrupt received, shutting down...")
                self.running = False
                break
            except Exception as e:
                self.logger.error(f"Fatal error: {e}", exc_info=True)
                self.logger.info("Waiting 60 seconds before retry...")
                await asyncio.sleep(60)

        self.logger.info("Trading system stopped")

    def stop(self):
        """Stop the trading system"""
        self.running = False


async def main():
    """Entry point"""
    system = TradingSystem()

    try:
        await system.run()
    except KeyboardInterrupt:
        print("\n👋 Shutting down gracefully...")
        system.stop()


if __name__ == "__main__":
    asyncio.run(main())

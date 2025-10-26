#!/usr/bin/env python3
"""Test complete system integration"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from main import TradingSystem


async def test_single_iteration():
    """Test one complete iteration of the trading system"""
    print("=" * 80)
    print("🧪 Testing AI Trading System - Single Iteration")
    print("=" * 80)

    try:
        # Initialize system
        print("\n📦 Initializing system...")
        system = TradingSystem()

        # Run one iteration
        print("\n▶️  Running single iteration...\n")
        await system.run_single_iteration()

        print("\n" + "=" * 80)
        print("✅ Test completed successfully!")
        print("=" * 80)

        # Show results
        print("\n📊 Check the results:")
        print(f"  - Database: {system.config.database_path}")
        print(f"  - Logs: {system.config.logging_config['path']}")
        print("\n💡 To run continuously: uv run python run.py")

    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(test_single_iteration())

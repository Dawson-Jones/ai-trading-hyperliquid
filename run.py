#!/usr/bin/env python3
"""Startup script for AI Trading System"""

import asyncio
import sys

from src.main import main

if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║       🤖 AI Crypto Trading System 🤖                    ║
    ║                                                          ║
    ║       Powered by Qwen3-Max + Hyperliquid               ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    """)

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        sys.exit(0)

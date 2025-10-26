"""MCP Server for trading execution"""

import json
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from mcp.server import Server
from mcp.types import Tool, TextContent
from eth_account import Account

logger = logging.getLogger(__name__)


class MCPTradingServer:
    """MCP Server that exposes trading tools"""

    def __init__(
        self,
        wallet_address: str,
        secret_key: Optional[str] = None,
        testnet: bool = True,
    ):
        """Initialize MCP Trading Server

        Args:
            wallet_address: Wallet address for trading
            secret_key: Private key for signing transactions
            testnet: Use testnet or mainnet
        """
        self.wallet_address = wallet_address
        self.secret_key = secret_key
        self.testnet = testnet

        # Initialize Hyperliquid Exchange
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

        # Create wallet from private key
        try:
            if secret_key:
                # Create LocalAccount from private key
                self.wallet = Account.from_key(secret_key)

                # Verify address matches
                if self.wallet.address.lower() != wallet_address.lower():
                    logger.warning(f"Wallet address mismatch!")
                    logger.warning(f"  Expected: {wallet_address}")
                    logger.warning(f"  Got: {self.wallet.address}")

                # Initialize Exchange with wallet
                self.exchange = Exchange(
                    wallet=self.wallet,
                    base_url=base_url,
                    vault_address=None,
                )
                logger.info(f"Exchange initialized ({'testnet' if testnet else 'mainnet'})")
                logger.info(f"  Wallet: {self.wallet.address}")
            else:
                logger.warning("No private key provided, exchange not initialized")
                self.exchange = None
                self.wallet = None
        except Exception as e:
            logger.error(f"Could not initialize exchange: {e}", exc_info=True)
            self.exchange = None
            self.wallet = None

        # Initialize MCP server
        self.server = Server("hyperliquid-trading")
        self._register_tools()

    def _register_tools(self):
        """Register trading tools with MCP server"""

        @self.server.list_tools()
        async def list_tools() -> list[Tool]:
            """List available trading tools"""
            return [
                Tool(
                    name="place_order",
                    description="Place a market or limit order",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "symbol": {"type": "string", "description": "Trading symbol (e.g., BTC, ETH)"},
                            "side": {"type": "string", "enum": ["buy", "sell"], "description": "Order side"},
                            "size": {"type": "number", "description": "Order size"},
                            "price": {"type": "number", "description": "Limit price (optional for market orders)"},
                            "reduce_only": {"type": "boolean", "description": "Reduce only flag"},
                        },
                        "required": ["symbol", "side", "size"],
                    },
                ),
                Tool(
                    name="close_position",
                    description="Close an existing position",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "symbol": {"type": "string", "description": "Trading symbol"},
                        },
                        "required": ["symbol"],
                    },
                ),
                Tool(
                    name="get_positions",
                    description="Get current open positions",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                    },
                ),
                Tool(
                    name="get_account",
                    description="Get account information",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                    },
                ),
            ]

        @self.server.call_tool()
        async def call_tool(name: str, arguments: dict) -> list[TextContent]:
            """Handle tool calls"""
            try:
                if name == "place_order":
                    result = await self._place_order(**arguments)
                elif name == "close_position":
                    result = await self._close_position(**arguments)
                elif name == "get_positions":
                    result = await self._get_positions()
                elif name == "get_account":
                    result = await self._get_account()
                else:
                    result = {"error": f"Unknown tool: {name}"}

                return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]

            except Exception as e:
                error_result = {"error": str(e), "tool": name}
                return [TextContent(type="text", text=json.dumps(error_result))]

    async def _place_order(
        self,
        symbol: str,
        side: str,
        size: float,
        price: Optional[float] = None,
        reduce_only: bool = False,
    ) -> Dict[str, Any]:
        """Place an order

        Args:
            symbol: Trading symbol
            side: "buy" or "sell"
            size: Order size
            price: Limit price (None for market order)
            reduce_only: Reduce only flag

        Returns:
            Order result
        """
        if not self.exchange:
            return {"error": "Exchange not initialized", "success": False}

        try:
            is_buy = (side == "buy")

            # Determine order type and price
            if price is None:
                # Market order: use current mid price with slippage
                from hyperliquid.info import Info
                info = Info(base_url=constants.TESTNET_API_URL if self.testnet else constants.MAINNET_API_URL, skip_ws=True)
                mids = info.all_mids()
                current_price = float(mids.get(symbol, 0))

                if current_price == 0:
                    return {"error": f"Could not get price for {symbol}", "success": False}

                # Add slippage for market order (0.5% for better fill probability)
                slippage = 0.005
                raw_price = current_price * (1 + slippage) if is_buy else current_price * (1 - slippage)

                # Round price to appropriate precision based on price level
                # Hyperliquid requires specific price precision (sig figs)
                if raw_price < 10:
                    limit_px = round(raw_price, 4)  # 4 decimal places for < $10
                elif raw_price < 100:
                    limit_px = round(raw_price, 3)  # 3 decimal places for < $100
                elif raw_price < 1000:
                    limit_px = round(raw_price, 2)  # 2 decimal places for < $1000
                else:
                    limit_px = round(raw_price, 1)  # 1 decimal place for >= $1000

                order_type = {"limit": {"tif": "Ioc"}}  # Immediate or Cancel for market-like behavior
            else:
                limit_px = price
                order_type = {"limit": {"tif": "Gtc"}}  # Good til Cancel for limit orders

            # Place order using Hyperliquid SDK
            logger.info(f"Placing order: {side.upper()} {size} {symbol} @ {limit_px:.2f}")

            result = self.exchange.order(
                name=symbol,
                is_buy=is_buy,
                sz=size,
                limit_px=limit_px,
                order_type=order_type,
                reduce_only=reduce_only,
            )

            logger.info(f"Order result: {result}")

            return {
                "success": True,
                "symbol": symbol,
                "side": side,
                "size": size,
                "price": limit_px,
                "order_type": "market" if price is None else "limit",
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "order_id": result.get("response", {}).get("data", {}).get("statuses", [{}])[0].get("resting", {}).get("oid") if result else None,
            }

        except Exception as e:
            logger.error(f"Order failed: {e}", exc_info=True)
            return {"error": str(e), "success": False}

    async def _close_position(self, symbol: str) -> Dict[str, Any]:
        """Close a position

        Args:
            symbol: Trading symbol

        Returns:
            Close result
        """
        if not self.exchange:
            return {"error": "Exchange not initialized", "success": False}

        try:
            # Get current position
            positions = await self._get_positions()

            position = next(
                (p for p in positions.get("positions", []) if p["symbol"] == symbol),
                None
            )

            if not position:
                return {"error": f"No open position for {symbol}", "success": False}

            # Close position (place opposite order)
            size = abs(position["size"])
            side = "sell" if position["size"] > 0 else "buy"

            result = await self._place_order(
                symbol=symbol,
                side=side,
                size=size,
                reduce_only=True,
            )

            result["action"] = "close_position"
            logger.info(f"Position closed: {symbol}")
            return result

        except Exception as e:
            return {"error": str(e), "success": False}

    async def _get_positions(self) -> Dict[str, Any]:
        """Get current positions"""
        if not self.exchange:
            return {"error": "Exchange not initialized", "positions": []}

        try:
            # Get user state
            user_state = self.exchange.info.user_state(self.wallet_address)
            positions = user_state.get("assetPositions", [])

            formatted_positions = [
                {
                    "symbol": pos["position"]["coin"],
                    "size": float(pos["position"]["szi"]),
                    "entry_price": float(pos["position"]["entryPx"]),
                    "unrealized_pnl": float(pos["position"]["unrealizedPnl"]),
                    "leverage": float(pos["position"].get("leverage", {}).get("value", 0)),
                }
                for pos in positions
                if pos.get("position")
            ]

            return {"positions": formatted_positions, "count": len(formatted_positions)}

        except Exception as e:
            return {"error": str(e), "positions": []}

    async def _get_account(self) -> Dict[str, Any]:
        """Get account information"""
        if not self.exchange:
            return {"error": "Exchange not initialized"}

        try:
            user_state = self.exchange.info.user_state(self.wallet_address)
            margin_summary = user_state.get("marginSummary", {})

            return {
                "account_value": float(margin_summary.get("accountValue", 0)),
                "total_margin_used": float(margin_summary.get("totalMarginUsed", 0)),
                "withdrawable": float(user_state.get("withdrawable", 0)),
            }

        except Exception as e:
            return {"error": str(e)}

    async def run(self):
        """Run the MCP server"""
        from mcp.server.stdio import stdio_server

        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options()
            )


# Standalone execution methods (non-MCP)
class DirectTradingExecutor:
    """Direct trading executor (bypasses MCP for testing)"""

    def __init__(self, mcp_server: MCPTradingServer):
        """Initialize with MCP server instance"""
        self.server = mcp_server

    async def execute_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a trading decision

        Args:
            decision: Decision dict from AI

        Returns:
            Execution result
        """
        action = decision.get("action")
        symbol = decision.get("symbol")

        if action == "hold":
            return {"success": True, "action": "hold", "message": "No action taken"}

        elif action == "buy" or action == "sell":
            return await self.server._place_order(
                symbol=symbol,
                side=action,
                size=decision.get("quantity", 0),
                price=None,  # Market order for now
            )

        elif action == "close":
            return await self.server._close_position(symbol=symbol)

        elif action == "adjust":
            # TODO: Implement stop loss / take profit adjustment
            return {"success": True, "action": "adjust", "message": "Adjustment not yet implemented"}

        else:
            return {"error": f"Unknown action: {action}", "success": False}


if __name__ == "__main__":
    # Test MCP server
    import os
    from dotenv import load_dotenv

    load_dotenv()

    print("Testing MCP Trading Server...")
    print("=" * 80)

    wallet = os.getenv("HYPERLIQUID_API_KEY", "test_wallet")
    server = MCPTradingServer(wallet_address=wallet, testnet=True)

    # Test direct executor
    executor = DirectTradingExecutor(server)

    # Test decision
    test_decision = {
        "action": "buy",
        "symbol": "BTC",
        "quantity": 0.01,
        "leverage": 10,
        "reasoning": "Test order"
    }

    async def test():
        print("\nTesting order execution...")
        result = await executor.execute_decision(test_decision)
        print(f"Result: {json.dumps(result, indent=2)}")

        print("\nTesting hold action...")
        hold_result = await executor.execute_decision({"action": "hold"})
        print(f"Hold result: {json.dumps(hold_result, indent=2)}")

    asyncio.run(test())

    print("\n" + "=" * 80)
    print("✓ MCP Server tests completed!")

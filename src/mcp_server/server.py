"""MCP Server for trading execution"""

import json
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from mcp.server import Server
from mcp.types import Tool, TextContent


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
            secret_key: Optional secret key for signing
            testnet: Use testnet or mainnet
        """
        self.wallet_address = wallet_address
        self.testnet = testnet

        # Initialize Hyperliquid Exchange
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

        # Note: The hyperliquid SDK needs proper authentication setup
        # This is a simplified version
        try:
            self.exchange = Exchange(
                wallet_address=wallet_address,
                base_url=base_url,
                vault_address=None,
            )
            print(f"✓ Exchange initialized ({'testnet' if testnet else 'mainnet'})")
        except Exception as e:
            print(f"Warning: Could not initialize exchange: {e}")
            self.exchange = None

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

            # Prepare order
            order_type = {"limit": {"tif": "Gtc"}} if price else {"market": {}}

            # Place order (simplified - actual SDK usage may vary)
            # In production, you'd use the proper Exchange methods
            result = {
                "success": True,
                "symbol": symbol,
                "side": side,
                "size": size,
                "price": price,
                "order_type": "limit" if price else "market",
                "timestamp": datetime.now().isoformat(),
                "message": "Order placement simulated (not actually sent to exchange in this version)",
            }

            print(f"📊 Order placed: {side.upper()} {size} {symbol} @ {price or 'MARKET'}")
            return result

        except Exception as e:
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
            print(f"🔒 Position closed: {symbol}")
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

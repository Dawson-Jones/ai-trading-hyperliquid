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
        account_address: str,
        secret_key: str,
        testnet: bool = True,
    ):
        """Initialize MCP Trading Server

        Args:
            account_address: Main account address (for querying balance/positions)
            secret_key: API wallet private key (for signing transactions)
            testnet: Use testnet or mainnet
        """
        self.account_address = account_address
        self.secret_key = secret_key
        self.testnet = testnet

        # Initialize Hyperliquid Exchange
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL

        # Create API wallet from private key
        if not secret_key:
            raise ValueError("Private key is required to initialize trading server")

        try:
            # Create API wallet (agent wallet) from private key for signing
            self.api_wallet = Account.from_key(secret_key)

            # Initialize Exchange with API wallet
            self.exchange = Exchange(
                wallet=self.api_wallet,
                base_url=base_url,
                vault_address=None,
            )
            logger.info(f"Exchange initialized ({'testnet' if testnet else 'mainnet'})")
            logger.info(f"  API Wallet (for signing): {self.api_wallet.address}")
            logger.info(f"  Main Account (for info): {self.account_address}")
        except Exception as e:
            logger.error(f"Could not initialize exchange: {e}", exc_info=True)
            raise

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

                # Add slippage for market order (1% for better fill probability)
                slippage = 0.01
                raw_price = current_price * (1 + slippage) if is_buy else current_price * (1 - slippage)

                # Round to 5 significant figures (standard for Hyperliquid)
                import math
                if raw_price > 0:
                    sig_figs = 5
                    magnitude = math.floor(math.log10(abs(raw_price)))
                    decimal_places = sig_figs - magnitude - 1
                    limit_px = round(raw_price, max(0, decimal_places))
                else:
                    limit_px = raw_price

                logger.info(f"Market order price: current={current_price}, raw={raw_price:.2f}, rounded={limit_px}")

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

            # Check if order actually succeeded by examining status
            success = False
            error_message = None
            order_id = None

            if result and result.get("status") == "ok":
                statuses = result.get("response", {}).get("data", {}).get("statuses", [])
                if statuses and len(statuses) > 0:
                    status = statuses[0]
                    # Check if there's an error in the status
                    if "error" in status:
                        error_message = status["error"]
                        logger.error(f"Order rejected by exchange: {error_message}")
                    elif "filled" in status:
                        success = True
                        filled_data = status["filled"]
                        order_id = filled_data.get("oid")
                        total_sz = filled_data.get("totalSz", size)
                        avg_px = filled_data.get("avgPx", limit_px)
                        logger.info(f"Order filled: ID={order_id}, Size={total_sz} (requested {size}), AvgPx={avg_px}")
                    elif "resting" in status:
                        success = True
                        order_id = status["resting"].get("oid")
                        logger.info(f"Order resting: {order_id}")
                    else:
                        # Unknown status type
                        error_message = f"Unknown order status: {status}"
                        logger.warning(error_message)
            else:
                error_message = f"Exchange returned non-ok status: {result.get('status') if result else 'No result'}"
                logger.error(error_message)

            return {
                "success": success,
                "symbol": symbol,
                "side": side,
                "size": size,
                "price": limit_px,
                "order_type": "market" if price is None else "limit",
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "order_id": order_id,
                "error": error_message,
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

            logger.info(f"Closing position: {symbol}, Current size: {size}, Side: {side}")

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
            # Get user state using main account address
            user_state = self.exchange.info.user_state(self.account_address)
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
            user_state = self.exchange.info.user_state(self.account_address)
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

    account_address = os.getenv("HYPERLIQUID_ACCOUNT_ADDRESS")
    secret = os.getenv("HYPERLIQUID_SECRET_KEY")

    if not account_address or not secret:
        print("❌ Error: HYPERLIQUID_ACCOUNT_ADDRESS and HYPERLIQUID_SECRET_KEY must be set in .env file")
        print("\n" + "=" * 80)
        exit(1)

    try:
        server = MCPTradingServer(account_address=account_address, secret_key=secret, testnet=True)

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
    except Exception as e:
        print(f"❌ Error initializing server: {e}")
        print("\n" + "=" * 80)
        exit(1)

"""Trade execution module - simplified without MCP"""

import logging
import math
from typing import Dict, Any, Optional
from datetime import datetime
from hyperliquid.exchange import Exchange
from hyperliquid.info import Info
from hyperliquid.utils import constants
from eth_account import Account

logger = logging.getLogger(__name__)


class TradeExecutor:
    """Executes trades on Hyperliquid exchange"""

    def __init__(
        self,
        account_address: str,
        secret_key: str,
        testnet: bool = True,
    ):
        """Initialize Trade Executor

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

        try:
            # Create API wallet (agent wallet) from private key for signing
            self.api_wallet = Account.from_key(secret_key)

            # Initialize Exchange with API wallet
            self.exchange = Exchange(
                wallet=self.api_wallet,
                base_url=base_url,
                vault_address=None,
            )

            # Initialize Info API
            self.info = Info(base_url=base_url, skip_ws=True)

            logger.info(f"Trade Executor initialized ({'testnet' if testnet else 'mainnet'})")
            logger.info(f"  API Wallet (for signing): {self.api_wallet.address}")
            logger.info(f"  Main Account (for info): {self.account_address}")
        except Exception as e:
            logger.error(f"Could not initialize trade executor: {e}", exc_info=True)
            raise

    async def execute_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a trading decision from AI

        Args:
            decision: Decision dict from AI with keys: action, symbol, quantity, etc.

        Returns:
            Execution result
        """
        action = decision.get("action")
        symbol = decision.get("symbol")

        if action == "hold":
            return {"success": True, "action": "hold", "message": "No action taken"}

        elif action == "buy" or action == "sell":
            return await self._place_order(
                symbol=symbol,
                side=action,
                size=decision.get("quantity", 0),
                price=None,  # Market order
            )

        elif action == "close":
            return await self._close_position(symbol=symbol)

        elif action == "adjust":
            # TODO: Implement stop loss / take profit adjustment
            return {"success": True, "action": "adjust", "message": "Adjustment not yet implemented"}

        else:
            return {"error": f"Unknown action: {action}", "success": False}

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
        try:
            is_buy = (side == "buy")

            # Determine order type and price
            if price is None:
                # Market order: use current mid price with slippage
                mids = self.info.all_mids()
                current_price = float(mids.get(symbol, 0))

                if current_price == 0:
                    return {"error": f"Could not get price for {symbol}", "success": False}

                # Add slippage for market order (1% for better fill probability)
                slippage = 0.01
                raw_price = current_price * (1 + slippage) if is_buy else current_price * (1 - slippage)

                # Round to 5 significant figures (standard for Hyperliquid)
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
        try:
            # Get user state using main account address
            user_state = self.info.user_state(self.account_address)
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

    async def get_account(self) -> Dict[str, Any]:
        """Get account information"""
        try:
            user_state = self.info.user_state(self.account_address)
            margin_summary = user_state.get("marginSummary", {})

            return {
                "account_value": float(margin_summary.get("accountValue", 0)),
                "total_margin_used": float(margin_summary.get("totalMarginUsed", 0)),
                "withdrawable": float(user_state.get("withdrawable", 0)),
            }

        except Exception as e:
            return {"error": str(e)}

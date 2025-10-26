"""AI decision engine for trading"""

import json
import time
import logging
from typing import Dict, Any, Optional
from openai import OpenAI

logger = logging.getLogger(__name__)


class AIEngine:
    """AI engine for trading decisions using Qwen"""

    SYSTEM_PROMPT = """You are an expert cryptocurrency trading AI with deep knowledge of technical analysis, market dynamics, and risk management. Your task is to analyze market data and make trading decisions.

**IMPORTANT GUIDELINES:**
1. Analyze all technical indicators carefully (EMA, MACD, RSI, volume, ATR)
2. Consider both short-term (3m) and long-term (4h) trends
3. Pay attention to overbought/oversold conditions (RSI > 70 or RSI < 30)
4. Consider trend confirmation (MACD and EMA alignment)
5. Respect risk management rules (max 5% risk per trade)
6. Always provide stop loss and take profit levels
7. Be conservative - when in doubt, choose "hold"

**RESPONSE FORMAT:**
You must respond with ONLY a valid JSON object in this exact format:
{
  "action": "buy|sell|close|hold|adjust",
  "symbol": "BTC|ETH|SOL|BNB|XRP|DOGE",
  "quantity": 0.5,
  "leverage": 15,
  "stop_loss": 110000.0,
  "take_profit": 115000.0,
  "confidence": 0.75,
  "reasoning": "Brief explanation of your decision"
}

**ACTIONS:**
- "buy": Open a long position
- "sell": Open a short position
- "close": Close an existing position
- "hold": Do nothing, wait for better opportunities
- "adjust": Adjust stop loss or take profit on existing position

**CONSTRAINTS:**
- leverage: between 10 and 20
- confidence: between 0 and 1
- Always provide reasoning
- Only suggest one action at a time
"""

    def __init__(
        self,
        api_key: str,
        model: str = "qwen3-max",
        api_base: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        retry_attempts: int = 3,
    ):
        """Initialize AI engine

        Args:
            api_key: Qwen API key
            model: Model name
            api_base: API base URL
            temperature: Sampling temperature
            max_tokens: Max tokens in response
            retry_attempts: Number of retry attempts
        """
        self.client = OpenAI(api_key=api_key, base_url=api_base)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.retry_attempts = retry_attempts

    def get_trading_decision(self, prompt: str) -> Optional[Dict[str, Any]]:
        """Get trading decision from AI

        Args:
            prompt: Trading prompt with market data

        Returns:
            Parsed trading decision dict, or None if failed
        """
        for attempt in range(self.retry_attempts):
            try:
                # Call AI
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                )

                # Extract response
                content = response.choices[0].message.content.strip()

                # Try to parse JSON
                decision = self._parse_response(content)

                if decision:
                    # Validate decision
                    if self._validate_decision(decision):
                        decision["raw_response"] = content
                        decision["model"] = response.model
                        return decision
                    else:
                        logger.warning(f"Invalid decision format on attempt {attempt + 1}")

            except Exception as e:
                logger.error(f"Error getting AI decision (attempt {attempt + 1}): {e}")
                if attempt < self.retry_attempts - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff

        return None

    def _parse_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse AI response to extract JSON

        Args:
            response: Raw response string

        Returns:
            Parsed dict or None
        """
        try:
            # Try direct JSON parse
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code blocks
            if "```json" in response:
                start = response.find("```json") + 7
                end = response.find("```", start)
                json_str = response[start:end].strip()
                try:
                    return json.loads(json_str)
                except:
                    pass

            # Try to find JSON object in text
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                json_str = response[start:end]
                try:
                    return json.loads(json_str)
                except:
                    pass

            return None

    def _validate_decision(self, decision: Dict[str, Any]) -> bool:
        """Validate trading decision

        Args:
            decision: Decision dict

        Returns:
            True if valid
        """
        # Required fields
        required = ["action", "reasoning"]
        if not all(k in decision for k in required):
            logger.warning(f"Missing required fields: {required}")
            return False

        # Valid actions
        valid_actions = ["buy", "sell", "close", "hold", "adjust"]
        if decision["action"] not in valid_actions:
            logger.warning(f"Invalid action: {decision['action']}")
            return False

        # If action is not hold, need more fields
        if decision["action"] in ["buy", "sell"]:
            required_trade = ["symbol", "leverage"]
            if not all(k in decision for k in required_trade):
                logger.warning(f"Missing trade fields for {decision['action']}: {required_trade}")
                return False

            # Validate leverage
            leverage = decision.get("leverage", 0)
            if not (10 <= leverage <= 20):
                logger.warning(f"Invalid leverage: {leverage} (must be 10-20)")
                return False

        # Validate confidence if present
        if "confidence" in decision:
            confidence = decision["confidence"]
            if not (0 <= confidence <= 1):
                logger.warning(f"Invalid confidence: {confidence}")
                return False

        return True


if __name__ == "__main__":
    # Test AI engine
    import os
    from dotenv import load_dotenv

    load_dotenv()

    print("Testing AI Engine...")
    print("=" * 80)

    api_key = os.getenv("QWEN_API_KEY")
    if not api_key:
        print("✗ QWEN_API_KEY not set")
        exit(1)

    engine = AIEngine(api_key=api_key)

    # Test prompt
    test_prompt = """It has been 100 minutes since you started trading. The current time is 2025-10-27 00:00:00 and you've been invoked 10 times.
***ALL OF THE PRICE OR SIGNAL DATA BELOW IS ORDERED: OLDEST → NEWEST***

## CURRENT MARKET STATE FOR ALL COINS
### ALL BTC DATA
current_price = 111749.50, current_ema20 = 111540.457, current_macd = 90.966, current_rsi (7 period) = 90.03

**Intraday series (by minute, oldest → latest):**
Mid prices: [111450.500, 111432.000, 111474.000, 111541.000, 111635.000, 111651.500, 111653.000, 111717.000, 111741.500, 111749.500]
RSI indicators (7‑Period): [77.076, 63.043, 73.656, 80.176, 87.348, 88.061, 84.719, 88.291, 88.640, 90.030]

## HERE IS YOUR ACCOUNT INFORMATION & PERFORMANCE
Current Total Return: 50%
Available Cash: 5000.00
Current Account Value: 15000.00
Current live positions: None
"""

    print("Sending test prompt to AI...")
    decision = engine.get_trading_decision(test_prompt)

    if decision:
        print("\n✓ AI Decision received:")
        print(json.dumps(decision, indent=2, ensure_ascii=False))
    else:
        print("\n✗ Failed to get valid decision")

    print("\n" + "=" * 80)

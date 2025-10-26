"""Test Qwen API connection"""

import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def test_qwen_api():
    """Test Qwen API connection"""
    print("=" * 60)
    print("Qwen API Connection Test")
    print("=" * 60)

    api_key = os.getenv("QWEN_API_KEY")
    api_base = os.getenv("QWEN_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    model = os.getenv("QWEN_MODEL", "qwen3-max")

    if not api_key:
        print("✗ QWEN_API_KEY not set in .env")
        return False

    print(f"API Base: {api_base}")
    print(f"Model: {model}")
    print()

    try:
        # Initialize OpenAI client (Qwen uses OpenAI-compatible API)
        client = OpenAI(
            api_key=api_key,
            base_url=api_base,
        )

        # Test simple completion
        print("Testing simple completion...")
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a helpful trading assistant."},
                {"role": "user", "content": "What is Bitcoin?"}
            ],
            temperature=0.7,
            max_tokens=100,
        )

        # Print response
        content = response.choices[0].message.content
        print(f"✓ API call successful")
        print(f"  Model used: {response.model}")
        print(f"  Response preview: {content[:150]}...")
        print()

        # Test structured response (for trading decision)
        print("Testing structured trading decision...")
        response2 = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a crypto trading AI. Respond in JSON format."},
                {"role": "user", "content": "BTC price is $111,000. RSI is 90 (overbought). MACD is positive. What should I do? Reply in JSON: {\"action\": \"buy/sell/hold\", \"reasoning\": \"...\"}"}
            ],
            temperature=0.7,
            max_tokens=200,
        )

        content2 = response2.choices[0].message.content
        print(f"✓ Structured response test successful")
        print(f"  Response: {content2}")
        print()

        print("=" * 60)
        print("✓ All Qwen API tests passed!")
        print("=" * 60)
        return True

    except Exception as e:
        print(f"✗ Failed to connect to Qwen API: {e}")
        print(f"  Error type: {type(e).__name__}")
        print("=" * 60)
        return False


if __name__ == "__main__":
    test_qwen_api()

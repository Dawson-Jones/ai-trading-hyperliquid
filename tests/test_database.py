"""Test database initialization"""

from datetime import datetime
from src.database.models import (
    init_database,
    get_db_connection,
    save_ai_decision,
    save_trade,
    save_market_snapshot,
    save_account_snapshot,
)


def test_database_init():
    """Test database initialization and basic CRUD operations"""
    # Initialize database
    test_db_path = "./data/test_trading.db"
    init_database(test_db_path)

    # Get connection
    conn = get_db_connection(test_db_path)

    # Test AI decision
    decision_id = save_ai_decision(
        conn,
        timestamp=datetime.now(),
        invocation_count=1,
        model_response='{"action": "buy", "symbol": "BTC"}',
        parsed_action="buy",
        target_symbol="BTC",
        reasoning="Test reasoning",
        confidence=0.85,
    )
    print(f"✓ AI decision saved with ID: {decision_id}")

    # Test trade
    trade_id = save_trade(
        conn,
        decision_id=decision_id,
        symbol="BTC",
        action="buy",
        quantity=0.5,
        price=111000.0,
        leverage=15,
        stop_loss=110000.0,
        take_profit=115000.0,
        order_id="test_order_123",
        status="filled",
        executed_at=datetime.now(),
    )
    print(f"✓ Trade saved with ID: {trade_id}")

    # Test market snapshot
    snapshot_id = save_market_snapshot(
        conn,
        timestamp=datetime.now(),
        symbol="BTC",
        price=111749.5,
        ema20=111540.457,
        macd=90.966,
        rsi7=90.03,
        rsi14=81.641,
        open_interest=28731.73,
        funding_rate=0.0000125,
    )
    print(f"✓ Market snapshot saved with ID: {snapshot_id}")

    # Test account snapshot
    account_id = save_account_snapshot(
        conn,
        timestamp=datetime.now(),
        total_value=17703.79,
        available_cash=97.8,
        total_return_pct=77.04,
        sharpe_ratio=0.308,
        positions='[{"symbol": "BTC", "quantity": 1.96}]',
    )
    print(f"✓ Account snapshot saved with ID: {account_id}")

    # Verify data
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM ai_decisions")
    assert cursor.fetchone()[0] == 1

    cursor.execute("SELECT COUNT(*) FROM trades")
    assert cursor.fetchone()[0] == 1

    cursor.execute("SELECT COUNT(*) FROM market_snapshots")
    assert cursor.fetchone()[0] == 1

    cursor.execute("SELECT COUNT(*) FROM account_snapshots")
    assert cursor.fetchone()[0] == 1

    conn.close()
    print("\n✓ All database tests passed!")


if __name__ == "__main__":
    test_database_init()

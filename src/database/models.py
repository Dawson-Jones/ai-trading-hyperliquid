"""Database models and initialization"""

import sqlite3
from pathlib import Path
from typing import Optional
from datetime import datetime


# SQL schema definitions
SCHEMA_AI_DECISIONS = """
CREATE TABLE IF NOT EXISTS ai_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    invocation_count INTEGER,
    model_response TEXT,
    parsed_action TEXT,
    target_symbol TEXT,
    reasoning TEXT,
    confidence REAL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

SCHEMA_TRADES = """
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id INTEGER,
    symbol TEXT NOT NULL,
    action TEXT NOT NULL,
    quantity REAL,
    price REAL,
    leverage INTEGER,
    stop_loss REAL,
    take_profit REAL,
    order_id TEXT,
    status TEXT,
    error_message TEXT,
    executed_at DATETIME,
    FOREIGN KEY (decision_id) REFERENCES ai_decisions(id)
);
"""

SCHEMA_MARKET_SNAPSHOTS = """
CREATE TABLE IF NOT EXISTS market_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    symbol TEXT NOT NULL,
    price REAL,
    ema20 REAL,
    macd REAL,
    rsi7 REAL,
    rsi14 REAL,
    open_interest REAL,
    funding_rate REAL,
    raw_data TEXT
);
"""

SCHEMA_ACCOUNT_SNAPSHOTS = """
CREATE TABLE IF NOT EXISTS account_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    total_value REAL,
    available_cash REAL,
    total_return_pct REAL,
    sharpe_ratio REAL,
    positions TEXT
);
"""

SCHEMA_SYSTEM_STATE = """
CREATE TABLE IF NOT EXISTS system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

# Index definitions for performance
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_ai_decisions_timestamp ON ai_decisions(timestamp);",
    "CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);",
    "CREATE INDEX IF NOT EXISTS idx_trades_executed_at ON trades(executed_at);",
    "CREATE INDEX IF NOT EXISTS idx_market_snapshots_symbol_timestamp ON market_snapshots(symbol, timestamp);",
    "CREATE INDEX IF NOT EXISTS idx_account_snapshots_timestamp ON account_snapshots(timestamp);",
]


def init_database(db_path: str = "./data/trading.db") -> None:
    """Initialize database with schema

    Args:
        db_path: Path to SQLite database file
    """
    # Ensure directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create tables
    cursor.execute(SCHEMA_AI_DECISIONS)
    cursor.execute(SCHEMA_TRADES)
    cursor.execute(SCHEMA_MARKET_SNAPSHOTS)
    cursor.execute(SCHEMA_ACCOUNT_SNAPSHOTS)
    cursor.execute(SCHEMA_SYSTEM_STATE)

    # Create indexes
    for index_sql in INDEXES:
        cursor.execute(index_sql)

    conn.commit()
    conn.close()

    print(f"✓ Database initialized at {db_path}")


def get_db_connection(db_path: str = "./data/trading.db") -> sqlite3.Connection:
    """Get database connection

    Args:
        db_path: Path to SQLite database file

    Returns:
        SQLite connection object
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Enable dict-like access
    return conn


# Data access functions
def save_ai_decision(
    conn: sqlite3.Connection,
    timestamp: datetime,
    invocation_count: int,
    model_response: str,
    parsed_action: str,
    target_symbol: Optional[str] = None,
    reasoning: Optional[str] = None,
    confidence: Optional[float] = None,
) -> int:
    """Save AI decision to database

    Returns:
        decision_id
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO ai_decisions
        (timestamp, invocation_count, model_response, parsed_action, target_symbol, reasoning, confidence)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (timestamp, invocation_count, model_response, parsed_action, target_symbol, reasoning, confidence),
    )
    conn.commit()
    return cursor.lastrowid


def save_trade(
    conn: sqlite3.Connection,
    decision_id: Optional[int],
    symbol: str,
    action: str,
    quantity: Optional[float] = None,
    price: Optional[float] = None,
    leverage: Optional[int] = None,
    stop_loss: Optional[float] = None,
    take_profit: Optional[float] = None,
    order_id: Optional[str] = None,
    status: str = "pending",
    error_message: Optional[str] = None,
    executed_at: Optional[datetime] = None,
) -> int:
    """Save trade execution to database

    Returns:
        trade_id
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO trades
        (decision_id, symbol, action, quantity, price, leverage, stop_loss, take_profit,
         order_id, status, error_message, executed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (decision_id, symbol, action, quantity, price, leverage, stop_loss, take_profit,
         order_id, status, error_message, executed_at),
    )
    conn.commit()
    return cursor.lastrowid


def save_market_snapshot(
    conn: sqlite3.Connection,
    timestamp: datetime,
    symbol: str,
    price: float,
    ema20: Optional[float] = None,
    macd: Optional[float] = None,
    rsi7: Optional[float] = None,
    rsi14: Optional[float] = None,
    open_interest: Optional[float] = None,
    funding_rate: Optional[float] = None,
    raw_data: Optional[str] = None,
) -> int:
    """Save market snapshot to database

    Returns:
        snapshot_id
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO market_snapshots
        (timestamp, symbol, price, ema20, macd, rsi7, rsi14, open_interest, funding_rate, raw_data)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (timestamp, symbol, price, ema20, macd, rsi7, rsi14, open_interest, funding_rate, raw_data),
    )
    conn.commit()
    return cursor.lastrowid


def save_account_snapshot(
    conn: sqlite3.Connection,
    timestamp: datetime,
    total_value: float,
    available_cash: float,
    total_return_pct: Optional[float] = None,
    sharpe_ratio: Optional[float] = None,
    positions: Optional[str] = None,
) -> int:
    """Save account snapshot to database

    Returns:
        snapshot_id
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO account_snapshots
        (timestamp, total_value, available_cash, total_return_pct, sharpe_ratio, positions)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (timestamp, total_value, available_cash, total_return_pct, sharpe_ratio, positions),
    )
    conn.commit()
    return cursor.lastrowid


def update_trade_status(
    conn: sqlite3.Connection,
    trade_id: int,
    status: str,
    order_id: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """Update trade status"""
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE trades
        SET status = ?, order_id = COALESCE(?, order_id), error_message = ?
        WHERE id = ?
        """,
        (status, order_id, error_message, trade_id),
    )
    conn.commit()


def get_system_state(conn: sqlite3.Connection, key: str) -> Optional[str]:
    """Get system state value by key
    
    Args:
        conn: Database connection
        key: State key (e.g., 'initial_account_value')
        
    Returns:
        Value string or None if not found
    """
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM system_state WHERE key = ?", (key,))
    row = cursor.fetchone()
    return row[0] if row else None


def set_system_state(conn: sqlite3.Connection, key: str, value: str) -> None:
    """Set or update system state value
    
    Args:
        conn: Database connection
        key: State key
        value: State value (will be converted to string)
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT OR REPLACE INTO system_state (key, value, updated_at)
        VALUES (?, ?, CURRENT_TIMESTAMP)
        """,
        (key, str(value)),
    )
    conn.commit()

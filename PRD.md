# AI Crypto Trading System - Product Requirements Document

## 1. 项目概述

### 1.1 项目目标
构建一个基于大模型（Qwen3-Max）的加密货币自动交易系统，通过 AI 分析市场数据并在 Hyperliquid 平台上执行交易决策，以验证当前大模型的智能交易能力。

### 1.2 技术栈
- **AI 模型**: Qwen3-Max (model="qwen3-max")
- **交易平台**: Hyperliquid
- **交易执行**: hyperliquid-python-sdk
- **中间件**: Model Context Protocol (MCP)
- **数据库**: SQLite（轻量级、零配置、适合单机部署）
- **编程语言**: Python
- **依赖管理**: uv

---

## 2. 系统架构

### 2.1 核心组件

```
┌─────────────────────────────────────────────────────────────┐
│                     定时调度器 (3分钟)                        │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│              数据采集模块 (Data Collector)                    │
│  - 获取市场数据 (价格、技术指标)                               │
│  - 获取账户信息 (持仓、盈亏、资金)                             │
│  - 计算衍生指标 (EMA, MACD, RSI, ATR)                        │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│            Prompt 生成器 (Prompt Generator)                  │
│  - 格式化数据为 ai_trading_user_prompt.md 格式                │
│  - 添加时间、调用次数等元信息                                  │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│              AI 决策引擎 (AI Decision Engine)                │
│  - 调用 Qwen3-Max API                                        │
│  - 解析 AI 响应 (buy/sell/hold/adjust)                       │
│  - 验证决策合法性                                             │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│         MCP 交易执行层 (MCP Trading Executor)                │
│  - 通过 MCP Server 暴露交易工具                               │
│  - 调用 hyperliquid-python-sdk                               │
│  - 执行开仓/平仓/调整止损止盈                                  │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│            数据持久化层 (Data Persistence)                    │
│  - 记录 AI 决策日志                                           │
│  - 记录交易执行结果                                           │
│  - 记录市场快照                                               │
│  - 记录性能指标                                               │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 数据流
1. **采集阶段**: 每 3 分钟从 Hyperliquid 获取市场数据
2. **处理阶段**: 计算技术指标，生成标准化 prompt
3. **决策阶段**: 将 prompt 发送给 Qwen3-Max，获取交易决策
4. **执行阶段**: AI 通过 MCP 工具调用 SDK 执行交易
5. **记录阶段**: 所有决策和交易记录存入数据库

---

## 3. 功能需求

### 3.1 数据采集模块

#### 3.1.1 市场数据
- **交易对**: BTC, ETH, SOL, BNB, XRP, DOGE
- **数据类型**:
  - 实时价格 (mid price)
  - 开放利息 (Open Interest)
  - 资金费率 (Funding Rate)
  - 交易量 (Volume)

#### 3.1.2 技术指标
- **短周期 (3分钟)**:
  - EMA-20
  - MACD
  - RSI-7 / RSI-14
  - 最近 10 个数据点

- **长周期 (4小时)**:
  - EMA-20 / EMA-50
  - ATR-3 / ATR-14
  - MACD
  - RSI-14
  - 平均成交量

#### 3.1.3 账户数据
- 总回报率
- 可用资金
- 账户总值
- 当前持仓详情:
  - 币种、数量、开仓价
  - 当前价格、清算价
  - 未实现盈亏
  - 杠杆倍数
  - 止损/止盈订单 ID
- 夏普比率

### 3.2 AI 决策引擎

#### 3.2.1 输入格式
严格遵循 `ai_trading_user_prompt.md` 的格式：
- 元信息（交易时长、调用次数、当前时间）
- 每个币种的完整市场数据
- 账户信息和持仓状态

#### 3.2.2 AI 能力要求
- **决策类型**:
  - `buy`: 开多仓
  - `sell`: 开空仓
  - `close`: 平仓
  - `hold`: 保持当前状态
  - `adjust`: 调整止损/止盈

- **决策参数** (AI 需返回):
  ```json
  {
    "action": "buy",
    "symbol": "BTC",
    "quantity": 0.5,
    "leverage": 15,
    "stop_loss": 110000,
    "take_profit": 115000,
    "confidence": 0.75,
    "reasoning": "AI 的分析原因"
  }
  ```

#### 3.2.3 约束条件
- 单笔交易风险: 2-5% 账户资金
- 杠杆范围: 10-20x
- 最大同时持仓: 6 个币种各 1 个方向
- 必须提供止损/止盈价格

### 3.3 MCP 交易执行层

#### 3.3.1 MCP Server 工具定义
```python
# 工具列表
tools = [
    "place_order",      # 下单
    "cancel_order",     # 撤单
    "modify_order",     # 修改订单
    "get_positions",    # 查询持仓
    "get_account",      # 查询账户
    "close_position"    # 平仓
]
```

#### 3.3.2 工具参数示例
```python
# place_order 工具
{
    "coin": "BTC",
    "is_buy": true,
    "sz": 0.5,
    "limit_px": 111000,
    "reduce_only": false,
    "order_type": {"limit": {"tif": "Gtc"}}
}
```

#### 3.3.3 错误处理
- API 调用失败重试机制（最多 3 次）
- 余额不足时拒绝交易
- 记录所有执行错误

### 3.4 数据持久化

#### 3.4.1 数据库选型
**SQLite** - 原因：
- 零配置，无需独立服务
- 适合单机部署
- Python 原生支持
- 数据量可控（每天约 480 条记录）

#### 3.4.2 数据表设计

**表1: ai_decisions (AI 决策记录)**
```sql
CREATE TABLE ai_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    invocation_count INTEGER,
    model_response TEXT,          -- AI 完整响应
    parsed_action TEXT,            -- buy/sell/hold/close/adjust
    target_symbol TEXT,
    reasoning TEXT,                -- AI 推理原因
    confidence REAL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

**表2: trades (交易执行记录)**
```sql
CREATE TABLE trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id INTEGER,
    symbol TEXT NOT NULL,
    action TEXT NOT NULL,          -- buy/sell/close/adjust
    quantity REAL,
    price REAL,
    leverage INTEGER,
    stop_loss REAL,
    take_profit REAL,
    order_id TEXT,                 -- Hyperliquid 订单 ID
    status TEXT,                   -- pending/filled/failed
    error_message TEXT,
    executed_at DATETIME,
    FOREIGN KEY (decision_id) REFERENCES ai_decisions(id)
);
```

**表3: market_snapshots (市场快照)**
```sql
CREATE TABLE market_snapshots (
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
    raw_data TEXT                  -- JSON 格式完整数据
);
```

**表4: account_snapshots (账户快照)**
```sql
CREATE TABLE account_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    total_value REAL,
    available_cash REAL,
    total_return_pct REAL,
    sharpe_ratio REAL,
    positions TEXT                 -- JSON 格式持仓详情
);
```

---

## 4. 非功能需求

### 4.1 性能要求
- 数据采集延迟: < 5 秒
- AI 决策响应: < 30 秒
- 订单执行延迟: < 2 秒

### 4.2 可靠性
- 系统崩溃自动重启
- 网络异常重试机制
- 关键错误钉钉/邮件告警

### 4.3 安全性
- API 密钥环境变量存储
- 交易权限最小化（仅限指定币种）
- 紧急停止开关（kill switch）

### 4.4 可观测性
- 实时日志输出
- 每日性能报告生成
- 数据库查询接口

---

## 5. 配置管理

### 5.1 环境变量 (.env)
```bash
# Hyperliquid API
HYPERLIQUID_API_KEY=xxx
HYPERLIQUID_SECRET_KEY=xxx
HYPERLIQUID_TESTNET=false

# Qwen API
QWEN_API_KEY=xxx
QWEN_MODEL=qwen3-max

# 交易配置
TRADING_INTERVAL_MINUTES=3
MAX_LEVERAGE=20
MIN_LEVERAGE=10
MAX_RISK_PER_TRADE_PCT=5

# 数据库
DATABASE_PATH=./data/trading.db

# 告警
ENABLE_ALERTS=false
ALERT_WEBHOOK_URL=xxx
```

### 5.2 交易对配置 (config.yaml)
```yaml
symbols:
  - BTC
  - ETH
  - SOL
  - BNB
  - XRP
  - DOGE

risk_management:
  max_position_size_pct: 30       # 单币种最大仓位 30%
  max_total_leverage: 3.0         # 总杠杆不超过 3 倍账户
  emergency_stop_loss_pct: -20    # 总亏损 20% 停止交易

technical_indicators:
  short_timeframe: "3m"
  long_timeframe: "4h"
  lookback_periods: 10
```

---

## 6. 开发计划

### Phase 1: 基础设施 (Week 1)
- [ ] 项目结构搭建
- [ ] 数据库初始化
- [ ] Hyperliquid SDK 集成测试
- [ ] Qwen API 连接测试

### Phase 2: 数据采集 (Week 1-2)
- [ ] 市场数据采集模块
- [ ] 技术指标计算
- [ ] Prompt 生成器
- [ ] 数据快照存储

### Phase 3: AI 决策 (Week 2)
- [ ] Qwen API 调用封装
- [ ] 响应解析器
- [ ] 决策验证逻辑

### Phase 4: MCP 集成 (Week 2-3)
- [ ] MCP Server 实现
- [ ] 交易工具定义
- [ ] hyperliquid-python-sdk 调用
- [ ] 错误处理和重试

### Phase 5: 系统集成 (Week 3)
- [ ] 定时调度器
- [ ] 完整流程测试（testnet）
- [ ] 性能优化

### Phase 6: 上线运行 (Week 4)
- [ ] 主网部署
- [ ] 监控和告警
- [ ] 数据分析和回测

---

## 7. 风险与限制

### 7.1 技术风险
- AI 决策质量不可控
- API 限流可能导致数据缺失
- 高杠杆可能导致快速亏损

### 7.2 市场风险
- 极端行情可能触发清算
- 滑点影响实际成交价格
- 资金费率可能侵蚀利润

### 7.3 缓解措施
- 从小资金开始测试（建议 $100-1000）
- 设置账户级止损
- 定期人工审查 AI 决策日志
- 保留手动干预能力

---

## 8. 成功指标

### 8.1 系统稳定性
- 连续运行时间: > 7 天无崩溃
- 数据采集成功率: > 99%
- 订单执行成功率: > 95%

### 8.2 交易性能
- 最大回撤: < 30%
- 夏普比率: > 0.5
- 胜率: > 40%

### 8.3 AI 能力验证
- AI 决策合理性（需人工评估）
- 是否能适应不同市场环境
- 风险控制有效性

---

## 9. 附录

### 9.1 参考文档
- Hyperliquid API: https://hyperliquid.gitbook.io/
- Qwen API: https://help.aliyun.com/zh/model-studio/
- MCP Protocol: https://modelcontextprotocol.io/

### 9.2 示例文件
- `ai_trading_user_prompt.md`: AI 输入模板
- `.env.example`: 环境变量示例
- `config.yaml.example`: 配置文件示例

# AI Crypto Trading System

基于 Qwen3-Max 大模型的加密货币自动交易系统，在 Hyperliquid 平台上执行交易策略。

## 🚀 快速开始

### 1. 环境配置

复制环境变量模板并填写你的 API 密钥：

```bash
cp .env.example .env
# 编辑 .env 文件，填写：
# - QWEN_API_KEY（必需）
# - HYPERLIQUID_API_KEY（可选，仅查看模式不需要）
# - HYPERLIQUID_SECRET_KEY（必选, 实际交易需要）
```

### 2. 安装依赖

```bash
uv sync
```

### 3. 运行系统

```bash
# 运行交易系统（每 3 分钟一次决策）
uv run python run.py

# 或直接运行
uv run python src/main.py
```

## 📁 项目结构

```
.
├── src/
│   ├── data_collector/      # 市场数据采集和技术指标计算
│   │   ├── collector.py     # 数据采集器
│   │   └── indicators.py    # 技术指标（EMA, MACD, RSI, ATR）
│   │
│   ├── ai_engine/           # AI 决策引擎
│   │   ├── engine.py        # Qwen API 调用和决策解析
│   │   └── prompt_generator.py  # Prompt 生成器
│   │
│   ├── mcp_server/          # MCP 交易执行层
│   │   └── server.py        # MCP Server 和交易执行
│   │
│   ├── database/            # 数据持久化
│   │   └── models.py        # SQLite 数据库模型
│   │
│   ├── utils/               # 工具模块
│   │   ├── config.py        # 配置管理
│   │   └── logger.py        # 日志系统
│   │
│   └── main.py              # 主程序入口
│
├── tests/                   # 测试文件
├── data/                    # 数据库文件
├── logs/                    # 日志文件
├── config.yaml              # 配置文件
├── PRD.md                   # 产品需求文档
└── run.py                   # 启动脚本
```

## ⚙️ 配置说明

### config.yaml

- `symbols`: 交易币种列表（BTC, ETH, SOL, BNB, XRP, DOGE）
- `interval_minutes`: 执行间隔（默认 3 分钟）
- `risk_management`: 风险控制参数
  - `max_leverage`: 最大杠杆（10-20x）
  - `max_risk_per_trade_pct`: 单笔最大风险 5%
- `indicators`: 技术指标参数

### .env

```bash
# Qwen API（必需）
QWEN_API_KEY=sk-xxx

# Hyperliquid API（可选）
HYPERLIQUID_API_KEY=your_wallet_address
HYPERLIQUIDeSECRET_KEY=your_secret_key
HYPERLIQUID_TESTNET=true  # 使用测试网
```

## 🔍 系统流程

1. **数据采集**：每 3 分钟从 Hyperliquid 获取市场数据
2. **指标计算**：计算 EMA、MACD、RSI、ATR 等技术指标
3. **Prompt 生成**：将数据格式化为 AI 可理解的 prompt
4. **AI 决策**：Qwen3-Max 分析数据并给出交易决策
5. **交易执行**：通过 MCP Server 执行交易（目前为模拟模式）
6. **数据记录**：将决策和交易记录存入 SQLite 数据库

## 📊 数据库表结构

- `ai_decisions`: AI 决策记录
- `trades`: 交易执行记录
- `market_snapshots`: 市场数据快照
- `account_snapshots`: 账户状态历史

## 🧪 测试

```bash
# 测试数据库
uv run python tests/test_database.py

# 测试 Hyperliquid 连接
uv run tests/test_hyperliquid.py

# 测试 Qwen API
uv run tests/test_qwen.py

# 测试各个模块
uv run python src/data_collector/indicators.py
uv run python src/data_collector/collector.py
uv run python src/ai_engine/prompt_generator.py
uv run python src/ai_engine/engine.py
```

## 📈 特性

✅ **已实现：**
- 多币种市场数据采集（6 个主流币种）
- 完整技术指标计算（EMA、MACD、RSI、ATR）
- AI 驱动的交易决策（Qwen3-Max）
- 结构化 Prompt 生成
- SQLite 数据持久化
- 风险管理参数
- 日志系统

⚠️ **待完善：**
- Hyperliquid Exchange 实际交易集成（当前为模拟）
- MCP Server 完整实现
- 止损/止盈订单管理
- 回测系统
- 性能指标计算（夏普比率等）
- Web 监控界面

## ⚡ 性能

- 单次迭代: ~10-30 秒（取决于网络和 AI 响应）
- 数据采集: ~2-5 秒
- AI 决策: ~3-10 秒
- 数据库写入: < 100ms

## 🔐 安全提示

1. **永远不要**提交 `.env` 文件到 git
2. **建议**先在 Hyperliquid 测试网测试
3. **小额**资金开始实盘测试
4. **定期**备份数据库文件
5. **监控**日志文件，及时发现异常

## 📝 许可

MIT License

---

**免责声明**: 本系统仅供学习研究使用。加密货币交易存在高风险，使用本系统造成的任何损失由使用者自行承担。

我想尝试用大模型交易 crypto, 来看看现在大模型的智能程度

交易平台我选择 hyperliquid, 大模型我选择使用 qwen3-max, model="qwen3-max"

我可以选择几个交易对来让大模型分析, 定时获取 hyperliquid 的信息
整理成 `ai_trading_user_prompt.md` 的样子, 作为 user content 发送给大模型, 最后大模型给出当前他的动作(buy, sell, hold, eth.)

这个动作要通过 mcp, 进而调用 hyperliquid-python-sdk 来提交交易, 我已经通过 `uv add hyperliquid-python-sdk` 安装了

大模型的输出和交易记录, 我希望能记录下来, 如果需要数据库的话, 不做限制, postpresql mysql mongodb 都行, 你来选择


如果你对我的表述理解的话, 你可以先写一个 prd 文档, 如果你觉得我说得不够清楚的话, 告诉我, 我再来补充

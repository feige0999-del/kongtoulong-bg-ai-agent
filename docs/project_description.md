# Project Description — 190 words

An autonomous trading agent for tokenized US stocks on Bitget, powered by AI supply chain analysis. 

**Problem:** Retail investors lack systematic tools to track the 14-segment AI industry chain. When a supply bottleneck emerges (e.g., chip equipment capacity constraints), the market takes weeks to price it in — our agent detects it in days.

**Strategy Loop:**
- **Perception:** Alpha Vantage + Bitget Agent Hub (bgc CLI) stream real-time prices for 63 AI stocks across 14 segments
- **Decision:** 3 parallel strategies (segment momentum, RSI mean reversion, capital flow tracking) generate signals; 144-parameter grid sweep optimized to 58.3% win rate via Monte Carlo (180K simulations)
- **Execution:** Signals route to Bitget's tokenized US stock market (NVDAON, AMDON, GOOGLON, etc.) through bgc CLI
- **Risk Management:** 2% take-profit, 6% stop-loss per position, max 1.5% portfolio risk per trade

**Bitget AI Modules Used:** Bitget Agent Hub (bgc CLI for real-time spot market data from 9 tokenized US assets), Bitget MCP Server (integration layer), Bitget Tokenized US Stock Products (NVDAONUSDT, QQQONUSDT, etc.).

---

# 项目描述（中文版 — 180字）

基于AI产业链分析的美股交易Agent。

**问题：** 散户缺乏系统的AI产业链分析工具，供应链瓶颈出现时散户往往后知后觉。

**策略循环：**
- 感知：Alpha Vantage + Bitget Agent Hub（bgc CLI）实时采集63只美股行情
- 决策：3种策略并行（环节动量/均值回归/资金流），144组参数优化至58.3%胜率
- 执行：信号输出至Bitget代币化美股市场
- 风控：2%止盈/6%止损/单笔1.5%风险敞口

**使用的Bitget模块：** Bitget Agent Hub（bgc CLI实时行情）、Bitget MCP Server、Bitget代币化美股产品

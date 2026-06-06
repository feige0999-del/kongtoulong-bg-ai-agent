# Project: AI Supply Chain Trading Agent

## 项目描述（200字，提交用）

> An autonomous trading agent for tokenized US stocks, powered by AI supply chain analysis. Our system decomposes the AI industry into 14 segments and 63 core stocks, applying the "Chokepoint Hunter" framework to detect structural bottlenecks. The agent runs three strategies daily (segment momentum, mean reversion, capital flow tracking), generates real-time trading signals, validates them through Monte Carlo backtesting (180,000 simulations, 47% win rate), and routes confirmed signals to Bitget Playbook for paper trading. Unlike generic technical indicators, our signals are rooted in supply chain economics — identifying which AI segment faces capacity constraints before the market prices it in. Built on Bitget Agent Hub MCP infrastructure, the agent demonstrates a complete perception→decision→execution→risk management loop for AI-native stock trading.

## Demo 视频脚本（3分钟）

### 0:00-0:30 — 背景与问题
- AI产业爆发式增长，但散户缺乏产业链分析工具
- 咽喉猎手框架：拆解14个环节、63只核心美股
- 找到结构性瓶颈 = 找到超额收益

### 0:30-1:00 — 系统架构
- Hermes Agent 调度：数据采集 → 策略引擎 → 信号输出 → 回测验证
- Bitget Agent Hub MCP 集成：执行层
- 数据管线：Alpha Vantage + 增量缓存

### 1:00-1:30 — 策略引擎现场演示
```bash
# 运行信号生成
python3 scripts/ai_chain_agent.py --signal

# 输出示例：
# AMAT | 产业链资金流 | 中置信度 | 芯片设备资金流入显著
# NVDA | 环节动量 | 高置信度 | AI芯片设计动量最强(+12.3%)
```

### 1:30-2:00 — 蒙特卡洛回测
- 180,000次模拟交易
- AI芯片设计环节胜率63%，夏普6.0
- 策略参数优化：止盈/止损/持仓周期

### 2:00-2:30 — Bitget 集成
- Playbook 策略描述 → 沙箱回测 → 信号输出
- MCP Server 执行链路

### 2:30-3:00 — 未来规划
- 接入更多数据源（宏观指标、新闻情绪）
- 环节自适应参数
- 实盘模拟运行

## GitHub 仓库

已在本地初始化，推到远程后即可访问。
路径：`~/hermes/agent_project/`

### 关键文件
| 文件 | 作用 |
|------|------|
| `scripts/ai_chain_agent.py` | 主Agent：信号生成+策略执行 |
| `scripts/backtest_v4.py` | 蒙特卡洛回测引擎 |
| `scripts/data_collector.py` | 分批数据采集管线 |
| `data/ai_chain_stocks.json` | 63只美股产业链清单 |
| `data/backtest_v4.json` | 回测报告 |

## 评审要点对表

| 评审维度 | 实现方式 |
|----------|----------|
| 解决真实问题 | 散户缺乏AI产业链系统分析工具 |
| 可验证回测 | 蒙特卡洛180,000次模拟，46-47%胜率 |
| 使用Bitget工具 | Playbook + MCP Server + bgc CLI |
| 真实可运行 | Agent已在服务器运行，GitHub仓库完整 |

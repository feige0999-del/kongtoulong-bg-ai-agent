# AI产业链交易Agent — Bitget Hackathon S1 参赛项目

## 🚀 项目简介

**赛道：** 🟧 Stock AI Trading（美股AI交易）

一个基于 **AI产业链深度分析** 的美股交易 Agent。不同于传统的技术指标或简单动量策略，我们的 Agent 使用 **咽喉猎手框架**（Chokepoint Hunter）对 AI 全产业链进行供应链拆解，检测结构性瓶颈，生成交易信号，并通过 Bitget 平台执行。

### 核心理念

> 与其追涨杀跌，不如找到供应链上"卡脖子"的节点。

AI 产业链有 14 个环节、63 只核心美股。当某个环节出现结构性短缺（比如光刻机、HBM 内存、SiC 衬底），该环节的龙头股往往有超额收益。我们的 Agent 做的事：**每天扫描整个产业链 → 检测瓶颈信号 → 生成交易建议 → 回测验证 → 执行。**

---

## 🏗 架构

```
                    ┌─────────────────────────┐
                    │   Hermes Agent 调度层     │
                    │  (定时运行/信号触发/报告)  │
                    └──────────┬──────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
          ▼                    ▼                    ▼
┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐
│  数据采集层       │ │  分析引擎    │ │  策略执行层       │
│  ─────────       │ │  ─────────  │ │  ──────────      │
│ • Alpha Vantage  │ │ • 咽喉猎手   │ │ • Bitget Playbook│
│ • 产业链清单(63只)│ │ • 环节动量   │ │ • 回测验证       │
│ • 每日增量更新   │ │ • RSI均值回归│ │ • 模拟执行       │
│                  │ │ • 资金流追踪 │ │                  │
└──────────────────┘ └──────────────┘ └──────────────────┘
```

### 三大策略

| 策略 | 逻辑 | 数据依赖 |
|------|------|---------|
| **环节动量** | 每个产业链环节内选动量最强的 top 30%，持有5天 | 日线价格 |
| **RSI均值回归** | 咽喉股 RSI<30 时超卖买入，反弹5%或10天卖出 | 日线价格 |
| **产业链资金流** | 检测资金在上下游环节间的流动，跟随趋势 | 环节轮动数据 |

---

## 📦 目录结构

```
├── README.md                       # 本文档
├── scripts/
│   ├── ai_chain_agent.py          # 主Agent（信号生成+决策）
│   ├── ai_chain_backtest.py       # 回测引擎
│   ├── ai_chain_daily.py          # 每日选股+数据采集
│   ├── data_collector.py          # 分批数据采集
│   └── stock.sh                   # 股价查询脚本
├── data/
│   ├── ai_chain_stocks.json       # 产业链63只美股清单
│   └── backtest_report.json       # 回测报告
├── docs/
│   ├── strategy.md                # 策略详细说明
│   ├── setup.md                   # 环境搭建
│   └── hackathon_submission.md    # 比赛提交说明
└── config/
    └── cron.md                    # 定时任务配置
```

---

## 🚦 快速开始

```bash
# 1. 安装依赖
pip install --user yfinance  # 可选，用于更丰富的回测数据

# 2. 配置 Bitget API（用于交易执行）
export BITGET_API_KEY="your-key"
export BITGET_SECRET_KEY="your-secret"
export BITGET_PASSPHRASE="your-passphrase"

# 3. 运行完整流水线
python3 scripts/ai_chain_agent.py

# 4. 只查看当前信号
python3 scripts/ai_chain_agent.py --signal

# 5. 回测验证
python3 scripts/ai_chain_agent.py --backtest
```

---

## 📊 数据管线

数据采集分 **3 天** 完成（Alpha Vantage 免费版每天 25 次调用）：

```
Day 1: 芯片设计(5) + 存储器(3) + 芯片制造(3) + 芯片设备(10) + 材料(1) = 22只
Day 2: 封装(2) + EDA(3) + 服务器(3) + 数据中心(7) + 网络(8) = 23只  
Day 3: 电源(6) + 存储(3) + 硅光子(4) + 云平台(5) = 18只 + 更新Day1-2数据
```

通过 cron 定时任务自动运行：

```bash
# 每天10:00 采集
python3 scripts/data_collector.py
```

---

## 🧪 策略说明

### 环节动量策略
```
# 示例输出信号
NVDA (NVIDIA) | 环节动量 | 置信度:高 | AI芯片设计环节动量最强(+12.3%)
AMAT (Applied Materials) | 环节动量 | 置信度:中 | 芯片设备环节排名第2(+5.1%)
WOLF (Wolfspeed) | RSI均值回归 | 置信度:高 | RSI=28.3严重超卖，低吸机会
```

### RSI 均值回归策略
- **买入条件：** RSI < 30（超卖）
- **持有周期：** 最长10天
- **止盈：** +4%反弹
- **风控：** 单笔亏损不超过净值1.5%

---

## 🔧 与 Bitget 集成

本项目通过两种方式深度集成 Bitget：

### 🟢 Bitget Tokenized US Stock 实时行情

通过 **bgc CLI** 直接读取 Bitget 平台上 8 种代币化 AI 美股 + 3 种 AI 相关 ETF 的实时行情：

```bash
python3 scripts/bitget_integration.py
```

输出示例：
```
📡 Bitget 代币化美股实时行情
   AMD    $456.71   🔴 -9.63%  Vol: $125,697
   NVDA   $204.90   🔴 -4.57%  Vol: $404,059
   QQQ    $706.52   🔴 -3.69%
```

支持标的：NVDA, AMD, GOOGL, META, MSFT, AMZN, QQQ, SPY, IVV

### 🟢 Bitget Playbook（策略回测）

Playbook 描述交易想法 → AI 生成策略 → 回测（PnL/夏普/胜率）→ 沙箱执行

```bash
npx @bitget-ai/getagent-skill
```

### 🟢 Bitget Agent Hub（MCP Server）

一行命令接入 Claude Code / Cursor，调用 58 个 Bitget 交易 API：

```bash
claude mcp add -s user -- bitget -- npx -y bitget-mcp-server
```

---

## 🏆 比赛提交

- **赛道：** 🟧 Stock AI Trading
- **提交材料：** 
  - ✅ GitHub 仓库（本文档）
  - ✅ Demo 视频（docs/demo.md）
  - ✅ 项目描述
- **关键时间：** 6/25 截止

---

## 🔮 后续计划

- [ ] 接入更多数据源（宏观指标、新闻情绪）
- [ ] 加入机器学习模型预测超卖反转
- [ ] 支持多空双向策略
- [ ] 实盘模拟运行

---

*Built with ❤️ for Bitget AI Base Camp Hackathon S1*

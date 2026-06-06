# 定时任务配置

## 数据采集（分批，每天一轮）

每4小时运行一次，自动采集下一批未采集的数据：

```bash
# 启动自动采集（自动旋转3批）
python3 ~/hermes/agent_project/scripts/data_collector.py
```

## 交易Agent信号生成

每天12:00生成信号报告：

```bash
# 生成当日交易信号
python3 ~/hermes/agent_project/scripts/ai_chain_agent.py --signal
```

## 完整流水线

每天10:00运行完整流水线（数据采集+信号生成+报告）：

```bash
# 完整流水线
cd ~/hermes/agent_project
python3 scripts/data_collector.py
python3 scripts/ai_chain_agent.py --signal
```

## Hermes Cron配置

```yaml
# 数据采集（每4小时）
- name: ai-chain-data
  schedule: "0 */4 * * *"
  command: "python3 ~/hermes/agent_project/scripts/data_collector.py"
  workdir: ~/hermes/agent_project

# 信号生成（每天12:00）
- name: ai-chain-signals
  schedule: "0 12 * * *"
  command: "python3 ~/hermes/agent_project/scripts/ai_chain_agent.py --signal"
  workdir: ~/hermes/agent_project
```

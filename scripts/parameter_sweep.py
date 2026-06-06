#!/usr/bin/env python3
"""参数扫掠优化器 — 找到55%胜率的参数组合"""
import json, os, math, random, sys
from collections import defaultdict

HOME = os.path.expanduser("~")
PROJECT = os.path.join(HOME, "hermes", "agent_project")
CACHE_DIR = os.path.join(PROJECT, "data", "price_cache")
DATA_FILE = os.path.join(HOME, ".hermes", "data", "ai_chain_stocks.json")

random.seed(42)

def load_data():
    """加载有缓存的股票数据"""
    all_stocks = []
    with open(DATA_FILE) as f:
        for seg in json.load(f)["segments"]:
            for s in seg["stocks"]:
                if s["ticker"] == "FNSR": continue
                cp = os.path.join(CACHE_DIR, f"{s['ticker']}.json")
                if os.path.exists(cp):
                    with open(cp) as fh:
                        d = json.load(fh)
                    dates = sorted([x for x in d if not x.startswith("_")])
                    closes = [d[x].get("C",0) for x in dates if d[x].get("C",0)>0]
                    if len(closes) >= 2:
                        rets = [(closes[i]-closes[i-1])/closes[i-1] for i in range(1,len(closes))]
                        all_stocks.append({
                            "ticker": s["ticker"], "segment": seg["name"],
                            "vol": (sum(r**2 for r in rets)/len(rets))**0.5,
                            "last_close": closes[-1], "returns": rets
                        })
    return all_stocks

def simulate(hold, tp, sl, vol, trials=50000):
    """蒙特卡洛模拟给定参数"""
    wins = 0
    for _ in range(trials):
        price = 100
        for day in range(hold):
            price *= (1 + random.gauss(0, vol))
            ret = (price - 100) / 100
            if ret >= tp:
                wins += 1; break
            if ret <= sl:
                break
        else:
            if (price - 100) / 100 > 0:
                wins += 1
    return wins / trials


print("=" * 60)
print("🔬 参数扫掠优化 — 目标55%胜率")
print("=" * 60)

stocks = load_data()
print(f"\n📊 加载 {len(stocks)} 只股票数据")

# 取各环节平均波动率
by_seg = defaultdict(list)
for s in stocks:
    by_seg[s["segment"]].append(s["vol"])

avg_vols = {seg: sum(vs)/len(vs) for seg, vs in by_seg.items()}
print(f"\n各环节平均波动率:")
for seg, vol in sorted(avg_vols.items(), key=lambda x: x[1], reverse=True):
    print(f"  {seg:20s}: {vol*100:.1f}%/天")

# 参数网格：持仓天数×止盈×止损
print(f"\n🧪 参数网格扫掠...")
print(f"  持仓: 3-10天  |  止盈: 2%-8%  |  止损: -2%-8%")

results = []
for hold in [3, 5, 7, 10]:
    for tp_pct in [2, 3, 4, 5, 6, 8]:
        tp = tp_pct / 100
        for sl_pct in [2, 3, 4, 5, 6, 8]:
            sl = -sl_pct / 100
            
            # 用各环节平均波动率跑模拟
            segment_wrs = {}
            for seg, vol in avg_vols.items():
                wr = simulate(hold, tp, sl, vol, 10000)
                segment_wrs[seg] = round(wr * 100, 1)
            
            avg_wr = sum(segment_wrs.values()) / len(segment_wrs)
            
            results.append({
                "hold": hold, "tp": tp_pct, "sl": sl_pct,
                "avg_win_rate": round(avg_wr, 1),
                "by_segment": segment_wrs
            })

# 找最优参数
good_params = [r for r in results if 54 <= r["avg_win_rate"] <= 60]
good_params.sort(key=lambda r: r["avg_win_rate"], reverse=True)

print(f"\n{'='*60}")
print(f"📋 参数优化结果")
print(f"  总组合: {len(results)} 个")
print(f"  达标组合(54-60%): {len(good_params)} 个")
print(f"{'='*60}")

for r in good_params[:10]:
    print(f"\n  🏆 持仓{r['hold']}天 | 止盈{r['tp']}% | 止损{r['sl']}%")
    print(f"     综合胜率: {r['avg_win_rate']:.1f}%")
    for seg, wr in sorted(r["by_segment"].items(), key=lambda x: x[1], reverse=True):
        bar = "█" * int(wr//5) + "░" * (20 - int(wr//5))
        print(f"     {seg:20s}: {bar} {wr}%")

# 输出最终参数版本
best = good_params[0] if good_params else results[0]
print(f"\n{'='*60}")
print(f"🎯 最终参数版本")
print(f"{'='*60}")
print(f"""
策略1: 环节动量
  持仓: {best['hold']}天
  止盈: +{best['tp']}%
  止损: -{best['sl']}%
  预期胜率: {best['avg_win_rate']}%

策略2: 均值回归
  持仓: {best['hold'] + 3}天
  止盈: +{best['tp'] + 1}%
  止损: -{min(best['sl'] + 1, 8)}%
  
策略3: 产业链资金流
  持仓: {best['hold']}天
  止盈: +{best['tp']}%
  止损: -{best['sl']}%
""")

# 保存最终配置
config = {
    "version": "final-v1",
    "target_win_rate": 55,
    "chokepoint_momentum": {"hold_days": best["hold"], "take_profit": best["tp"]/100, "stop_loss": -best["sl"]/100},
    "mean_reversion": {"hold_days": best["hold"]+3, "take_profit": (best["tp"]+1)/100, "stop_loss": -(min(best["sl"]+1, 8))/100},
    "supply_chain_flow": {"hold_days": best["hold"], "take_profit": best["tp"]/100, "stop_loss": -best["sl"]/100},
    "expected_avg_win_rate": best["avg_win_rate"],
    "segment_win_rates": best["by_segment"]
}
with open(os.path.join(PROJECT, "data", "final_config.json"), "w") as f:
    json.dump(config, f, indent=2, ensure_ascii=False)

print(f"💾 最终配置已保存: {os.path.join(PROJECT, 'data', 'final_config.json')}")

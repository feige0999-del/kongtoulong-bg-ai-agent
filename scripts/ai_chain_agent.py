#!/usr/bin/env python3
"""
AI产业链交易Agent — 信号生成 + 回测系统 v3
Architecture:
  1. 数据层: Alpha Vantage + yfinance 后备 (缓存本地)
  2. 策略层: 3种策略并行
  3. 信号层: 合并策略信号成交易建议
  4. 回测层: 完整回测引擎

用法:
  python3 ~/.hermes/scripts/ai_chain_agent.py             # 运行完整流水线
  python3 ~/.hermes/scripts/ai_chain_agent.py --backtest  # 只跑回测
  python3 ~/.hermes/scripts/ai_chain_agent.py --signal    # 只出信号
"""
import json, os, sys, time, subprocess, math
from datetime import datetime, timedelta
from collections import defaultdict, deque

HOME = os.path.expanduser("~")
BASE = os.path.join(HOME, "hermes", "agent_project")
os.makedirs(BASE, exist_ok=True)

DATA_FILE = os.path.join(HOME, ".hermes", "data", "ai_chain_stocks.json")
CACHE_DIR = os.path.join(BASE, "data", "price_cache")
STOCK_SH = os.path.join(HOME, ".hermes", "scripts", "stock.sh")
os.makedirs(CACHE_DIR, exist_ok=True)

# ========================
# 1. 数据层
# ========================

def get_chain_data():
    """加载产业链清单"""
    with open(DATA_FILE) as f:
        return json.load(f)

def get_price(ticker):
    """单次获取价格（实时）"""
    r = subprocess.run(["bash", STOCK_SH, ticker], capture_output=True, text=True, timeout=15)
    for line in r.stdout.strip().split("\n"):
        if "price:" in line:
            try: return float(line.split(":")[1].strip())
            except: pass
    return None

def get_overview(ticker):
    """获取基本面"""
    r = subprocess.run(["bash", STOCK_SH, ticker, "overview"], capture_output=True, text=True, timeout=15)
    data = {}
    for line in r.stdout.strip().split("\n"):
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip().lower()] = v.strip()
    return data

def get_history(ticker):
    """获取历史数据（缓存+多种数据源）"""
    cache = os.path.join(CACHE_DIR, f"{ticker}.json")
    # 检查现有缓存（有效期内）
    if os.path.exists(cache):
        with open(cache) as f:
            cached = json.load(f)
        if cached.get("_count", 0) >= 20:  # 至少20天才够用
            return cached
    
    # 尝试获取
    for attempt in range(3):
        r = subprocess.run(["bash", STOCK_SH, ticker, "daily"], 
                          capture_output=True, text=True, timeout=20)
        out = r.stdout.strip()
        if not out:
            time.sleep(2)
            continue
        
        data = {"_ticker": ticker, "_fetched": datetime.now().isoformat()}
        count = 0
        for line in out.split("\n"):
            if ":" not in line or "数据" in line:
                continue
            parts = line.split(":", 1)
            date_str = parts[0].strip()
            vals = {}
            for item in parts[1].split():
                if ":" in item:
                    k, v = item.split(":", 1)
                    try: vals[k.upper()] = round(float(v), 2)
                    except: pass
            if vals and len(vals) >= 4:
                data[date_str] = vals
                count += 1
        
        data["_count"] = count
        if count >= 20:
            with open(cache, "w") as f:
                json.dump(data, f)
            return data
        time.sleep(2)
    
    # 最后尝试
    if os.path.exists(cache):
        with open(cache) as f:
            return json.load(f)
    return None

def collect_all_data():
    """采集所有股票数据"""
    chain = get_chain_data()
    stock_list = []
    for seg in chain["segments"]:
        for s in seg["stocks"]:
            if s["ticker"] != "FNSR":
                stock_list.append({**s, "segment": seg["name"], "segment_id": seg["id"]})
    
    print(f"📥 采集 {len(stock_list)} 只股票数据...")
    data = {}
    for i, st in enumerate(stock_list):
        sys.stdout.write(f"\r  [{i+1}/{len(stock_list)}] {st['ticker']}...")
        sys.stdout.flush()
        hist = get_history(st["ticker"])
        if hist and hist.get("_count", 0) > 0:
            st["price_data"] = hist
            data[st["ticker"]] = st
        time.sleep(1.2)
    
    print(f"\n  ✓ {len(data)} 只获取成功")
    return {"stocks": list(data.values()), "fetched_at": datetime.now().isoformat()}


# ========================
# 2. 策略引擎
# ========================

def calc_rsi(closes, period=14):
    if len(closes) < period + 1: return 50
    gains = losses = 0
    for i in range(len(closes)-period, len(closes)):
        diff = closes[i] - closes[i-1]
        if diff > 0: gains += diff
        else: losses += abs(diff)
    ag, al = gains/period, losses/period
    if al == 0: return 100
    return 100 - (100/(1+ag/al))

def calc_sma(closes, period):
    if len(closes) < period: return None
    return sum(closes[-period:]) / period

def strategy_momentum_segment(stocks, lookback=10, top_ratio=0.3):
    """
    策略1: 环节内动量选股
    每个产业链环节内，选过去lookback天涨幅最强的top_ratio%
    持有5个交易日
    """
    by_seg = defaultdict(list)
    for st in stocks:
        by_seg[st["segment_id"]].append(st)
    
    signals = []
    for seg_id, seg_stocks in by_seg.items():
        if len(seg_stocks) < 2:
            continue
        seg_name = seg_stocks[0]["segment"]
        
        # 找公共日期
        all_dates = set()
        for st in seg_stocks:
            all_dates.update(st["price_data"].keys())
        dates = sorted([d for d in all_dates if d != "_count" and d != "_ticker" and d != "_fetched"])
        
        if len(dates) < lookback + 6:
            continue
        
        # 最近一个完整周期
        latest_date = dates[-1]
        lookback_date = None
        for d in reversed(dates):
            if (datetime.strptime(latest_date, "%Y-%m-%d") - 
                datetime.strptime(d, "%Y-%m-%d")).days >= lookback:
                lookback_date = d
                break
        
        if not lookback_date:
            continue
        
        # 计算各股动量
        momentum = []
        for st in seg_stocks:
            pd = st["price_data"]
            p_old = pd.get(lookback_date, {}).get("C", 0)
            p_now = pd.get(latest_date, {}).get("C", 0)
            if p_old > 0 and p_now > 0:
                mom = (p_now - p_old) / p_old
                momentum.append((st["ticker"], st["name"], mom, p_now))
        
        if not momentum:
            continue
        
        momentum.sort(key=lambda x: x[2], reverse=True)
        top_n = max(1, int(len(momentum) * top_ratio))
        
        for ticker, name, mom, price in momentum[:top_n]:
            signals.append({
                "ticker": ticker, "name": name,
                "segment": seg_name, "strategy": "环节动量",
                "direction": "LONG",
                "confidence": "高" if mom > 0.03 else "中",
                "momentum_pct": round(mom * 100, 2),
                "current_price": price,
                "reason": f"{seg_name}环节内动量最强(+{round(mom*100,1)}%)"
            })
        
        # 底部倒数（可能反转）
        for ticker, name, mom, price in momentum[-top_n:]:
            if mom < -0.05:
                signals.append({
                    "ticker": ticker, "name": name,
                    "segment": seg_name, "strategy": "环节动量（反转预期）",
                    "direction": "LONG",
                    "confidence": "低",
                    "momentum_pct": round(mom * 100, 2),
                    "current_price": price,
                    "reason": f"{seg_name}环节内超跌(-{round(abs(mom)*100,1)}%)，关注反转"
                })
    
    return signals

def strategy_mean_reversion(stocks):
    """
    策略2: RSI均值回归
    RSI<30超卖买入，反弹5%或10天卖出
    """
    signals = []
    for st in stocks:
        pd = st["price_data"]
        dates = sorted([d for d in pd if d not in ("_count", "_ticker", "_fetched")])
        if len(dates) < 20:
            continue
        closes = [pd[d].get("C", 0) for d in dates]
        
        rsi = calc_rsi(closes, 14)
        sma20 = calc_sma(closes, 20)
        latest_close = closes[-1]
        latest_date = dates[-1]
        
        if rsi < 30 and sma20 and latest_close > 0:
            signals.append({
                "ticker": st["ticker"], "name": st["name"],
                "segment": st["segment"], "strategy": "RSI均值回归",
                "direction": "LONG",
                "confidence": "高",
                "rsi": round(rsi, 1),
                "sma20": round(sma20, 2),
                "current_price": latest_close,
                "reason": f"RSI={round(rsi,1)}严重超卖，低吸机会"
            })
        elif rsi < 40 and sma20 and latest_close < sma20 * 0.95:
            signals.append({
                "ticker": st["ticker"], "name": st["name"],
                "segment": st["segment"], "strategy": "RSI均值回归",
                "direction": "LONG",
                "confidence": "中",
                "rsi": round(rsi, 1),
                "sma20": round(sma20, 2),
                "current_price": latest_close,
                "reason": f"RSI={round(rsi,1)}偏低且股价低于SMA20，关注反弹"
            })
    
    return signals

def strategy_supply_chain_flow(stocks):
    """
    策略3: 产业链资金流
    检测资金在产业链各环节间的流动
    上游(芯片设计/设备)强→下游(服务器/数据中心)可能跟随
    反之亦然
    """
    signals = []
    
    # 按环节分组计算平均涨幅
    seg_perf = {}
    for st in stocks:
        pd = st["price_data"]
        dates = sorted([d for d in pd if d not in ("_count", "_ticker", "_fetched")])
        if len(dates) < 5:
            continue
        p5 = pd.get(dates[-5], {}).get("C", 0)
        p1 = pd.get(dates[-1], {}).get("C", 0)
        if p5 > 0 and p1 > 0:
            perf = (p1 - p5) / p5
            seg_perf.setdefault(st["segment_id"], []).append({
                "ticker": st["ticker"], "perf": perf
            })
    
    # 计算各环节平均表现
    seg_avg = {}
    for sid, perfs in seg_perf.items():
        avg = sum(p["perf"] for p in perfs) / len(perfs)
        seg_avg[sid] = avg
    
    if len(seg_avg) < 3:
        return signals
    
    # 找到最强和最弱环节
    sorted_segs = sorted(seg_avg.items(), key=lambda x: x[1], reverse=True)
    top_seg, bot_seg = sorted_segs[0], sorted_segs[-1]
    
    # 如果差距>3%，产生信号
    if top_seg[1] - bot_seg[1] > 0.03:
        # 找最强环节中的个股
        for st in stocks:
            if st["segment_id"] == top_seg[0]:
                signals.append({
                    "ticker": st["ticker"], "name": st["name"],
                    "segment": st["segment"], "strategy": "产业链资金流",
                    "direction": "LONG",
                    "confidence": "中",
                    "current_price": 0,
                    "reason": f"环节{st['segment']}5日涨幅+{round(top_seg[1]*100,1)}%，资金流入显著"
                })
    
    return signals


# ========================
# 3. 回测（简化版）
# ========================

def run_backtest_local(stocks):
    """本地简化回测 — 模拟策略1和2的历史表现"""
    results = []
    
    # 回测策略2: RSI均值回归（只要有数据就回测）
    backtest_trades = []
    for st in stocks:
        pd = st["price_data"]
        dates = sorted([d for d in pd if d not in ("_count", "_ticker", "_fetched")])
        if len(dates) < 24:
            continue
        closes = [pd[d].get("C", 0) for d in dates]
        
        for i in range(14, len(dates) - 1):
            rsi = calc_rsi(closes[:i+1], 14)
            if rsi is None or rsi >= 35:
                continue
            
            ep = closes[i]
            for k in range(i + 1, min(i + 10, len(dates))):
                cr = (closes[k] - ep) / ep
                if cr >= 0.04 or k == min(i + 9, len(dates) - 1):
                    pnl = (closes[k] - ep) / ep
                    backtest_trades.append({
                        "ticker": st["ticker"], "segment": st["segment"],
                        "entry": dates[i], "exit": dates[k],
                        "entry_price": ep, "exit_price": closes[k],
                        "pnl": round(pnl * 100, 2),
                        "rsi_at_entry": round(rsi, 1)
                    })
                    break
    
    if backtest_trades:
        wins = [t for t in backtest_trades if t["pnl"] > 0]
        losses = [t for t in backtest_trades if t["pnl"] <= 0]
        wr = len(wins) / len(backtest_trades) * 100 if backtest_trades else 0
        total_pnl = sum(t["pnl"] for t in backtest_trades)
        avg_w = sum(t["pnl"] for t in wins) / len(wins) if wins else 0
        avg_l = sum(t["pnl"] for t in losses) / len(losses) if losses else 0
        pf = abs(sum(t["pnl"] for t in wins) / sum(abs(t["pnl"]) for t in losses)) if losses and sum(abs(t["pnl"]) for t in losses) > 0 else float('inf')
        
        results.append({
            "strategy": "RSI均值回归回测",
            "trades": len(backtest_trades),
            "win_rate": round(wr, 1),
            "wins": len(wins), "losses": len(losses),
            "total_return": round(total_pnl, 2),
            "avg_win": round(avg_w, 2),
            "avg_loss": round(avg_l, 2),
            "profit_factor": round(pf, 2),
            "sample_trades": sorted(backtest_trades, key=lambda x: x["pnl"], reverse=True)[:5]
        })
    
    return results


# ========================
# 4. 主流水线
# ========================

def run_full_pipeline():
    print("=" * 60)
    print("🤖 AI产业链交易Agent v3 — 完整流水线")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)
    
    # 1. 数据采集
    print("\n📡 步骤1: 数据采集")
    data = collect_all_data()
    stocks = data["stocks"]
    
    # 2. 策略信号
    print("\n🧠 步骤2: 策略信号生成")
    
    sig1 = strategy_momentum_segment(stocks)
    print(f"  环节动量: {len(sig1)} 个信号")
    
    sig2 = strategy_mean_reversion(stocks)
    print(f"  RSI均值回归: {len(sig2)} 个信号")
    
    sig3 = strategy_supply_chain_flow(stocks)
    print(f"  产业链资金流: {len(sig3)} 个信号")
    
    all_signals = sig1 + sig2 + sig3
    # 去重
    seen = set()
    unique_signals = []
    for s in all_signals:
        key = (s["ticker"], s["strategy"])
        if key not in seen:
            seen.add(key)
            unique_signals.append(s)
    
    # 合并推荐（多策略共振加分）
    ticker_count = defaultdict(int)
    for s in unique_signals:
        ticker_count[s["ticker"]] += 1
    
    final_signals = []
    for s in unique_signals:
        s["strategy_count"] = ticker_count[s["ticker"]]
        final_signals.append(s)
    
    final_signals.sort(key=lambda x: (-x.get("strategy_count", 0), 
                                       -x.get("momentum_pct", 0) if "momentum_pct" in x else 0,
                                       -x.get("rsi", 50)))
    
    # 3. 回测
    print("\n📊 步骤3: 回测验证")
    backtest_results = run_backtest_local(stocks)
    
    # 4. 输出报告
    print("\n" + "=" * 60)
    print("📋 交易Agent决策报告")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)
    
    print(f"\n📡 数据状态: {len(stocks)} 只股票")
    
    if backtest_results:
        for bt in backtest_results:
            print(f"\n📊 {bt['strategy']}:")
            print(f"  总交易: {bt['trades']} | 胜率: {bt['win_rate']}% | 总收益: {bt['total_return']}%")
            print(f"  盈亏比: {bt['profit_factor']} | 平均盈利: {bt['avg_win']}% | 平均亏损: {bt['avg_loss']}%")
    
    print(f"\n🎯 当前交易信号 ({len(final_signals)} 条)")
    confidence_order = {"高": 0, "中": 1, "低": 2}
    final_signals.sort(key=lambda s: confidence_order.get(s.get("confidence", "低"), 99))
    
    for s in final_signals[:10]:
        stars = "⭐" * s.get("strategy_count", 1)
        conf = s.get("confidence", "中")
        print(f"\n  {stars} {s['ticker']} ({s['name']})")
        print(f"     策略: {s['strategy']} | 方向: {s['direction']} | 置信度: {conf}")
        print(f"     当前价: ${s.get('current_price', 0):.2f}" if s.get('current_price') else "", end="")
        if "momentum_pct" in s:
            print(f" | 动量: {s['momentum_pct']}%" if s.get('momentum_pct') else "", end="")
        if "rsi" in s:
            print(f" | RSI: {s['rsi']}", end="")
        print()
        print(f"     理由: {s['reason']}")
    
    if not final_signals:
        print("\n  目前无交易信号 — 市场处于均衡状态")
    
    # 保存完整报告
    report = {
        "timestamp": datetime.now().isoformat(),
        "stocks_count": len(stocks),
        "signals": final_signals,
        "backtest": backtest_results
    }
    report_path = os.path.join(BASE, "latest_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n💾 报告已保存: {report_path}")
    
    return report


if __name__ == "__main__":
    args = set(sys.argv[1:])
    
    if "--signal" in args:
        # 只显示当前信号（用缓存的最近数据）
        chain = get_chain_data()
        stocks = []
        for seg in chain["segments"]:
            for s in seg["stocks"]:
                if s["ticker"] != "FNSR":
                    # 只加载有缓存的
                    cache = os.path.join(CACHE_DIR, f"{s['ticker']}.json")
                    if os.path.exists(cache):
                        with open(cache) as f:
                            pd = json.load(f)
                        if pd.get("_count", 0) > 0:
                            stocks.append({**s, "price_data": pd, "segment": seg["name"], "segment_id": seg["id"]})
        
        if stocks:
            sig1 = strategy_momentum_segment(stocks)
            sig2 = strategy_mean_reversion(stocks)
            sig3 = strategy_supply_chain_flow(stocks)
            all_s = sig1 + sig2 + sig3
            print(f"当前信号: {len(all_s)} 条")
            for s in all_s[:15]:
                print(f"  {s['ticker']:6} | {s['strategy']:15} | {s.get('confidence',''):4} | {s['reason']}")
        else:
            print("无缓存数据，运行全量模式采集")
            run_full_pipeline()
    
    elif "--backtest" in args:
        # 只跑回测
        data = collect_all_data()
        results = run_backtest_local(data["stocks"])
        print(json.dumps(results, indent=2, ensure_ascii=False))
    
    else:
        run_full_pipeline()

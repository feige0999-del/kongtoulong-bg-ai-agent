#!/usr/bin/env python3
"""
数据采集器 — 分批采集62只美股历史日线数据
Alpha Vantage 免费版限制：25次/天，5次/分钟
分3批采集，每批间隔1.2秒
"""
import json, os, sys, time, subprocess
from datetime import datetime

HOME = os.path.expanduser("~")
PROJECT = os.path.join(HOME, "hermes", "agent_project")
DATA_FILE = os.path.join(HOME, ".hermes", "data", "ai_chain_stocks.json")
CACHE_DIR = os.path.join(PROJECT, "data", "price_cache")
STOCK_SH = os.path.join(HOME, ".hermes", "scripts", "stock.sh")
PROGRESS_FILE = os.path.join(PROJECT, "data", "collection_progress.json")
os.makedirs(CACHE_DIR, exist_ok=True)

BATCHES = {
    1: "芯片设计,存储器,芯片制造,芯片设备,芯片材料",
    2: "先进封装,EDA,服务器,数据中心,网络互联",
    3: "电源管理,存储软件,硅光子,云平台"
}

def get_stock_list():
    with open(DATA_FILE) as f:
        data = json.load(f)
    stocks = []
    for seg in data["segments"]:
        for s in seg["stocks"]:
            if s["ticker"] != "FNSR":
                stocks.append({**s, "segment": seg["name"], "segment_id": seg["id"]})
    return stocks

def get_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    return {"batch": 0, "total_fetched": 0, "last_run": None, "fetched_tickers": []}

def save_progress(p):
    with open(PROGRESS_FILE, "w") as f:
        json.dump(p, f, indent=2, ensure_ascii=False)

def fetch_one(ticker):
    """获取单只股票数据并缓存"""
    cache = os.path.join(CACHE_DIR, f"{ticker}.json")
    
    # 如果已有足够数据，跳过
    if os.path.exists(cache):
        with open(cache) as f:
            d = json.load(f)
        if d.get("_count", 0) >= 20:
            return True, f"{d['_count']}天(缓存)"
    
    # 获取新数据
    for attempt in range(2):
        r = subprocess.run(["bash", STOCK_SH, ticker, "daily"],
                          capture_output=True, text=True, timeout=20)
        out = r.stdout.strip()
        if not out:
            time.sleep(3)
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
        
        with open(cache, "w") as f:
            json.dump(data, f)
        
        if count >= 5:
            return True, f"{count}天"
        time.sleep(3)
    
    return False, "失败"

def run_batch(batch_num):
    """运行指定批次"""
    progress = get_progress()
    all_stocks = get_stock_list()
    
    # 计算该批次要采集的股票
    if batch_num == 1:
        batch_segs = ["chip_design", "memory", "foundry", "chip_equip", "chip_material"]
    elif batch_num == 2:
        batch_segs = ["advanced_packaging", "eda_ip", "server_hpc", "data_center_infra", "networking_optics"]
    elif batch_num == 3:
        batch_segs = ["power_thermal", "hpc_storage", "silicon_photonics", "ai_cloud_platform"]
    else:
        batch_segs = []
    
    # 从分段中过滤出还没采集的股票
    to_fetch = []
    for st in all_stocks:
        if st["segment_id"] in batch_segs:
            cache = os.path.join(CACHE_DIR, f"{st['ticker']}.json")
            cached_ok = False
            if os.path.exists(cache):
                with open(cache) as f:
                    d = json.load(f)
                if d.get("_count", 0) >= 10:
                    cached_ok = True
            to_fetch.append((st, cached_ok))
    
    already_have = sum(1 for _, ok in to_fetch if ok)
    total = len(to_fetch)
    
    print(f"📦 批次{batch_num}: {total}只（{already_have}只已有缓存）")
    
    results = {"success": 0, "failed": 0, "cached": already_have, "tickers": []}
    
    for i, (st, cached_ok) in enumerate(to_fetch):
        ticker = st["ticker"]
        if cached_ok:
            results["cached"] += 1
            print(f"  [{i+1}/{total}] {ticker} — 已有缓存，跳过")
            continue
        
        print(f"  [{i+1}/{total}] {ticker} ({st['name']})...", end=" ", flush=True)
        ok, msg = fetch_one(ticker)
        if ok:
            results["success"] += 1
            results["tickers"].append(ticker)
            print(f"✓ {msg}")
        else:
            results["failed"] += 1
            print(f"✗ {msg}")
        
        time.sleep(1.2)  # 限流控制
    
    # 更新进度
    progress["batch"] = batch_num
    progress["total_fetched"] += results["success"] + results["cached"]
    progress["last_run"] = datetime.now().isoformat()
    progress["fetched_tickers"] = list(set(progress.get("fetched_tickers", []) + results["tickers"]))
    save_progress(progress)
    
    return results

def status():
    """查看采集状态"""
    progress = get_progress()
    cache_dir = CACHE_DIR
    if os.path.exists(cache_dir):
        files = os.listdir(cache_dir)
    else:
        files = []
    
    total_days = 0
    good_cache = 0
    for f in files:
        if f.endswith(".json"):
            with open(os.path.join(cache_dir, f)) as fh:
                d = json.load(fh)
                days = d.get("_count", 0)
                total_days += days
                if days >= 20:
                    good_cache += 1
    
    all_stocks = get_stock_list()
    
    print(f"📊 数据采集状态")
    print(f"  总股票: {len(all_stocks)}只")
    print(f"  已缓存: {len(files)}只 ({good_cache}只有20天以上数据)")
    print(f"  平均天数: {total_days/max(len(files),1):.0f}")
    print(f"  当前批次: {progress['batch']}")
    print(f"  上次运行: {progress['last_run'] or '从未'}")
    
    # 按环节显示
    seg_counts = {}
    for st in all_stocks:
        cached = f"{st['ticker']}.json" in files
        sid = st["segment_id"]
        seg_counts.setdefault(sid, {"total": 0, "cached": 0, "name": st["segment"]})
        seg_counts[sid]["total"] += 1
        if cached:
            seg_counts[sid]["cached"] += 1
    
    print(f"\n  按环节:")
    for sid, info in seg_counts.items():
        bar = "█" * info["cached"] + "░" * (info["total"] - info["cached"])
        print(f"    {info['name']:20s}: {bar} {info['cached']}/{info['total']}")


if __name__ == "__main__":
    args = sys.argv[1:]
    
    if "--status" in args or "-s" in args:
        status()
    elif "--batch" in args:
        idx = args[args.index("--batch") + 1]
        run_batch(int(idx))
    elif "--all" in args:
        for b in [1, 2, 3]:
            run_batch(b)
    else:
        # 自动运行下一批
        progress = get_progress()
        next_batch = (progress["batch"] % 3) + 1
        run_batch(next_batch)

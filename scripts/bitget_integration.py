#!/usr/bin/env python3
"""
Bitget Tokenized US Stock 数据集成
通过 bgc CLI 获取 Bitget 平台上代币化美股的实时行情
"""
import json, subprocess, os, sys

HOME = os.path.expanduser("~")
PROJECT = os.path.join(HOME, "hermes", "agent_project")

# Bitget tokenized US stock symbols that match our AI industry chain
AVAILABLE_STOCKS = {
    "NVDA": "NVDAONUSDT",
    "AMD": "AMDONUSDT", 
    "GOOGL": "GOOGLONUSDT",
    "META": "METAONUSDT",
    "MSFT": "MSFTONUSDT",
    "AMZN": "AMZNONUSDT",
}

# Key AI-related ETFs on Bitget
AVAILABLE_ETFS = {
    "QQQ": "QQQONUSDT",   # Nasdaq-100
    "SPY": "SPYONUSDT",   # S&P 500
    "IVV": "IVVONUSDT",   # S&P 500 (iShares)
}

def get_bitget_price(symbol):
    """通过 bgc CLI 获取 Bitget 代币化美股实时行情"""
    try:
        result = subprocess.run(
            ["npx", "-y", "bgc", "spot", "spot_get_ticker", "--symbol", symbol],
            capture_output=True, text=True, timeout=15
        )
        data = json.loads(result.stdout)
        items = data.get("data", [])
        if not items:
            return None
        item = items[0] if isinstance(items, list) else items
        return {
            "symbol": item.get("symbol"),
            "last_price": float(item.get("lastPr", 0)),
            "open": float(item.get("open", 0)),
            "high_24h": float(item.get("high24h", 0)),
            "low_24h": float(item.get("low24h", 0)),
            "change_24h_pct": round(float(item.get("change24h", 0)) * 100, 2),
            "volume_usdt": float(item.get("usdtVolume", 0)),
            "bid": float(item.get("bidPr", 0)),
            "ask": float(item.get("askPr", 0)),
            "timestamp": data.get("requestTime", "")
        }
    except Exception as e:
        return None


def get_all_prices():
    """获取所有可用 Bitget 代币化美股行情"""
    results = {"stocks": {}, "etfs": {}, "fetched_at": None}
    
    for ticker, symbol in AVAILABLE_STOCKS.items():
        data = get_bitget_price(symbol)
        if data:
            results["stocks"][ticker] = data
            if not results["fetched_at"]:
                results["fetched_at"] = data["timestamp"]
    
    for ticker, symbol in AVAILABLE_ETFS.items():
        data = get_bitget_price(symbol)
        if data:
            results["etfs"][ticker] = data
    
    return results


def format_price_report(data):
    """格式化成可读报告"""
    if not data or (not data["stocks"] and not data["etfs"]):
        return "⚠️ 无法获取 Bitget 行情数据"
    
    lines = []
    lines.append(f"📡 Bitget 代币化美股实时行情")
    lines.append(f"   更新时间: {data.get('fetched_at', 'N/A')}")
    lines.append("")
    
    if data["stocks"]:
        lines.append("  【AI 产业链标的】")
        for ticker in sorted(data["stocks"].keys()):
            s = data["stocks"][ticker]
            chg = s["change_24h_pct"]
            arrow = "🟢" if chg >= 0 else "🔴"
            lines.append(f"    {ticker:6s} ${s['last_price']:<8.2f} {arrow} {chg:+.2f}%  Vol: ${s['volume_usdt']:,.0f}")
    
    if data["etfs"]:
        lines.append("")
        lines.append("  【AI 相关 ETF】")
        for ticker in sorted(data["etfs"].keys()):
            s = data["etfs"][ticker]
            chg = s["change_24h_pct"]
            arrow = "🟢" if chg >= 0 else "🔴"
            lines.append(f"    {ticker:6s} ${s['last_price']:<8.2f} {arrow} {chg:+.2f}%")
    
    lines.append("")
    lines.append(f"  数据来源: Bitget Spot Market API")
    
    return "\n".join(lines)


if __name__ == "__main__":
    data = get_all_prices()
    print(format_price_report(data))
    
    # Save to project data
    output_path = os.path.join(PROJECT, "data", "bitget_prices.json")
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)
    print(f"\n💾 已保存: {output_path}")

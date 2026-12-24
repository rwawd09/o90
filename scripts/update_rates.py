"""يجلب أسعار السوق في دمشق من SYPNow ويحفظها في rates-syp.json"""
import json, os, sys, time, urllib.request
from datetime import datetime

URL = "https://sypnow.com/api/v1/rates/latest"
OUT = "rates-syp.json"
CURRENCIES = {"USD": "usd", "EUR": "eur", "TRY": "try", "SAR": "sar",
              "AED": "aed", "KWD": "kwd", "EGP": "egp", "JOD": "jod"}

def walk(node):
    if isinstance(node, dict):
        yield node
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            yield from walk(item)

def millis(value):
    try:
        if isinstance(value, (int, float)):
            return int(value if value > 1e12 else value * 1000)
        return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() * 1000)
    except (ValueError, OverflowError):
        return None

def parse(payload):
    rates, stamps = {}, []
    for row in walk(payload):
        pair = str(row.get("pair") or "")
        base = str(row.get("base") or pair.split("_")[0]).upper()
        key = CURRENCIES.get(base)
        kind = str(row.get("sourceType") or "market").lower()
        city = str(row.get("city") or "damascus").lower()
        quote = str(row.get("quote") or "SYP").upper()
        if not key or "market" not in kind or city != "damascus" or not quote.startswith("SYP"):
            continue
        try:
            buy, sell = float(row["buy"]), float(row["sell"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 < buy <= sell:
            rates[key] = {"buy": buy, "sell": sell}
            stamps.append(millis(row.get("timestamp")))
    stamps = [s for s in stamps if s]
    return rates, max(stamps) if stamps else int(time.time() * 1000)

def merge(old, rates, stamp):
    history = old.get("history", {})
    for key, r in rates.items():
        h = history.setdefault(key, [])
        if not h or (h[-1]["b"], h[-1]["s"]) != (r["buy"], r["sell"]):
            h.append({"t": stamp, "b": r["buy"], "s": r["sell"]})
        del h[:-200]
    return {"source": "SYPNow", "updatedAt": stamp, "rates": rates, "history": history}

def main():
    key = os.environ.get("SYPNOW_API_KEY", "").strip()
    if not key:
        sys.exit("المفتاح غير موجود: أضف SYPNOW_API_KEY في Secrets")
    request = urllib.request.Request(URL, headers={"X-API-Key": key, "User-Agent": "ofoq-rates/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    rates, stamp = parse(payload)
    if "usd" not in rates:
        # نطبع أسماء الحقول فقط للمساعدة في التشخيص
        sys.exit("لم أجد سعر الدولار. الحقول: %s" % sorted({k for r in walk(payload) for k in r}))
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(merge(old, rates, stamp), f, ensure_ascii=False)
    print("تم تحديث", ", ".join(sorted(rates)))

if __name__ == "__main__":
    main()

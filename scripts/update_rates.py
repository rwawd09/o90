"""يجلب أسعار السوق في دمشق من SP-Today ويحفظها في rates-syp.json"""
import json, os, sys, time, urllib.request
from datetime import datetime

URL = "https://api-v2.sp-today.com/api/v1/currencies?unit=new"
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

def pair_of(node):
    """سعرا الشراء والمبيع من العقدة نفسها، إن وجدا"""
    if not isinstance(node, dict):
        return None
    try:
        buy, sell = float(node["buy"]), float(node["sell"])
    except (KeyError, TypeError, ValueError):
        return None
    return (buy, sell, node) if 0 < buy <= sell else None

def damascus(row):
    cities = row.get("cities")
    if isinstance(cities, dict):
        return pair_of(cities.get("damascus"))
    if isinstance(cities, list):
        for c in cities:
            if isinstance(c, dict) and "damascus" in [str(c.get(k, "")).lower() for k in ("city", "name", "slug", "code")]:
                return pair_of(c)
        return None
    city = str(row.get("city") or "damascus").lower()
    return pair_of(row) if city == "damascus" else None

def parse(payload):
    rates, stamps = {}, []
    names = {"US_DOLLAR": "USD", "EURO": "EUR", "TURKISH_LIRA": "TRY", "SAUDI_RIYAL": "SAR",
             "UAE_DIRHAM": "AED", "KUWAITI_DINAR": "KWD", "EGYPTIAN_POUND": "EGP", "JORDANIAN_DINAR": "JOD"}
    for row in walk(payload):
        for field in ("code", "symbol", "name", "slug"):
            code = str(row.get(field) or "").upper().replace("-", "_").replace(" ", "_")
            key = CURRENCIES.get(names.get(code, code))
            if key:
                break
        found = damascus(row) if key else None
        if found:
            buy, sell, node = found
            rates[key] = {"buy": buy, "sell": sell}
            stamps.append(millis(node.get("updated_at") or node.get("updatedAt") or node.get("timestamp")))
    stamps = [s for s in stamps if s]
    return rates, max(stamps) if stamps else int(time.time() * 1000)

def merge(old, rates, stamp):
    history = old.get("history", {})
    for key, r in rates.items():
        h = history.setdefault(key, [])
        if not h or (h[-1]["b"], h[-1]["s"]) != (r["buy"], r["sell"]):
            h.append({"t": stamp, "b": r["buy"], "s": r["sell"]})
        del h[:-200]
    return {"source": "SP-Today", "updatedAt": stamp, "rates": rates, "history": history}

def main():
    key = os.environ.get("SPTODAY_API_KEY", "").strip()
    if not key:
        sys.exit("المفتاح غير موجود: أضف SPTODAY_API_KEY في Secrets")
    request = urllib.request.Request(URL, headers={"X-API-Key": key, "User-Agent": "ofoq-rates/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    rates, stamp = parse(payload)
    if "usd" not in rates:
        # نطبع بداية الرد للمساعدة في التشخيص (أسعار عامة، دون المفتاح)
        sys.exit("لم أجد سعر الدولار. بداية الرد: %s" % json.dumps(payload, ensure_ascii=False)[:1500])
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

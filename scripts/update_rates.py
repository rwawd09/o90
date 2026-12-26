"""يجلب أسعار السوق في المحافظات من SP-Today ويحفظها في rates-syp.json"""
import json, os, re, sys, time, urllib.request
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

# أسماء المحافظات كما قد ترد من الموقع ← معرّفها في التطبيق
ALIASES = {
    "damascus": "damascus", "rifdimashq": "rif-dimashq", "rifdamascus": "rif-dimashq", "damascuscountryside": "rif-dimashq",
    "aleppo": "aleppo", "homs": "homs", "hama": "hama", "latakia": "latakia", "lattakia": "latakia",
    "tartus": "tartus", "tartous": "tartus", "idlib": "idlib", "idleb": "idlib", "daraa": "daraa", "dara": "daraa",
    "suwayda": "suwayda", "sweida": "suwayda", "asswayda": "suwayda", "quneitra": "quneitra",
    "deirezzor": "deir-ez-zor", "deirezor": "deir-ez-zor", "deiralzor": "deir-ez-zor", "derezzor": "deir-ez-zor",
    "raqqa": "raqqa", "alraqqa": "raqqa", "tabqa": "tabqa", "altabqa": "tabqa",
    "hasakah": "hasakah", "hasaka": "hasakah", "alhasakah": "hasakah", "alhasaka": "hasakah",
    "qamishli": "qamishli", "qamishlo": "qamishli", "manbij": "manbij", "manbej": "manbij",
}
UNKNOWN = set()

def city_nodes(row):
    """يعطي (اسم المدينة، العقدة) لكل مدينة في صف العملة"""
    cities = row.get("cities")
    if isinstance(cities, dict):
        yield from cities.items()
    elif isinstance(cities, list):
        for c in cities:
            if isinstance(c, dict):
                names = [str(c.get(k) or "") for k in ("city", "slug", "code", "name_en", "name")]
                known = [n for n in names if re.sub("[^a-z]", "", n.lower()) in ALIASES]
                yield (known or [n for n in names if n] or ["?"])[0], c
    else:
        yield str(row.get("city") or "damascus"), row

def parse(payload):
    cities, stamps = {}, []
    names = {"US_DOLLAR": "USD", "EURO": "EUR", "TURKISH_LIRA": "TRY", "SAUDI_RIYAL": "SAR",
             "UAE_DIRHAM": "AED", "KUWAITI_DINAR": "KWD", "EGYPTIAN_POUND": "EGP", "JORDANIAN_DINAR": "JOD"}
    for row in walk(payload):
        # لا تسمح بتسرّب رمز العملة من السجل السابق إلى السجل الحالي.
        key = None
        for field in ("code", "symbol", "name", "slug"):
            code = str(row.get(field) or "").upper().replace("-", "_").replace(" ", "_")
            key = CURRENCIES.get(names.get(code, code))
            if key:
                break
        if not key:
            continue
        for name, node in city_nodes(row):
            found = pair_of(node)
            if not found:
                continue
            city = ALIASES.get(re.sub("[^a-z]", "", str(name).lower()))
            if not city:
                UNKNOWN.add(str(name))
                continue
            buy, sell, node = found
            cities.setdefault(city, {})[key] = {"buy": buy, "sell": sell}
            stamps.append(millis(node.get("updated_at") or node.get("updatedAt") or node.get("timestamp")))
    stamps = [s for s in stamps if s]
    return cities, max(stamps) if stamps else int(time.time() * 1000)

def add_history(history, rates, stamp):
    for key, r in rates.items():
        h = history.setdefault(key, [])
        if not h or (h[-1]["b"], h[-1]["s"]) != (r["buy"], r["sell"]):
            h.append({"t": stamp, "b": r["buy"], "s": r["sell"]})
        del h[:-200]
    return history

def market_open(payload):
    """حالة السوق كما ترسلها الواجهة، أو None إن لم ترسلها (لا نخمّنها)"""
    words = {"open": True, "opened": True, "closed": False, "close": False}
    for row in walk(payload):
        for name, value in row.items():
            n = re.sub("[^a-z]", "", str(name).lower())
            if n == "market" and isinstance(value, dict):
                value = next((value[k] for k in ("open", "isOpen", "is_open", "status") if k in value), None)
            elif n not in ("market", "marketopen", "ismarketopen", "marketisopen", "marketstatus"):
                continue
            if isinstance(value, bool):
                return value
            if str(value).lower() in words:
                return words[str(value).lower()]
    return None

def merge(old, cities, stamp):
    main_rates = cities["damascus"]
    history = add_history(old.get("history", {}), main_rates, stamp)
    old_cities = old.get("cityHistory", {})
    city_history = {c: add_history(old_cities.get(c, {}), r, stamp) for c, r in cities.items() if c != "damascus"}
    return {"source": "SP-Today", "updatedAt": stamp, "rates": main_rates, "history": history,
            "cities": {c: r for c, r in cities.items() if c != "damascus"}, "cityHistory": city_history}

def main():
    key = os.environ.get("SPTODAY_API_KEY", "").strip()
    if not key:
        sys.exit("المفتاح غير موجود: أضف SPTODAY_API_KEY في Secrets")
    request = urllib.request.Request(URL, headers={"X-API-Key": key, "User-Agent": "ofoq-rates/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    cities, stamp = parse(payload)
    if not cities or "usd" not in cities.get("damascus", {}):
        # نطبع بداية الرد للمساعدة في التشخيص (أسعار عامة، دون المفتاح)
        sys.exit("لم أجد سعر الدولار. بداية الرد: %s" % json.dumps(payload, ensure_ascii=False)[:1500])
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    with open(OUT, "w", encoding="utf-8") as f:
        data = merge(old, cities, stamp)
        data["checkedAt"] = int(time.time() * 1000)
        is_open = market_open(payload)
        if is_open is not None:
            data["marketOpen"] = is_open
        json.dump(data, f, ensure_ascii=False)
    print("حالة السوق:", {True: "مفتوح", False: "مغلق", None: "لم ترسلها الواجهة"}[is_open])
    if is_open is None:
        names = sorted({str(k) for row in walk(payload) for k in row})
        print("أسماء الحقول في الرد:", ", ".join(names))
    print("المحافظات المجلوبة:", ", ".join(sorted(cities)))
    if UNKNOWN:
        print("مدن غير معروفة في التطبيق:", ", ".join(sorted(UNKNOWN)))

if __name__ == "__main__":
    main()

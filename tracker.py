"""치이카와 마켓 상품 목록을 저장하고 이전 실행과 비교합니다."""
import json, pathlib, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

BASE = "https://chiikawamarket.jp"
KST = timezone(timedelta(hours=9))
DATA = pathlib.Path("data")

def get(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "restock-tracker (personal)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def products(path):
    out = {}
    for page in range(1, 101):
        items = get(f"{path}?limit=250&page={page}")["products"]
        if not items:
            break
        for p in items:
            out[p["handle"]] = {
                "title": p["title"],
                "image": p["images"][0]["src"] if p.get("images") else "",
                "created": p.get("created_at", ""),
            }
        time.sleep(1)
    return out

def page_alive(handle):
    """목록에서 빠진 상품의 페이지가 남아 있는지 확인"""
    try:
        get(f"/products/{handle}.js")
        return True
    except urllib.error.HTTPError as e:
        return False if e.code == 404 else None
    except Exception:
        return None

def load(name, default):
    f = DATA / name
    return json.loads(f.read_text("utf-8")) if f.exists() else default

def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), "utf-8")

def main():
    DATA.mkdir(exist_ok=True)
    now = datetime.now(KST)
    old = load("products.json", {})
    new = products("/products.json")
    if not new or len(new) < len(old) * 0.8:
        sys.exit(f"상품 수가 비정상({len(old)} -> {len(new)}), 저장하지 않음")
    log = load("log.json", [])
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if old:
        for h in old.keys() - new.keys():
            log.append({"type": "삭제", "time": stamp, "handle": h, "alive": page_alive(h), **old[h]})
            time.sleep(0.5)
        for h in new.keys() - old.keys():
            week_ago = (now - timedelta(days=7)).isoformat()
            made = new[h]["created"]
            older = made and datetime.fromisoformat(made) < datetime.fromisoformat(week_ago)
            log.append({"type": "다시 나타남" if older else "신규", "time": stamp, "handle": h, **new[h]})
    save("products.json", new)
    save("log.json", log)

    # 가장 최근 목요일의 재입고 컬렉션
    thu = now - timedelta(days=(now.weekday() - 3) % 7)
    name = f"re{thu:%Y%m%d}"
    try:
        items = products(f"/collections/{name}/products.json")
    except urllib.error.HTTPError:
        items = {}
    if items:
        history = load("restocks.json", {})
        history[f"{thu:%Y-%m-%d}"] = items
        save("restocks.json", history)
    print(f"상품 {len(new)}개, 기록 {len(log)}건, 재입고 {len(items)}개")

if __name__ == "__main__":
    main()

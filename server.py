import os
import time
import threading
import asyncio
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_USERNAME = os.getenv("TIKTOK_USERNAME", "nova_scrolls").replace("@", "").strip()
ACTIVE_USERNAME = DEFAULT_USERNAME
API_KEY = (os.getenv("SIGN_API_KEY") or os.getenv("EULER_API_KEY") or "").strip()

state_lock = threading.Lock()
events_queue = []
leaderboard = {}
connected = False
current_username = ACTIVE_USERNAME
client = None

app = FastAPI(title="TikTok Cow Live")
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


# ---------- Gift -> Action Mapping ----------
def decide_action(gift_name: str, single_diamonds: int = 1, total_diamonds: int = 1) -> str:
    name = (gift_name or "").lower()

    # 1) دونات
    if "donut" in name or "دونات" in name or "doughnut" in name:
        return "donut"

    # 2) ضربة / تيك توك
    if any(k in name for k in ["slap", "hit", "tiktok", "ضربة", "تيك توك", "صفع"]):
        return "hit"

    # 3) قلوب / آيس كريم -> بكاء
    if any(k in name for k in ["heart", "ice", "قلب", "قلوب", "آيس", "ايس", "كريم", "حب"]):
        return "cry"

    # 4) الهدايا الغالية فقط -> عرض أسطوري (بدون الفليفلة)
    # التاج (Crown) ~ 199/500/1499، المجرة (Galaxy) = 1000
    if any(k in name for k in ["crown", "galaxy", "diamond", "planet", "star", "تاج", "مجرة", "الماس", "ألماس", "كوكب", "نجمة"]):
        return "offer"
    if single_diamonds >= 500:
        return "offer"

    # 5) وردة / موزة / برسيم -> أكل
    if any(k in name for k in ["rose", "banana", "clover", "flower", "وردة", "موزة", "موز", "برسيم", "زهرة"]):
        return "eat"

    # أي هدية ثانية (ومنها الفليفلة) -> أكل عادي
    return "eat"


def push_event(data: dict):
    with state_lock:
        data["id"] = f"{time.time_ns()}-{len(events_queue)}"
        events_queue.append(data)
        if len(events_queue) > 100:
            del events_queue[:-100]


def update_leaderboard(user_name: str, avatar: str, diamonds: int):
    with state_lock:
        entry = leaderboard.get(user_name, {"user": user_name, "avatar": avatar, "diamonds": 0})
        entry["diamonds"] += max(1, diamonds)
        if avatar:
            entry["avatar"] = avatar
        leaderboard[user_name] = entry


# ---------- TikTok Connection ----------
def _create_tiktok_client(username: str):
    from TikTokLive import TikTokLiveClient
    attempts = []
    if API_KEY:
        attempts.append({"unique_id": username, "sign_api_key": API_KEY})
        attempts.append({"unique_id": username, "api_key": API_KEY})
    attempts.append({"unique_id": username})

    last_err = None
    for kwargs in attempts:
        try:
            return TikTokLiveClient(**kwargs)
        except Exception as e:
            last_err = e
            continue
    raise last_err if last_err else Exception("فشل إنشاء عميل TikTokLive")


def start_tiktok_client(username: str):
    global client, connected, current_username
    try:
        from TikTokLive.events import ConnectEvent, DisconnectEvent, GiftEvent, CommentEvent
    except Exception as e:
        print("TikTokLive import error:", e)
        connected = False
        return

    current_username = username

    try:
        client = _create_tiktok_client(username)
    except Exception as e:
        print("Client init error:", e)
        connected = False
        return

    @client.on(ConnectEvent)
    async def on_connect(event):
        global connected
        connected = True
        print(f"✅ Connected to @{username}")
        push_event({"type": "status", "connected": True, "username": username})

    @client.on(DisconnectEvent)
    async def on_disconnect(event):
        global connected
        connected = False
        print("⚠️ Disconnected")
        push_event({"type": "status", "connected": False, "username": username})

    @client.on(GiftEvent)
    async def on_gift(event):
        try:
            user = event.user
            unique_id = getattr(user, "unique_id", None) or getattr(user, "nickname", "user")
            nickname = getattr(user, "nickname", unique_id)
            avatar = getattr(user, "avatar_thumb", "") or ""

            gift = event.gift
            gift_name = getattr(gift, "name", "Gift")
            single_diamonds = max(1, getattr(gift, "diamond_count", 1) or 1)
            repeat_count = getattr(event, "repeat_count", 1) or 1
            total_diamonds = max(1, single_diamonds * repeat_count)

            action = decide_action(gift_name, single_diamonds, total_diamonds)

            update_leaderboard(nickname or unique_id, avatar, total_diamonds)
            push_event({
                "type": "gift",
                "action": action,
                "gift": gift_name,
                "user": nickname or unique_id,
                "uniqueId": unique_id,
                "diamonds": total_diamonds,
                "repeatCount": repeat_count
            })
        except Exception as e:
            print("Gift handler error:", e)

    @client.on(CommentEvent)
    async def on_comment(event):
        # بدون أي كلام صوتي
        pass

    async def _run():
        global connected
        while True:
            try:
                await client.connect()
            except Exception as e:
                connected = False
                print("TikTok connect error:", e)
                push_event({"type": "status", "connected": False, "username": username})
                await asyncio.sleep(10)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(_run())
    except Exception as e:
        connected = False
        print("TikTok loop error:", e)


def restart_tiktok(username: str):
    global client, connected
    connected = False
    try:
        if client is not None and hasattr(client, "disconnect"):
            asyncio.run_coroutine_threadsafe(client.disconnect(), client.loop)
    except Exception:
        pass
    t = threading.Thread(target=start_tiktok_client, args=(username,), daemon=True)
    t.start()


# ---------- Routes ----------
@app.get("/")
async def index():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/overlay")
async def overlay():
    p = BASE_DIR / "overlay.html"
    if p.exists():
        return FileResponse(p)
    return FileResponse(BASE_DIR / "index.html")


@app.get("/api/assets")
async def api_assets():
    files = [
        f.name for f in ASSETS_DIR.iterdir()
        if f.is_file() and f.suffix.lower() in {".gif", ".png", ".webp", ".jpg", ".jpeg", ".svg"}
    ]
    return {"assets": files}


@app.get("/api/poll")
async def api_poll():
    global events_queue
    with state_lock:
        events = list(events_queue)
        events_queue.clear()
        top = sorted(leaderboard.values(), key=lambda x: x["diamonds"], reverse=True)[:5]
        status = {
            "connected": connected,
            "username": current_username,
            "leaderboard": top
        }
    return {"events": events, "status": status}


@app.get("/api/config")
async def api_config_get():
    return {
        "username": ACTIVE_USERNAME,
        "connected": connected
    }


@app.post("/api/config")
async def api_config_post(request: Request):
    global ACTIVE_USERNAME
    try:
        data = await request.json()
    except Exception:
        data = {}

    new_user = (data.get("username") or "").replace("@", "").strip()
    if not new_user:
        return JSONResponse({"ok": False, "error": "اكتب اسم المستخدم"}, status_code=400)

    ACTIVE_USERNAME = new_user
    restart_tiktok(ACTIVE_USERNAME)
    return {"ok": True, "username": ACTIVE_USERNAME}


@app.post("/api/set-user")
async def api_set_user(request: Request):
    return await api_config_post(request)


# ✅ تجربة هدية وهمية تمر بنفس منطق الهدايا الحقيقية
@app.get("/api/test-gift")
async def api_test_gift(gift: str = "Galaxy", diamonds: int = 1000, user: str = "مشاهد تجريبي", repeat: int = 1):
    single = max(1, diamonds)
    total = max(1, single * max(1, repeat))
    action = decide_action(gift, single, total)
    update_leaderboard(user, "", total)
    push_event({
        "type": "gift",
        "action": action,
        "gift": gift,
        "user": user,
        "diamonds": total,
        "repeatCount": repeat
    })
    return {"ok": True, "gift": gift, "diamonds": total, "action": action}


@app.get("/api/health")
async def api_health():
    return "ok"


# ---------- Startup / Run ----------
@app.on_event("startup")
async def _startup():
    threading.Thread(target=start_tiktok_client, args=(ACTIVE_USERNAME,), daemon=True).start()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")

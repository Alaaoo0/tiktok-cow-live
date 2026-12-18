import asyncio
import json
import os
import time
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from TikTokLive import TikTokLiveClient
from TikTokLive.events import CommentEvent, ConnectEvent, GiftEvent

load_dotenv()

ACTIVE_USERNAME = os.getenv("TIKTOK_USERNAME", "nova_scrolls").strip().lstrip("@")
if os.path.isfile("tiktok_username.txt"):
    try:
        saved = open("tiktok_username.txt", "r", encoding="utf-8").read().strip().lstrip("@")
        if saved:
            ACTIVE_USERNAME = saved
    except Exception:
        pass

GIFT_ACTIONS = {
    "rose": "eat",
    "banana": "eat",
    "clover": "eat",
    "sunflower": "eat",
    "tiktok": "hit",
    "donut": "donut",
    "ice cream": "cry",
    "hand hearts": "cry",
    "perfume": "cry",
    "heart": "cry",
    "finger heart": "cry",
    "love you": "cry",
    "hugs": "cry",
    "hot pepper": "offer",
    "pepper": "offer",
    "chili": "offer",
    "little crown": "offer",
    "crown": "offer",
    "galaxy": "offer",
    "universe": "offer",
    "lion": "offer",
    "sports car": "offer",
    "friendship necklace": "offer",
}

GIFT_DIAMONDS = {
    "rose": 1, "tiktok": 1, "finger heart": 5, "banana": 10,
    "donut": 30, "little crown": 50, "hot pepper": 15, "pepper": 15,
    "ice cream": 10, "hand hearts": 10, "heart": 20, "galaxy": 1000,
}

clients = set()
leaderboard = {}
events_log = []
event_counter = 0
live_task = None
live_client = None
live_state = "idle"
last_error = ""


def list_assets():
    exts = (".gif", ".png", ".jpg", ".jpeg", ".webp")
    if os.path.isdir("assets"):
        try:
            return sorted([f for f in os.listdir("assets") if f.lower().endswith(exts)])
        except Exception:
            return []
    return []


def resolve_action(gift_name: str, diamonds: int = 0) -> str:
    name = (gift_name or "").strip().lower()
    if name in GIFT_ACTIONS:
        return GIFT_ACTIONS[name]
    if any(k in name for k in ("rose", "banana", "clover", "sunflower", "food", "eat")):
        return "eat"
    if "donut" in name:
        return "donut"
    if any(k in name for k in ("cry", "heart", "ice", "sad", "perfume")):
        return "cry"
    if any(k in name for k in ("pepper", "crown", "galaxy", "lion", "car", "offer")):
        return "offer"
    if "hit" in name or "slap" in name or "tiktok" in name:
        return "hit"
    if diamonds >= 50:
        return "offer"
    if diamonds >= 25:
        return "donut"
    return "eat"


def update_leaderboard(user, avatar, diamonds, count=1):
    if not user:
        return
    entry = leaderboard.get(user)
    if not entry:
        entry = {"user": user, "avatar": avatar or "", "diamonds": 0, "gifts": 0}
        leaderboard[user] = entry
    if avatar and not entry["avatar"]:
        entry["avatar"] = avatar
    entry["diamonds"] += max(0, diamonds) * max(1, count)
    entry["gifts"] += max(1, count)


def get_top_leaderboard(limit=5):
    return sorted(leaderboard.values(), key=lambda x: (x["diamonds"], x["gifts"]), reverse=True)[:limit]


async def broadcast(data):
    payload = json.dumps(data, ensure_ascii=False)
    dead = []
    for ws in list(clients):
        try:
            await ws.send_text(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


async def push_event(data):
    global event_counter
    event_counter += 1
    item = dict(data)
    item["id"] = event_counter
    item["ts"] = time.time()
    events_log.append(item)
    if len(events_log) > 120:
        del events_log[:-120]
    await broadcast(item)
    return item


async def broadcast_status():
    await push_event({
        "type": "status",
        "username": ACTIVE_USERNAME,
        "state": live_state,
        "connected": live_state == "connected",
        "error": last_error,
    })


def make_client(username):
    kwargs = {"unique_id": username}
    euler_key = os.getenv("EULER_API_KEY", "").strip()
    if euler_key:
        try:
            kwargs["euler_stream_api_key"] = euler_key
        except Exception:
            pass

    c = TikTokLiveClient(**kwargs)

    @c.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        global live_state, last_error
        live_state = "connected"
        last_error = ""
        print(f"[LIVE] Connected @{event.unique_id}", flush=True)
        await push_event({"type": "connect", "user": event.unique_id})
        await broadcast_status()

    @c.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        name = event.gift.name or ""
        diamonds = event.gift.diamond_count or GIFT_DIAMONDS.get(name.lower(), 10)
        action = resolve_action(name, diamonds)
        avatar = ""
        try:
            if event.user.avatar_thumb and event.user.avatar_thumb.url_list:
                avatar = event.user.avatar_thumb.url_list[0]
        except Exception:
            pass
        count = event.repeat_count or 1

        print(f"[GIFT] {event.user.nickname} -> {name} x{count} => {action}", flush=True)

        update_leaderboard(event.user.nickname, avatar, diamonds, count)

        await push_event({
            "type": "gift",
            "user": event.user.nickname,
            "avatar": avatar,
            "gift": name,
            "count": count,
            "diamonds": diamonds * count,
            "action": action,
        })
        await push_event({"type": "leaderboard", "top": get_top_leaderboard()})

    @c.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await push_event({"type": "comment", "user": event.user.nickname, "text": event.comment})

    return c


async def run_live_client(c):
    global live_state, last_error
    while True:
        try:
            live_state = "connecting"
            last_error = ""
            await broadcast_status()
            print(f"[LIVE] Connecting @{ACTIVE_USERNAME} ...", flush=True)
            await c.start()
        except asyncio.CancelledError:
            live_state = "idle"
            raise
        except Exception as e:
            live_state = "error"
            last_error = str(e)[:180]
            print(f"[LIVE] Error: {e}", flush=True)
            await broadcast_status()
        await asyncio.sleep(4)


async def switch_username(new_username: str):
    global ACTIVE_USERNAME, live_task, live_client, live_state, last_error
    clean = (new_username or "").strip().lstrip("@")
    if not clean:
        return {"ok": False, "error": "اكتب اسم يوزر تيك توك أول"}

    if live_task:
        live_task.cancel()
        try:
            await live_task
        except Exception:
            pass
        live_task = None

    if live_client:
        try:
            if hasattr(live_client, "disconnect"):
                await live_client.disconnect()
        except Exception:
            pass
        live_client = None

    ACTIVE_USERNAME = clean
    live_state = "connecting"
    last_error = ""

    try:
        with open("tiktok_username.txt", "w", encoding="utf-8") as f:
            f.write(clean)
    except Exception:
        pass

    live_client = make_client(clean)
    live_task = asyncio.create_task(run_live_client(live_client))
    await broadcast_status()
    return {"ok": True, "username": clean, "state": live_state}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global live_task, live_client, live_state
    if ACTIVE_USERNAME:
        live_client = make_client(ACTIVE_USERNAME)
        live_task = asyncio.create_task(run_live_client(live_client))
    else:
        live_state = "no_user"
    yield
    if live_task:
        live_task.cancel()
        try:
            await live_task
        except Exception:
            pass


app = FastAPI(lifespan=lifespan)

if os.path.isdir("assets"):
    app.mount("/assets", StaticFiles(directory="assets"), name="assets")


@app.get("/")
async def index():
    if os.path.isfile("index.html"):
        return FileResponse("index.html", media_type="text/html")
    return HTMLResponse("<h1>index.html not found</h1>", status_code=404)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "username": ACTIVE_USERNAME or None,
        "state": live_state,
        "error": last_error,
        "assets": list_assets(),
        "clients": len(clients),
    }


@app.get("/api/config")
async def api_config():
    return {
        "username": ACTIVE_USERNAME or "",
        "state": live_state,
        "error": last_error,
        "assets": list_assets(),
    }


@app.get("/api/assets")
async def api_assets():
    return {"assets": list_assets()}


@app.get("/api/poll")
async def api_poll(since: int = 0):
    new_events = [e for e in events_log if e["id"] > since]
    return {
        "events": new_events,
        "last_id": event_counter,
        "top": get_top_leaderboard(),
        "username": ACTIVE_USERNAME or "",
        "state": live_state,
        "error": last_error,
        "assets": list_assets(),
    }


@app.post("/api/set-user")
async def api_set_user(username: str = Query(default="")):
    return await switch_username(username)


@app.get("/api/set-user/{username}")
async def api_set_user_get(username: str):
    return await switch_username(username)


@app.get("/leaderboard")
async def get_leaderboard():
    return {"top": get_top_leaderboard()}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "leaderboard", "top": get_top_leaderboard()}, ensure_ascii=False))
        await ws.send_text(json.dumps({
            "type": "status", "username": ACTIVE_USERNAME, "state": live_state,
            "connected": live_state == "connected", "error": last_error,
        }, ensure_ascii=False))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
    except Exception:
        clients.discard(ws)


@app.get("/test/gift/{gift_name}")
async def test_gift(gift_name: str, user: str = "ضيف_اللايف", count: int = 1):
    diamonds = GIFT_DIAMONDS.get(gift_name.lower(), 20)
    action = resolve_action(gift_name, diamonds)
    update_leaderboard(user, "", diamonds, count)
    await push_event({
        "type": "gift",
        "user": user,
        "gift": gift_name,
        "count": count,
        "diamonds": diamonds * count,
        "action": action,
    })
    await push_event({"type": "leaderboard", "top": get_top_leaderboard()})
    return {"sent": gift_name, "action": action, "id": event_counter}


@app.get("/test/comment")
async def test_comment(text: str = "هلا والله", user: str = "ضيف_اللايف"):
    await push_event({"type": "comment", "user": user, "text": text})
    return {"sent": text}


@app.get("/test/reset")
async def test_reset():
    leaderboard.clear()
    await push_event({"type": "leaderboard", "top": []})
    return {"reset": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

import asyncio
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from TikTokLive import TikTokLiveClient
from TikTokLive.events import CommentEvent, ConnectEvent, GiftEvent

load_dotenv()

GIFT_ACTIONS = {
    "rose": "hit",
    "tiktok": "hit",
    "finger heart": "hit",
    "banana": "eat",
    "clover": "eat",
    "sunflower": "eat",
    "hot pepper": "pepper",
    "pepper": "pepper",
    "chili": "pepper",
    "donut": "donut",
    "little crown": "crown",
    "crown": "crown",
    "ice cream": "cry",
    "hand hearts": "cry",
    "perfume": "cry",
    "heart": "hug",
    "love you": "hug",
    "hugs": "hug",
    "kisses": "hug",
    "friendship necklace": "hug",
    "galaxy": "offer",
    "universe": "offer",
    "lion": "offer",
    "sports car": "offer",
}

GIFT_DIAMONDS = {
    "rose": 1, "tiktok": 1, "finger heart": 5, "banana": 10,
    "donut": 30, "little crown": 50, "hot pepper": 15, "pepper": 15,
    "ice cream": 10, "hand hearts": 10, "heart": 20, "galaxy": 1000,
}

clients = set()
leaderboard = {}

# اسم الحساب الحالي: من env أو من ملف محفوظ أو فاضي
ACTIVE_USERNAME = os.getenv("TIKTOK_USERNAME", "").strip().lstrip("@")
if os.path.isfile("tiktok_username.txt"):
    try:
        saved = open("tiktok_username.txt", "r", encoding="utf-8").read().strip().lstrip("@")
        if saved:
            ACTIVE_USERNAME = saved
    except Exception:
        pass

live_task = None
live_client = None
live_state = "idle"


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
    return sorted(
        leaderboard.values(),
        key=lambda x: (x["diamonds"], x["gifts"]),
        reverse=True
    )[:limit]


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


async def broadcast_status():
    await broadcast({
        "type": "status",
        "username": ACTIVE_USERNAME,
        "state": live_state,
        "connected": live_state == "connected",
    })


def make_client(username):
    c = TikTokLiveClient(unique_id=username)

    @c.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        global live_state
        live_state = "connected"
        print(f"[LIVE] Connected @{event.unique_id}", flush=True)
        await broadcast({"type": "connect", "user": event.unique_id})
        await broadcast_status()

    @c.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        if event.gift.streakable and not event.streaking:
            return
        name = event.gift.name or ""
        action = GIFT_ACTIONS.get(name.lower(), "generic")
        avatar = event.user.avatar_thumb.url_list[0] if event.user.avatar_thumb else ""
        diamonds = event.gift.diamond_count or GIFT_DIAMONDS.get(name.lower(), 10)
        count = event.repeat_count or 1

        update_leaderboard(event.user.nickname, avatar, diamonds, count)

        await broadcast({
            "type": "gift",
            "user": event.user.nickname,
            "avatar": avatar,
            "gift": name,
            "count": count,
            "diamonds": diamonds * count,
            "action": action,
        })
        await broadcast({"type": "leaderboard", "top": get_top_leaderboard()})

    @c.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await broadcast({
            "type": "comment",
            "user": event.user.nickname,
            "text": event.comment,
        })

    return c


async def run_live_client(c):
    global live_state
    while True:
        try:
            live_state = "connecting"
            await broadcast_status()
            await c.start()
        except asyncio.CancelledError:
            live_state = "idle"
            raise
        except Exception as e:
            live_state = "error"
            print(f"[LIVE] error: {e}", flush=True)
            await broadcast_status()
        await asyncio.sleep(5)


async def switch_username(new_username: str):
    global ACTIVE_USERNAME, live_task, live_client, live_state

    clean = (new_username or "").strip().lstrip("@")
    if not clean:
        return {"ok": False, "error": "اكتب اسم يوزر تيك توك أول"}

    # إيقاف الاتصال القديم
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

    try:
        with open("tiktok_username.txt", "w", encoding="utf-8") as f:
            f.write(clean)
    except Exception:
        pass

    live_client = make_client(clean)
    live_task = asyncio.create_task(run_live_client(live_client))
    print(f"[LIVE] Switched to @{clean}", flush=True)

    await broadcast_status()
    return {"ok": True, "username": clean, "state": live_state}


@asynccontextmanager
async def lifespan(app: FastAPI):
    global live_task, live_client, live_state
    if ACTIVE_USERNAME:
        live_client = make_client(ACTIVE_USERNAME)
        live_task = asyncio.create_task(run_live_client(live_client))
        print(f"[LIVE] listening @{ACTIVE_USERNAME}", flush=True)
    else:
        live_state = "no_user"
        print("[LIVE] TIKTOK_USERNAME not set — use UI button to link account", flush=True)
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
        "clients": len(clients),
    }


@app.get("/api/config")
async def api_config():
    files = []
    if os.path.isdir("assets"):
        try:
            files = os.listdir("assets")
        except Exception:
            files = []
    return {
        "username": ACTIVE_USERNAME or "",
        "state": live_state,
        "assets": files,
    }


@app.get("/api/assets")
async def api_assets():
    files = []
    if os.path.isdir("assets"):
        try:
            files = os.listdir("assets")
        except Exception:
            files = []
    return {"files": files}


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
        await ws.send_text(json.dumps({
            "type": "leaderboard",
            "top": get_top_leaderboard()
        }, ensure_ascii=False))
        await ws.send_text(json.dumps({
            "type": "status",
            "username": ACTIVE_USERNAME,
            "state": live_state,
            "connected": live_state == "connected",
        }, ensure_ascii=False))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
    except Exception:
        clients.discard(ws)


@app.get("/test/gift/{gift_name}")
async def test_gift(gift_name: str, user: str = "ضيف_اللايف", count: int = 1):
    action = GIFT_ACTIONS.get(gift_name.lower(), "generic")
    diamonds = GIFT_DIAMONDS.get(gift_name.lower(), 10)
    update_leaderboard(user, "", diamonds, count)
    await broadcast({
        "type": "gift",
        "user": user,
        "gift": gift_name,
        "count": count,
        "diamonds": diamonds * count,
        "action": action,
    })
    await broadcast({"type": "leaderboard", "top": get_top_leaderboard()})
    return {"sent": gift_name, "action": action, "user": user}


@app.get("/test/comment")
async def test_comment(text: str = "هلا والله", user: str = "ضيف_اللايف"):
    await broadcast({"type": "comment", "user": user, "text": text})
    return {"sent": text}


@app.get("/test/reset")
async def test_reset():
    leaderboard.clear()
    await broadcast({"type": "leaderboard", "top": []})
    return {"reset": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

import asyncio
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from TikTokLive import TikTokLiveClient
from TikTokLive.events import CommentEvent, ConnectEvent, GiftEvent

load_dotenv()

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "").strip().lstrip("@")

GIFT_ACTIONS = {
    "rose": "hit",
    "tiktok": "hit",
    "finger heart": "hit",
    "banana": "banana",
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


client = TikTokLiveClient(unique_id=TIKTOK_USERNAME) if TIKTOK_USERNAME else None

if client:
    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"[LIVE] Connected @{event.unique_id}", flush=True)
        await broadcast({"type": "connect", "user": event.unique_id})

    @client.on(GiftEvent)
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

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await broadcast({"type": "comment", "user": event.user.nickname, "text": event.comment})


async def live_runner():
    while True:
        try:
            await client.start()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[LIVE] error: {e}", flush=True)
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if client:
        task = asyncio.create_task(live_runner())
        print(f"[LIVE] listening @{TIKTOK_USERNAME}", flush=True)
    else:
        print("[LIVE] TIKTOK_USERNAME not set", flush=True)
    yield
    if task:
        task.cancel()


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
    return {"status": "ok", "tiktok": TIKTOK_USERNAME or None, "clients": len(clients)}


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
        "type": "gift", "user": user, "gift": gift_name,
        "count": count, "diamonds": diamonds * count, "action": action,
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

import asyncio
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, GiftEvent, CommentEvent

load_dotenv()

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "").strip().lstrip("@")

# خريطة الهدايا -> الأكشنات (عدّلها حسب هدايا حسابك)
GIFT_ACTIONS = {
    "rose": "hit",
    "tiktok": "hit",
    "banana": "banana",
    "ice cream": "wipe",
    "hand hearts": "wipe",
    "finger heart": "wipe",
    "donut": "crown",
    "little crown": "crown",
    "hot pepper": "pepper",
    "pepper": "pepper",
}

clients: set[WebSocket] = set()


async def broadcast(data: dict):
    dead = []
    payload = json.dumps(data, ensure_ascii=False)
    for ws in list(clients):
        try:
            await ws.send_text(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


tiktok_client = TikTokLiveClient(unique_id=TIKTOK_USERNAME) if TIKTOK_USERNAME else None

if tiktok_client:
    @tiktok_client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"[LIVE] Connected to @{event.unique_id}")
        await broadcast({"type": "connect", "user": event.unique_id})

    @tiktok_client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        # تجاهل الهدايا المتكررة لحد ما يخلص الكومبو
        if event.gift.streakable and not event.streaking:
            return

        gift_name = event.gift.name or ""
        action = GIFT_ACTIONS.get(gift_name.lower(), "generic")

        await broadcast({
            "type": "gift",
            "user": event.user.nickname,
            "gift": gift_name,
            "count": event.repeat_count,
            "diamonds": event.gift.diamond_count,
            "action": action,
        })

    @tiktok_client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await broadcast({
            "type": "comment",
            "user": event.user.nickname,
            "text": event.comment,
        })


async def run_tiktok():
    while True:
        try:
            await tiktok_client.start()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[LIVE] Error: {e}")
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if tiktok_client:
        task = asyncio.create_task(run_tiktok())
        print(f"[LIVE] Starting listener for @{TIKTOK_USERNAME}")
    else:
        print("[LIVE] TIKTOK_USERNAME مش مضبوط — الواجهة شغالة بس بدون ربط لايف")
    yield
    if task:
        task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/")
async def index():
    return FileResponse("overlay.html", media_type="text/html")


@app.get("/health")
async def health():
    return {"status": "ok", "tiktok": TIKTOK_USERNAME or None, "clients": len(clients)}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)
    except Exception:
        clients.discard(ws)


# ---------- تست بدون لايف ----------
@app.get("/test/gift/{gift_name}")
async def test_gift(gift_name: str, user: str = "TestUser"):
    action = GIFT_ACTIONS.get(gift_name.lower(), "generic")
    await broadcast({
        "type": "gift",
        "user": user,
        "gift": gift_name,
        "count": 1,
        "action": action,
    })
    return {"sent": gift_name, "action": action}


@app.get("/test/comment")
async def test_comment(text: str = "هلا والله", user: str = "TestUser"):
    await broadcast({"type": "comment", "user": user, "text": text})
    return {"sent": text}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

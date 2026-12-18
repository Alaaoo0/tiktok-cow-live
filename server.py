import asyncio
import json
import os
from pathlib import Path
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    CommentEvent,
    ConnectEvent,
    GiftEvent,
    LikeEvent,
    RoomUserSeqEvent,
    FollowEvent,
    ShareEvent,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "index.html"
ASSETS_DIR = BASE_DIR / "assets"

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "").strip().lstrip("@")

GIFT_ACTIONS = {
    "rose": "hit",
    "tiktok": "hit",
    "finger heart": "hit",
    "boxing gloves": "hit",
    "banana": "eat",
    "doughnut": "eat",
    "donut": "eat",
    "ice cream": "eat",
    "corn": "eat",
    "hot pepper": "pepper",
    "pepper": "pepper",
    "chili": "pepper",
    "crown": "crown",
    "little crown": "crown",
    "cry": "cry",
    "tears": "cry",
    "hand hearts": "hug",
    "heart": "hug",
    "love you": "hug",
    "hugs": "hug",
    "kisses": "hug",
    "friendship necklace": "hug",
    "galaxy": "fever",
    "universe": "fever",
    "lion": "fever",
    "sports car": "fever",
}

GIFT_DIAMONDS = {
    "rose": 1,
    "tiktok": 1,
    "finger heart": 5,
    "banana": 10,
    "donut": 30,
    "doughnut": 30,
    "little crown": 50,
    "crown": 99,
    "hot pepper": 15,
    "pepper": 15,
    "ice cream": 10,
    "hand hearts": 10,
    "heart": 20,
    "galaxy": 1000,
}

clients = set()
leaderboard = {}

viewer_count = 0
total_diamonds = 0
total_likes = 0


def safe_user_name(user):
    if user is None:
        return "مشاهد"

    return (
        getattr(user, "nickname", None)
        or getattr(user, "unique_id", None)
        or "مشاهد"
    )


def safe_avatar(user):
    try:
        if user is None:
            return ""

        avatar_thumb = getattr(user, "avatar_thumb", None)
        urls = getattr(avatar_thumb, "url_list", None) or []

        return str(urls[0]) if urls else ""

    except Exception:
        return ""


def update_leaderboard(user, avatar, diamonds, count=1):
    if not user:
        return

    count = max(1, int(count or 1))
    diamonds = max(0, int(diamonds or 0))

    entry = leaderboard.get(user)

    if entry is None:
        entry = {
            "user": user,
            "avatar": avatar or "",
            "diamonds": 0,
            "gifts": 0,
        }
        leaderboard[user] = entry

    if avatar:
        entry["avatar"] = avatar

    entry["diamonds"] += diamonds * count
    entry["gifts"] += count


def get_top_leaderboard(limit=5):
    return sorted(
        leaderboard.values(),
        key=lambda item: (item["diamonds"], item["gifts"]),
        reverse=True,
    )[:limit]


async def broadcast(data):
    payload = json.dumps(data, ensure_ascii=False)
    disconnected = []

    for ws in list(clients):
        try:
            await ws.send_text(payload)
        except Exception:
            disconnected.append(ws)

    for ws in disconnected:
        clients.discard(ws)


async def broadcast_stats():
    await broadcast({
        "type": "stats",
        "diamonds": total_diamonds,
        "viewers": viewer_count,
        "likes": total_likes,
    })


def gift_action(gift_name):
    normalized = (gift_name or "").strip().lower()
    return GIFT_ACTIONS.get(normalized, "generic")


client = (
    TikTokLiveClient(unique_id=TIKTOK_USERNAME)
    if TIKTOK_USERNAME
    else None
)


if client:

    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(
            f"[LIVE] Connected @{getattr(event, 'unique_id', '')}",
            flush=True,
        )

        await broadcast({
            "type": "connect",
            "user": getattr(event, "unique_id", ""),
        })

    @client.on(RoomUserSeqEvent)
    async def on_viewers(event: RoomUserSeqEvent):
        global viewer_count

        try:
            viewer_count = max(0, int(event.total or 0))

            await broadcast({
                "type": "viewers",
                "count": viewer_count,
            })

            await broadcast_stats()

            print(f"[VIEWERS] {viewer_count}", flush=True)

        except Exception as error:
            print(f"[VIEWERS ERROR] {error}", flush=True)

    @client.on(LikeEvent)
    async def on_like(event: LikeEvent):
        global total_likes

        try:
            current_total = int(event.total or 0)

            if current_total >= total_likes:
                total_likes = current_total
            else:
                total_likes += max(0, int(event.count or 0))

            await broadcast({
                "type": "likes",
                "count": int(event.count or 0),
                "total": total_likes,
                "user": safe_user_name(getattr(event, "user", None)),
            })

            await broadcast_stats()

            print(
                f"[LIKES] +{event.count}, total={total_likes}",
                flush=True,
            )

        except Exception as error:
            print(f"[LIKES ERROR] {error}", flush=True)

    @client.on(FollowEvent)
    async def on_follow(event: FollowEvent):
        try:
            user = safe_user_name(getattr(event, "user", None))

            await broadcast({
                "type": "follow",
                "user": user,
            })

            print(f"[FOLLOW] {user}", flush=True)

        except Exception as error:
            print(f"[FOLLOW ERROR] {error}", flush=True)

    @client.on(ShareEvent)
    async def on_share(event: ShareEvent):
        try:
            user = safe_user_name(getattr(event, "user", None))
            count = max(1, int(getattr(event, "users_joined", 1) or 1))

            await broadcast({
                "type": "share",
                "user": user,
                "count": count,
            })

            print(f"[SHARE] {user}", flush=True)

        except Exception as error:
            print(f"[SHARE ERROR] {error}", flush=True)

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        global total_diamonds

        try:
            gift = getattr(event, "gift", None)

            if gift is None:
                return

            streakable = bool(getattr(gift, "streakable", False))
            streaking = bool(getattr(event, "streaking", False))

            if streakable and streaking:
                return

            name = getattr(gift, "name", None) or "هدية"
            normalized_name = name.strip().lower()

            action = gift_action(name)

            user_obj = getattr(event, "user", None)
            user = safe_user_name(user_obj)
            avatar = safe_avatar(user_obj)

            diamonds = (
                getattr(gift, "diamond_count", None)
                or GIFT_DIAMONDS.get(normalized_name, 10)
            )

            count = max(
                1,
                int(getattr(event, "repeat_count", 1) or 1),
            )

            diamonds = int(diamonds)
            total_diamonds += diamonds * count

            update_leaderboard(
                user,
                avatar,
                diamonds,
                count,
            )

            await broadcast({
                "type": "gift",
                "user": user,
                "avatar": avatar,
                "gift": name,
                "count": count,
                "diamonds": diamonds * count,
                "action": action,
            })

            await broadcast({
                "type": "leaderboard",
                "top": get_top_leaderboard(),
            })

            await broadcast_stats()

            print(
                f"[GIFT] {user}: {name} x{count} "
                f"({diamonds * count} diamonds)",
                flush=True,
            )

        except Exception as error:
            print(f"[GIFT ERROR] {error}", flush=True)

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        try:
            user = safe_user_name(getattr(event, "user", None))

            comment = (
                getattr(event, "content", None)
                or getattr(event, "comment", "")
                or ""
            )

            await broadcast({
                "type": "comment",
                "user": user,
                "text": comment,
            })

        except Exception as error:
            print(f"[COMMENT ERROR] {error}", flush=True)


async def live_runner():
    if not client:
        return

    while True:
        try:
            print(
                f"[LIVE] Connecting to @{TIKTOK_USERNAME}",
                flush=True,
            )

            await client.start()

            print("[LIVE] Connection ended.", flush=True)

        except asyncio.CancelledError:
            raise

        except Exception as error:
            print(f"[LIVE ERROR] {error}", flush=True)

        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None

    if client:
        task = asyncio.create_task(live_runner())

        print(
            f"[LIVE] Listening to @{TIKTOK_USERNAME}",
            flush=True,
        )
    else:
        print(
            "[LIVE] TIKTOK_USERNAME is not configured.",
            flush=True,
        )

    yield

    if task:
        task.cancel()

        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(lifespan=lifespan)

# عرض الصور والملفات الموجودة داخل مجلد assets
if ASSETS_DIR.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(ASSETS_DIR)),
        name="assets",
    )
else:
    print("[ASSETS ERROR] assets directory not found.", flush=True)


@app.get("/")
async def index():
    if not INDEX_FILE.exists():
        return HTMLResponse(
            "<h2>ملف index.html غير موجود</h2>",
            status_code=503,
        )

    return FileResponse(
        INDEX_FILE,
        media_type="text/html",
    )


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "tiktok": TIKTOK_USERNAME or None,
        "connected_clients": len(clients),
        "leaderboard_users": len(leaderboard),
        "diamonds": total_diamonds,
        "viewers": viewer_count,
        "likes": total_likes,
        "assets_exists": ASSETS_DIR.exists(),
        "cow_image_exists": (ASSETS_DIR / "cow.png").exists(),
    }


@app.get("/leaderboard")
async def get_leaderboard():
    return {
        "top": get_top_leaderboard(),
    }


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)

    try:
        await ws.send_text(json.dumps({
            "type": "leaderboard",
            "top": get_top_leaderboard(),
        }, ensure_ascii=False))

        await ws.send_text(json.dumps({
            "type": "stats",
            "diamonds": total_diamonds,
            "viewers": viewer_count,
            "likes": total_likes,
        }, ensure_ascii=False))

        while True:
            await ws.receive_text()

    except WebSocketDisconnect:
        pass

    except Exception as error:
        print(f"[WS ERROR] {error}", flush=True)

    finally:
        clients.discard(ws)


@app.get("/test/gift/{gift_name}")
async def test_gift(
    gift_name: str,
    user: str = "ضيف_اللايف",
    count: int = 1,
):
    global total_diamonds

    count = max(1, min(int(count), 100))
    normalized_name = gift_name.strip().lower()

    action = gift_action(gift_name)
    diamonds = GIFT_DIAMONDS.get(normalized_name, 10)

    total_diamonds += diamonds * count

    update_leaderboard(
        user,
        "",
        diamonds,
        count,
    )

    await broadcast({
        "type": "gift",
        "user": user,
        "gift": gift_name,
        "count": count,
        "diamonds": diamonds * count,
        "action": action,
    })

    await broadcast({
        "type": "leaderboard",
        "top": get_top_leaderboard(),
    })

    await broadcast_stats()

    return {
        "sent": gift_name,
        "action": action,
        "user": user,
        "count": count,
    }


@app.get("/test/comment")
async def test_comment(
    text: str = "هلا والله",
    user: str = "ضيف_اللايف",
):
    await broadcast({
        "type": "comment",
        "user": user,
        "text": text,
    })

    return {
        "sent": text,
    }


@app.get("/test/reset")
async def test_reset():
    global total_diamonds

    leaderboard.clear()
    total_diamonds = 0

    await broadcast({
        "type": "leaderboard",
        "top": [],
    })

    await broadcast_stats()

    return {
        "reset": True,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
    )

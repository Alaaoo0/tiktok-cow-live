import os
import asyncio
import json
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from dotenv import load_dotenv
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, GiftEvent, CommentEvent

load_dotenv()

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "")

app = FastAPI()
app.mount("/assets", StaticFiles(directory="assets"), name="assets")

# 🎁 قاموس الهدايا → الحركات
GIFT_ACTIONS = {
    # 💥 ضرب/إزعاج
    "rose": "hit",
    "tiktok": "hit",
    "finger heart": "hit",
    "boxing gloves": "hit",
    "punch": "hit",
    "slap": "hit",

    # 🍀 أكل البرسيم
    "banana": "eat",
    "clover": "eat",
    "برسيم": "eat",
    "شامروك": "eat",
    "shamrock": "eat",
    "corn": "eat",
    "grass": "eat",
    "hay": "eat",

    # 🍩 أكل الدونت
    "donut": "donut",
    "doughnut": "donut",
    "ice cream": "donut",
    "cookie": "donut",
    "cake": "donut",
    "candy": "donut",

    # 🌶️ فلفل حار
    "hot pepper": "pepper",
    "pepper": "pepper",
    "chili": "pepper",
    "spicy": "pepper",

    # 👑 تاج
    "crown": "crown",
    "little crown": "crown",
    "tiara": "crown",

    # 💖 حب وعناق
    "hand hearts": "hug",
    "heart": "hug",
    "love you": "hug",
    "hugs": "hug",
    "kisses": "hug",
    "friendship necklace": "hug",
    "rose heart": "hug",

    # 🎁 هدايا كبيرة (تمدد اليد بالبرسيم)
    "galaxy": "offer",
    "universe": "offer",
    "lion": "offer",
    "sports car": "offer",
    "rocket": "offer",
    "drama queen": "offer",
    "diamond": "offer",
    "gold bar": "offer",
}

# 💎 قيمة الماسات لكل هدية
GIFT_DIAMONDS = {
    "rose": 1, "tiktok": 1, "finger heart": 5, "banana": 10,
    "donut": 30, "doughnut": 30, "little crown": 50, "crown": 99,
    "hot pepper": 15, "pepper": 15, "ice cream": 10, "hand hearts": 10,
    "heart": 20, "galaxy": 1000, "universe": 5000, "lion": 29999,
    "sports car": 5000, "clover": 10, "برسيم": 10, "شامروك": 10,
    "donut": 30, "doughnut": 30,
}

def gift_action(name):
    normalized = name.strip().lower()
    return GIFT_ACTIONS.get(normalized, "generic")

client = TikTokLiveClient(unique_id=TIKTOK_USERNAME) if TIKTOK_USERNAME else None
clients = set()

async def broadcast(data: dict):
    if clients:
        message = json.dumps(data, ensure_ascii=False)
        await asyncio.gather(*(c.send_text(message) for c in clients))

if client:
    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"✅ تم الاتصال بنجاح بحساب @{TIKTOK_USERNAME}")

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        try:
            gift = getattr(event, "gift", None)
            if gift is None:
                return
            
            streakable = bool(getattr(gift, "streakable", False))
            streaking = bool(getattr(event, "streaking", False))
            if streakable and streaking:
                return

            name = getattr(gift, "name", None) or "هدية"
            action = gift_action(name)

            user_obj = getattr(event, "user", None)
            user = getattr(user_obj, "nickname", "مشاهد") if user_obj else "مشاهد"
            avatar = getattr(user_obj, "profile_picture_url", "") if user_obj else ""

            diamonds = getattr(gift, "diamond_count", None) or GIFT_DIAMONDS.get(name.strip().lower(), 10)
            count = max(1, int(getattr(event, "repeat_count", 1) or 1))
            
            await broadcast({
                "type": "gift",
                "user": user,
                "avatar": avatar,
                "gift": name,
                "count": count,
                "diamonds": int(diamonds) * count,
                "action": action,
            })
        except Exception as error:
            print(f"[GIFT ERROR] {error}", flush=True)

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        try:
            user = getattr(event.user, "nickname", "مشاهد") if hasattr(event, "user") else "مشاهد"
            comment = getattr(event, "content", "") or getattr(event, "comment", "")
            await broadcast({
                "type": "comment",
                "user": user,
                "text": comment,
            })
        except Exception as error:
            print(f"[COMMENT ERROR] {error}", flush=True)

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.remove(ws)

@app.get("/")
async def get_index():
    with open("index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

if __name__ == "__main__":
    if client:
        client.run(non_blocking=True)
    uvicorn.run(app, host="0.0.0.0", port=8000)

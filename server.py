import os
import time
import threading
import asyncio
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

app = Flask(__name__, static_folder="assets", static_url_path="/assets")

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"

DEFAULT_USERNAME = os.getenv("TIKTOK_USERNAME", "nova_scrolls").replace("@", "").strip()
ACTIVE_USERNAME = DEFAULT_USERNAME

API_KEY = (os.getenv("SIGN_API_KEY") or os.getenv("EULER_API_KEY") or "").strip()

state_lock = threading.Lock()
events_queue = []
leaderboard = {}
connected = False
current_username = ACTIVE_USERNAME
client = None

# ---------- Gift -> Action Mapping ----------
def decide_action(gift_name: str, diamond_count: int = 1) -> str:
    name = (gift_name or "").lower()

    # دونات
    if "donut" in name or "دونات" in name or "doughnut" in name:
        return "donut"

    # ضربة / تيك توك
    if any(k in name for k in ["slap", "hit", "tiktok", "ضربة", "تيك توك", "صفع"]):
        return "hit"

    # قلوب / آيس كريم -> بكاء وحزن
    if any(k in name for k in ["heart", "ice", "قلب", "قلوب", "آيس", "ايس", "كريم", "حب"]):
        return "cry"

    # وردة / موزة / برسيم / أكل
    if any(k in name for k in ["rose", "banana", "clover", "flower", "وردة", "موزة", "موز", "برسيم", "زهرة"]):
        return "eat"

    # فلفل / تاج / هدية كبيرة
    if any(k in name for k in ["pepper", "crown", "galaxy", "فلفل", "تاج", "مجرة", "أسطوري"]):
        return "offer"

    # هدايا كبيرة تلقائيًا وضع أسطوري، وإلا أكل
    if diamond_count >= 100:
        return "offer"
    return "eat"


def push_event(data: dict):
    with state_lock:
        data["id"] = f"{time.time_ns()}-{len(events_queue)}"
        events_queue.append(data)
        # منع تراكم الأحداث القديمة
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
def start_tiktok_client(username: str):
    global client, connected, current_username
    try:
        from TikTokLive import TikTokLiveClient
        from TikTokLive.events import ConnectEvent, DisconnectEvent, GiftEvent, CommentEvent
    except Exception as e:
        print("TikTokLive import error:", e)
        connected = False
        return

    current_username = username
    kwargs = {"unique_id": username}
    if API_KEY:
        kwargs["api_key"] = API_KEY

    try:
        client = TikTokLiveClient(**kwargs)
    except TypeError:
        client = TikTokLiveClient(unique_id=username)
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
            diamonds = getattr(gift, "diamond_count", 1) or 1
            repeat_count = getattr(event, "repeat_count", 1) or 1
            total_diamonds = max(1, diamonds * repeat_count)

            action = decide_action(gift_name, total_diamonds)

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
        # بدون أي كلام صوتي — فقط لو أردت بث تعليقات نصية لاحقًا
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
@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/overlay")
def overlay():
    if (BASE_DIR / "overlay.html").exists():
        return send_from_directory(BASE_DIR, "overlay.html")
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/api/assets")
def api_assets():
    if not ASSETS_DIR.exists():
        return jsonify({"assets": []})
    files = [
        f.name for f in ASSETS_DIR.iterdir()
        if f.is_file() and f.suffix.lower() in {".gif", ".png", ".webp", ".jpg", ".jpeg", ".svg"}
    ]
    return jsonify({"assets": files})


@app.route("/api/poll")
def api_poll():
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
    return jsonify({"events": events, "status": status})


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    global ACTIVE_USERNAME
    if request.method == "GET":
        return jsonify({
            "username": ACTIVE_USERNAME,
            "connected": connected
        })
    data = request.get_json(silent=True) or {}
    new_user = (data.get("username") or request.args.get("username") or "").replace("@", "").strip()
    if not new_user:
        return jsonify({"ok": False, "error": "اكتب اسم المستخدم"}), 400
    ACTIVE_USERNAME = new_user
    restart_tiktok(ACTIVE_USERNAME)
    return jsonify({"ok": True, "username": ACTIVE_USERNAME})


@app.route("/api/set-user", methods=["POST"])
def api_set_user():
    return api_config()


@app.route("/api/health")
def api_health():
    return "ok"


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    threading.Thread(target=start_tiktok_client, args=(ACTIVE_USERNAME,), daemon=True).start()
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)

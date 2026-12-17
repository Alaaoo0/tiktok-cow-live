import asyncio
import json
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from TikTokLive import TikTokLiveClient
from TikTokLive.events import CommentEvent, ConnectEvent, GiftEvent

load_dotenv()

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "").strip().lstrip("@")

GIFT_ACTIONS = {
    "rose": "hit",
    "tiktok": "hit",
    "banana": "banana",
    "donut": "crown",
    "little crown": "crown",
    "finger heart": "wipe",
    "hand hearts": "wipe",
    "ice cream": "wipe",
    "hot pepper": "pepper",
    "pepper": "pepper",
    "heart": "hug",
}

clients = set()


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
        await broadcast({
            "type": "gift",
            "user": event.user.nickname,
            "avatar": event.user.avatar_thumb.url_list[0] if event.user.avatar_thumb else "",
            "gift": name,
            "count": event.repeat_count,
            "diamonds": event.gift.diamond_count,
            "action": action,
        })

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        await broadcast({
            "type": "comment",
            "user": event.user.nickname,
            "text": event.comment,
        })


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

HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Nova Cow LIVE</title>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@700;900&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Cairo', sans-serif; }
  html, body { width: 100vw; height: 100vh; overflow: hidden; background: #3a2218; }

  .stage {
    position: relative;
    width: 100%; height: 100%;
    background:
      radial-gradient(circle at 22% 42%, rgba(255,215,130,.85) 0%, rgba(255,170,90,.25) 28%, transparent 55%),
      linear-gradient(180deg, #8b5a3c 0%, #b87b56 45%, #6e412a 100%);
    overflow: hidden;
  }
  .stage.shake { animation: camShake .45s ease; }
  @keyframes camShake {
    0%,100% { transform: translate(0,0) scale(1); }
    20% { transform: translate(-8px, 4px) scale(1.02); }
    40% { transform: translate(8px, -5px) scale(1.02); }
    60% { transform: translate(-6px, -3px) scale(1.01); }
    80% { transform: translate(6px, 4px) scale(1.01); }
  }

  /* الرف واللمبة يسار */
  .shelf {
    position: absolute; left: 2%; top: 36%; width: 22%; height: 24%;
    background: linear-gradient(180deg, #d9a066, #8f5b34);
    border-radius: 8px; box-shadow: 0 8px 20px rgba(0,0,0,.4);
  }
  .lamp-glow {
    position: absolute; left: 6%; top: 18%; width: 24vw; height: 24vw;
    border-radius: 50%;
    background: radial-gradient(circle, #ffe7a3 0%, rgba(255,200,90,.55) 40%, transparent 70%);
    filter: blur(6px); pointer-events: none;
  }
  .lamp {
    position: absolute; left: 9%; top: 20%; width: 8vw; height: 10vw;
    background: linear-gradient(180deg, #ffefc1, #f5b642);
    clip-path: polygon(20% 0%, 80% 0%, 100% 100%, 0% 100%);
    border-radius: 6px;
    box-shadow: 0 0 25px #ffd269;
  }

  /* اللوحة الذهبية فوق */
  .frame {
    position: absolute; top: 11%; left: 53%; transform: translateX(-50%);
    width: 42%; height: 15%;
    background: linear-gradient(135deg, #f7d774, #a66b14, #ffe699, #8c560c);
    padding: 6px; border-radius: 6px;
    box-shadow: 0 12px 30px rgba(0,0,0,.55), inset 0 0 8px #fff6c2;
    z-index: 4;
  }
  .canvas {
    width: 100%; height: 100%;
    background: linear-gradient(180deg, #7ec8f5 0%, #b8e4ff 52%, #67b83b 52%, #478f26 100%);
    position: relative; overflow: hidden;
    display: flex; align-items: center; justify-content: space-around;
    padding: 0 5%;
  }
  .p-cow { font-size: 3.4vw; filter: drop-shadow(0 4px 4px rgba(0,0,0,.35)); }

  /* الكرسي الوردي الفرو */
  .chair-back {
    position: absolute; bottom: 12%; left: 50%; transform: translateX(-50%);
    width: 72%; height: 52%;
    background:
      repeating-linear-gradient(90deg, rgba(255,255,255,.12) 0px, rgba(255,255,255,.12) 12px, transparent 12px, transparent 26px),
      radial-gradient(circle at 50% 20%, #ffb3c9, #f06e95 75%, #c9446c);
    border-radius: 70px 70px 30px 30px;
    box-shadow: inset 0 0 45px rgba(255,255,255,.55), 0 20px 45px rgba(0,0,0,.45);
    z-index: 2;
  }
  .chair-arm-l, .chair-arm-r {
    position: absolute; bottom: 18%; width: 24%; height: 28%;
    background: radial-gradient(circle at 40% 35%, #ffd0dd, #f27ca0 70%, #c94b72);
    border-radius: 50%;
    box-shadow: inset 0 0 25px #fff, 0 12px 25px rgba(0,0,0,.35);
    z-index: 3;
  }
  .chair-arm-l { left: 6%; }
  .chair-arm-r { right: 6%; }

  /* البقرة الرئيسية (SVG مفصّل) */
  .cow-wrap {
    position: absolute; bottom: 8%; left: 50%;
    transform: translateX(-50%);
    width: 68vw; max-width: 620px; height: 62vh;
    z-index: 5;
    transition: transform .25s ease, filter .25s ease;
    filter: drop-shadow(0 18px 24px rgba(0,0,0,.55));
  }
  .cow-wrap svg { width: 100%; height: 100%; overflow: visible; }

  /* اختياري: لو رفعت cow.png بالريبو بيظهر تلقائياً */
  .custom-cow {
    display: none;
    position: absolute; bottom: 8%; left: 50%; transform: translateX(-50%);
    height: 62vh; max-width: 90vw; object-fit: contain;
    border-radius: 24px; z-index: 5;
    filter: drop-shadow(0 18px 24px rgba(0,0,0,.5));
  }

  .cow-wrap.hit { animation: cowHit .45s; }
  .cow-wrap.banana { animation: cowBounce .6s; }
  .cow-wrap.pepper { animation: cowSpicy .32s 5; }
  .cow-wrap.crown { animation: cowCrown .9s; }
  .cow-wrap.wipe { animation: cowGentle 1.2s ease-in-out; }
  .cow-wrap.hug { animation: cowHeart .8s ease-in-out; }

  @keyframes cowHit {
    0%,100% { transform: translateX(-50%) rotate(0); }
    25% { transform: translateX(-50%) rotate(-9deg) scale(.97); }
    75% { transform: translateX(-50%) rotate(9deg) scale(.97); }
  }
  @keyframes cowBounce {
    0%,100% { transform: translateX(-50%) translateY(0); }
    50% { transform: translateX(-50%) translateY(-45px) scale(1.05); }
  }
  @keyframes cowSpicy {
    0%,100% { transform: translateX(-50%) rotate(0); filter: drop-shadow(0 18px 24px rgba(0,0,0,.55)); }
    50% { transform: translateX(-50%) rotate(5deg); filter: hue-rotate(-25deg) saturate(2.2) drop-shadow(0 0 35px #ff3b1f); }
  }
  @keyframes cowCrown {
    0%,100% { transform: translateX(-50%) scale(1); }
    50% { transform: translateX(-50%) scale(1.1); filter: drop-shadow(0 0 40px #ffd700); }
  }
  @keyframes cowGentle {
    0%,100% { transform: translateX(-50%) rotate(0); }
    50% { transform: translateX(-50%) rotate(5deg) scale(1.04); }
  }
  @keyframes cowHeart {
    0%,100% { transform: translateX(-50%) scale(1); }
    50% { transform: translateX(-50%) scale(1.08); }
  }

  /* قائمة الهدايا يسار مثل الصورة */
  .gift-menu {
    position: absolute; left: 2.5%; top: 15%; z-index: 15;
    display: flex; flex-direction: column; gap: 1.6vh;
    width: 34%;
  }
  .gift-btn {
    background: rgba(70, 40, 45, .55);
    backdrop-filter: blur(8px);
    border-radius: 40px;
    padding: 1vh 1.4vw;
    display: flex; align-items: center; justify-content: space-between;
    color: #fff; font-weight: 900; font-size: clamp(12px, 2.3vw, 22px);
    box-shadow: 0 6px 15px rgba(0,0,0,.35);
    border: 1px solid rgba(255,255,255,.15);
  }
  .gift-btn .price {
    display: flex; flex-direction: column; align-items: center; font-size: .75em;
    color: #ffe28a;
  }
  .gift-btn .ico { font-size: 1.35em; }

  /* تنبيهات الهدايا والتعليقات وسط/أسفل */
  .alerts {
    position: absolute; bottom: 24%; right: 3%; z-index: 20;
    display: flex; flex-direction: column-reverse; gap: 1vh;
    width: 52%;
  }
  .alert {
    background: rgba(0,0,0,.72); color: #fff;
    padding: 1.2vh 1.6vw; border-radius: 30px;
    font-size: clamp(13px, 2.4vw, 22px); font-weight: 900;
    border: 2px solid #ff4d8d;
    animation: popIn .3s ease;
    text-align: right;
  }
  @keyframes popIn {
    from { opacity: 0; transform: translateY(20px) scale(.9); }
    to { opacity: 1; transform: translateY(0) scale(1); }
  }

  .comments {
    position: absolute; bottom: 4%; right: 3%; z-index: 20;
    width: 65%; display: flex; flex-direction: column-reverse; gap: .8vh;
  }
  .comment {
    background: rgba(25,15,20,.62); color: #fff;
    padding: .9vh 1.5vw; border-radius: 24px;
    font-size: clamp(12px, 2.2vw, 20px);
    text-align: right;
  }

  /* طبقة الجزيئات والمؤثرات */
  .fx-layer {
    position: absolute; inset: 0; pointer-events: none; z-index: 30; overflow: hidden;
  }
  .fx-item {
    position: absolute; font-size: 42px;
    animation: flyUp 1.4s ease-out forwards;
  }
  @keyframes flyUp {
    0% { opacity: 1; transform: translateY(0) scale(.6) rotate(0); }
    100% { opacity: 0; transform: translateY(-220px) scale(1.5) rotate(25deg); }
  }
  .tear {
    position: absolute; width: 12px; height: 18px;
    background: #7fd3ff; border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%;
    animation: tearDrop 1.2s ease-in forwards;
  }
  @keyframes tearDrop {
    0% { opacity: 1; transform: translateY(0) scale(.6); }
    100% { opacity: 0; transform: translateY(180px) scale(1.2); }
  }
</style>
</head>
<body>
<div id="stage" class="stage">

  <div class="lamp-glow"></div>
  <div class="shelf"></div>
  <div class="lamp"></div>

  <!-- اللوحة الفوقية -->
  <div class="frame">
    <div class="canvas">
      <span class="p-cow">🐄</span>
      <span class="p-cow" style="font-size:4.2vw">🐄</span>
      <span class="p-cow">🐄</span>
    </div>
  </div>

  <!-- الكرسي الوردي -->
  <div class="chair-back"></div>
  <div class="chair-arm-l"></div>
  <div class="chair-arm-r"></div>

  <!-- البقرة الرئيسية SVG مفصلة -->
  <div id="cow" class="cow-wrap">
    <svg viewBox="0 0 400 420" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <radialGradient id="fur" cx="50%" cy="35%" r="65%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="70%" stop-color="#f3efe9"/>
          <stop offset="100%" stop-color="#d5ccc0"/>
        </radialGradient>
        <linearGradient id="horn" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#f6d98b"/>
          <stop offset="100%" stop-color="#8c5e1c"/>
        </linearGradient>
      </defs>

      <!-- جسم البقرة -->
      <ellipse cx="200" cy="330" rx="155" ry="130" fill="url(#fur)"/>
      <!-- بقع سوداء على الجسم -->
      <path d="M70,260 C110,220 160,240 150,310 C140,370 60,360 55,310 Z" fill="#1d1d1f"/>
      <path d="M290,240 C340,230 370,285 345,335 C320,385 255,350 265,290 Z" fill="#1d1d1f"/>
      <path d="M185,350 C215,335 245,360 235,400 C220,425 175,415 170,380 Z" fill="#1d1d1f"/>

      <!-- الرأس -->
      <path d="M80,120 C85,30 315,30 320,120 C335,220 285,295 200,295 C115,295 65,220 80,120 Z" fill="url(#fur)" stroke="#d0c6b8" stroke-width="3"/>

      <!-- بقعة سوداء على العين اليمين والرأس -->
      <path d="M80,140 C65,85 120,45 165,55 C185,95 165,175 130,205 C95,225 72,185 80,140 Z" fill="#18181a"/>
      <path d="M200,55 C255,45 325,85 315,155 C295,190 250,165 230,135 C205,110 185,75 200,55 Z" fill="#18181a"/>

      <!-- القرون -->
      <path d="M105,55 C95,15 120,-5 140,10 C130,25 130,40 135,55 Z" fill="url(#horn)"/>
      <path d="M295,55 C305,15 280,-5 260,10 C270,25 270,40 265,55 Z" fill="url(#horn)"/>

      <!-- الأذنين -->
      <ellipse cx="78" cy="112" rx="48" ry="24" transform="rotate(-18 78 112)" fill="#18181a"/>
      <ellipse cx="78" cy="112" rx="30" ry="13" transform="rotate(-18 78 112)" fill="#ffb3c1"/>
      <ellipse cx="322" cy="112" rx="48" ry="24" transform="rotate(18 322 112)" fill="#18181a"/>
      <ellipse cx="322" cy="112" rx="30" ry="13" transform="rotate(18 322 112)" fill="#ffb3c1"/>

      <!-- الحلق الذهبي -->
      <circle cx="82" cy="175" r="14" fill="none" stroke="#ffd86b" stroke-width="5"/>
      <circle cx="318" cy="175" r="14" fill="none" stroke="#ffd86b" stroke-width="5"/>

      <!-- العيون الكبيرة مع الرموش -->
      <g>
        <ellipse cx="142" cy="148" rx="30" ry="34" fill="#fff"/>
        <ellipse cx="142" cy="148" rx="20" ry="24" fill="#2b1810"/>
        <circle cx="135" cy="138" r="7" fill="#fff"/>
        <path d="M108,130 L95,118 M116,118 L108,104 M130,113 L128,96 M148,113 L152,96 M165,118 L175,104" stroke="#111" stroke-width="4" stroke-linecap="round"/>
      </g>
      <g>
        <ellipse cx="258" cy="148" rx="30" ry="34" fill="#fff"/>
        <ellipse cx="258" cy="148" rx="20" ry="24" fill="#2b1810"/>
        <circle cx="251" cy="138" r="7" fill="#fff"/>
        <path d="M292,130 L305,118 M284,118 L292,104 M270,113 L272,96 M252,113 L248,96 M235,118 L225,104" stroke="#111" stroke-width="4" stroke-linecap="round"/>
      </g>

      <!-- الأنف والفم الوردي -->
      <ellipse cx="200" cy="240" rx="76" ry="48" fill="#f7c4bc" stroke="#d59c94" stroke-width="3"/>
      <ellipse cx="172" cy="232" rx="14" ry="10" transform="rotate(-15 172 232)" fill="#3a2220"/>
      <ellipse cx="228" cy="232" rx="14" ry="10" transform="rotate(15 228 232)" fill="#3a2220"/>
      <path d="M165,262 Q200,282 235,262" fill="none" stroke="#a86860" stroke-width="4" stroke-linecap="round"/>
    </svg>
  </div>

  <!-- لوحة صورة اختيارية cow.png -->
  <img id="customCow" class="custom-cow" src="/cow.png" alt="" onload="useCustomCow()" onerror="this.style.display='none'" />

  <!-- قائمة الهدايا يسار -->
  <div class="gift-menu">
    <div class="gift-btn"><span>اضربها</span><span class="ico">🌹</span></div>
    <div class="gift-btn"><span>الشريرة</span><span class="ico">💖</span></div>
    <div class="gift-btn"><span>امسح دموعي</span><span class="price"><span>🫧</span><span>240</span></span></div>
    <div class="gift-btn"><span>اكلها موزة</span><span class="price"><span>🍌</span><span>100</span></span></div>
    <div class="gift-btn"><span>اكلها فلفل</span><span class="price"><span>🌶️</span><span>0</span></span></div>
    <div class="gift-btn"><span>البسها تاج</span><span class="ico">👑</span></div>
    <div class="gift-btn"><span>لحظة الحنانة</span><span class="ico">💖</span></div>
  </div>

  <div id="alerts" class="alerts"></div>
  <div id="comments" class="comments"></div>
  <div id="fx" class="fx-layer"></div>
</div>

<script>
  const stage = document.getElementById('stage');
  const cow = document.getElementById('cow');
  const customCow = document.getElementById('customCow');
  const alerts = document.getElementById('alerts');
  const comments = document.getElementById('comments');
  const fx = document.getElementById('fx');

  function useCustomCow() {
    customCow.style.display = 'block';
    cow.style.display = 'none';
  }

  const LABELS = {
    hit:    (u) => `🌹 ${u} ضربها!`,
    banana: (u) => `🍌 ${u} أكلها موزة!`,
    pepper: (u) => `🌶️ ${u} أكلها فلفل!`,
    crown:  (u) => `👑 ${u} لبّسها تاج!`,
    wipe:   (u) => `💧 ${u} مسح دموعها!`,
    hug:    (u) => `💖 ${u} لحظة الحنانة!`,
    generic:(u, g) => `🎁 ${u} أرسل ${g}`
  };

  function spawnFX(action) {
    const emojis = { hit: ['🌹','💥','💢'], banana: ['🍌','✨'], pepper: ['🌶️','🔥'], crown: ['👑','✨'], wipe: ['💧','🫧'], hug: ['💖','💕'], generic: ['🎁','✨'] };
    const list = emojis[action] || emojis.generic;
    for (let i = 0; i < 7; i++) {
      const el = document.createElement('div');
      el.className = 'fx-item';
      el.textContent = list[Math.floor(Math.random() * list.length)];
      el.style.left = (25 + Math.random() * 50) + '%';
      el.style.bottom = (25 + Math.random() * 20) + '%';
      el.style.animationDelay = (i * 0.06) + 's';
      fx.appendChild(el);
      setTimeout(() => el.remove(), 1600);
    }
    if (action === 'wipe') {
      for (let i = 0; i < 6; i++) {
        const t = document.createElement('div');
        t.className = 'tear';
        t.style.left = (42 + Math.random() * 16) + '%';
        t.style.bottom = '45%';
        t.style.animationDelay = (i * 0.1) + 's';
        fx.appendChild(t);
        setTimeout(() => t.remove(), 1600);
      }
    }
  }

  function playAction(action) {
    const target = customCow.style.display === 'block' ? customCow : cow;
    cow.className = 'cow-wrap';
    if (action === 'hit') {
      stage.classList.remove('shake'); void stage.offsetWidth; stage.classList.add('shake');
    }
    void cow.offsetWidth;
    cow.classList.add(action === 'generic' ? 'banana' : action);
    setTimeout(() => { cow.className = 'cow-wrap'; }, 1400);
    spawnFX(action);
  }

  function addAlert(text) {
    const div = document.createElement('div');
    div.className = 'alert';
    div.textContent = text;
    alerts.appendChild(div);
    setTimeout(() => div.remove(), 5000);
  }

  function addComment(user, text) {
    const div = document.createElement('div');
    div.className = 'comment';
    div.textContent = `${user}: ${text}`;
    comments.appendChild(div);
    while (comments.children.length > 6) comments.firstChild.remove();
  }

  const WS_URL = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
  let ws;
  function connect() {
    ws = new WebSocket(WS_URL);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'gift') {
        const fn = LABELS[data.action] || LABELS.generic;
        addAlert(fn(data.user, data.gift));
        playAction(data.action || 'generic');
      }
      if (data.type === 'comment') {
        addComment(data.user, data.text);
      }
    };
    ws.onclose = () => setTimeout(connect, 2000);
    ws.onerror = () => ws.close();
  }
  connect();
</script>
</body>
</html>
"""


@app.get("/")
async def index():
    return HTMLResponse(HTML)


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


@app.get("/test/gift/{gift_name}")
async def test_gift(gift_name: str, user: str = "TestUser"):
    action = GIFT_ACTIONS.get(gift_name.lower(), "generic")
    await broadcast({"type": "gift", "user": user, "gift": gift_name, "count": 1, "action": action})
    return {"sent": gift_name, "action": action}


@app.get("/test/comment")
async def test_comment(text: str = "هلا والله", user: str = "TestUser"):
    await broadcast({"type": "comment", "user": user, "text": text})
    return {"sent": text}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))

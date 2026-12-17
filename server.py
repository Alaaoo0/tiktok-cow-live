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
    "finger heart": "hit",
    "banana": "banana",
    "hot pepper": "pepper",
    "pepper": "pepper",
    "chili": "pepper",
    "donut": "crown",
    "little crown": "crown",
    "crown": "crown",
    "ice cream": "wipe",
    "hand hearts": "wipe",
    "perfume": "wipe",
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

HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
<title>🐮 تحدي البقرة التفاعلي</title>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@700;900&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Cairo', sans-serif; user-select: none; -webkit-tap-highlight-color: transparent; }
  html, body { width: 100vw; height: 100dvh; overflow: hidden; background: #1a0d08; }
  body.clean { cursor: none; }
  body.clean .quick-bar.hidden { opacity: 0; pointer-events: none; }

  .stage { position: relative; width: 100%; height: 100%; overflow: hidden; background: #2a150c; }

  .bg-ai {
    position: absolute; inset: 0; width: 100%; height: 100%;
    object-fit: cover; z-index: 1;
    filter: saturate(1.15) contrast(1.06) brightness(1.02);
  }
  .bg-fallback {
    position: absolute; inset: 0; z-index: 0;
    background:
      radial-gradient(circle at 20% 40%, rgba(255,220,130,.9) 0%, rgba(255,160,60,.28) 32%, transparent 58%),
      radial-gradient(circle at 50% 72%, #ff7ca3 0%, #d94f7c 38%, #5c2e21 85%),
      linear-gradient(180deg, #6b402b 0%, #a56c49 45%, #3d2014 100%);
  }
  .warm-glow {
    position: absolute; inset: 0; z-index: 2; pointer-events: none;
    background: radial-gradient(circle at 18% 36%, rgba(255,230,150,.38), transparent 45%);
    mix-blend-mode: screen;
  }
  .vignette {
    position: absolute; inset: 0; z-index: 18; pointer-events: none;
    box-shadow: inset 0 0 110px rgba(0,0,0,.72);
    transition: box-shadow .25s ease;
  }
  .vignette.hit { box-shadow: inset 0 0 160px rgba(255,20,40,.85); }
  .vignette.pepper { box-shadow: inset 0 0 190px rgba(255,70,0,.95); }
  .vignette.crown { box-shadow: inset 0 0 180px rgba(255,215,0,.85); }
  .vignette.hug { box-shadow: inset 0 0 170px rgba(255,60,150,.85); }
  .vignette.fever { box-shadow: inset 0 0 220px rgba(255,0,110,.95); }

  .camera {
    position: absolute; inset: 0; z-index: 3;
    transition: transform .18s cubic-bezier(.2,.9,.3,1.2);
    transform-origin: center center;
  }
  .camera.shake { animation: camShake .45s ease; }
  .camera.fever-zoom { transform: scale(1.06); }
  @keyframes camShake {
    0%,100% { transform: translate(0,0) scale(1); }
    15% { transform: translate(-12px, 6px) scale(1.03) rotate(-.6deg); }
    35% { transform: translate(12px, -8px) scale(1.03) rotate(.6deg); }
    55% { transform: translate(-9px, -5px) scale(1.02); }
    75% { transform: translate(9px, 6px) scale(1.02); }
  }

  .frame {
    position: absolute; top: 15.5%; left: 54%; transform: translateX(-50%);
    width: 40%; height: 15%;
    background: linear-gradient(135deg, #fff2b2, #d49b2a 30%, #7d4c07 60%, #ffdf80 90%);
    padding: 6px; border-radius: 5px; z-index: 6;
    box-shadow: 0 14px 35px rgba(0,0,0,.7), inset 0 0 8px #fff8d6;
  }
  .frame-inner {
    width: 100%; height: 100%; overflow: hidden; position: relative; border-radius: 2px;
  }
  .frame-inner svg { width: 100%; height: 100%; display: block; }

  .pink-chair {
    position: absolute; bottom: 4%; left: 50%; transform: translateX(-50%);
    width: 88vw; max-width: 720px; height: 58vh;
    background:
      radial-gradient(circle at 50% 18%, rgba(255,220,232,.9), rgba(255,135,172,.85) 45%, rgba(205,75,115,.9) 85%),
      repeating-radial-gradient(circle at 30% 30%, rgba(255,255,255,.14) 0, rgba(255,255,255,.14) 3px, transparent 4px, transparent 10px);
    border-radius: 90px 90px 40px 40px;
    box-shadow: inset 0 0 55px rgba(255,255,255,.55), 0 20px 50px rgba(0,0,0,.6);
    z-index: 3;
  }

  .cow-container {
    position: absolute; bottom: 5%; left: 50%; transform: translateX(-50%);
    width: 82vw; max-width: 660px; height: 68vh;
    z-index: 7; pointer-events: auto; cursor: pointer;
    transition: transform .22s cubic-bezier(.2,.9,.3,1.3), filter .22s ease;
    filter: drop-shadow(0 20px 26px rgba(0,0,0,.75));
    display: flex; align-items: flex-end; justify-content: center;
  }
  #cowSvg { width: 100%; height: 100%; overflow: visible; }

  .eye-lid {
    transform-origin: center;
    animation: blinkEyes 4.2s infinite;
  }
  @keyframes blinkEyes {
    0%, 92%, 100% { transform: scaleY(1); }
    95%, 97% { transform: scaleY(0.08); }
  }

  .cow-container.idle { animation: breathe 3.2s ease-in-out infinite; }
  @keyframes breathe {
    0%,100% { transform: translateX(-50%) scale(1); }
    50% { transform: translateX(-50%) scale(1.018) translateY(-4px); }
  }
  .cow-container.hit { animation: cowHit .48s ease; }
  .cow-container.banana { animation: cowBanana .65s ease; }
  .cow-container.pepper { animation: cowPepper .34s 6; }
  .cow-container.crown { animation: cowCrown 1.1s ease; }
  .cow-container.wipe { animation: cowWipe 1.3s ease; }
  .cow-container.hug { animation: cowHug 1s ease; }
  .cow-container.fever { animation: cowFever .9s ease; }

  @keyframes cowHit {
    0%,100% { transform: translateX(-50%) rotate(0) scale(1); }
    20% { transform: translateX(-50%) rotate(-12deg) scale(.95) translateX(-16px); }
    50% { transform: translateX(-50%) rotate(10deg) scale(.96) translateX(14px); }
    80% { transform: translateX(-50%) rotate(-5deg) scale(1.02); }
  }
  @keyframes cowBanana {
    0%,100% { transform: translateX(-50%) translateY(0) scale(1); }
    30% { transform: translateX(-50%) translateY(-35px) scale(1.06) rotate(-3deg); }
    65% { transform: translateX(-50%) translateY(-15px) scale(1.03) rotate(3deg); }
  }
  @keyframes cowPepper {
    0%,100% { transform: translateX(-50%) rotate(0); filter: drop-shadow(0 18px 24px rgba(0,0,0,.7)); }
    50% { transform: translateX(-50%) rotate(6deg) translateY(-12px) scale(1.04); filter: hue-rotate(-25deg) saturate(2.4) drop-shadow(0 0 45px #ff4a00); }
  }
  @keyframes cowCrown {
    0%,100% { transform: translateX(-50%) scale(1); }
    35% { transform: translateX(-50%) scale(1.09) translateY(-10px); filter: drop-shadow(0 0 45px #ffd700) brightness(1.1); }
    70% { transform: translateX(-50%) scale(1.05); }
  }
  @keyframes cowWipe {
    0%,100% { transform: translateX(-50%) rotate(0); }
    30% { transform: translateX(-50%) rotate(8deg) translateY(6px) scale(1.02); }
    65% { transform: translateX(-50%) rotate(-6deg) translateY(4px); }
  }
  @keyframes cowHug {
    0%,100% { transform: translateX(-50%) scale(1); }
    50% { transform: translateX(-50%) scale(1.11) translateY(-12px); filter: drop-shadow(0 0 40px #ff5ca8); }
  }
  @keyframes cowFever {
    0%,100% { transform: translateX(-50%) scale(1) rotate(0); }
    25% { transform: translateX(-50%) scale(1.14) rotate(-5deg); filter: drop-shadow(0 0 55px #ff00aa) saturate(1.8); }
    75% { transform: translateX(-50%) scale(1.14) rotate(5deg); filter: drop-shadow(0 0 55px #00e5ff) saturate(1.8); }
  }

  .crown-3d {
    position: absolute; top: 1%; left: 50%; transform: translateX(-50%) translateY(-120px) scale(.4);
    font-size: clamp(60px, 14vw, 130px); z-index: 12; opacity: 0;
    filter: drop-shadow(0 0 25px #ffd700) drop-shadow(0 8px 10px rgba(0,0,0,.6));
    pointer-events: none;
  }
  .crown-3d.show { animation: crownDrop 2.8s ease forwards; }
  @keyframes crownDrop {
    0% { opacity: 0; transform: translateX(-50%) translateY(-180px) scale(.4) rotate(-15deg); }
    25% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1.1) rotate(0); }
    40% { transform: translateX(-50%) translateY(-8px) scale(1.02); }
    85% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1.04); }
    100% { opacity: 0; transform: translateX(-50%) translateY(-20px) scale(.9); }
  }

  .svg-crown {
    position: absolute; top: 3%; left: 50%; transform: translateX(-50%);
    width: 28%; z-index: 10; opacity: 0; transition: opacity .25s, transform .25s;
    pointer-events: none;
  }
  .svg-crown.show { opacity: 1; transform: translateX(-50%) translateY(-12px) scale(1.08); }

  .top-hud {
    position: absolute; top: 0; left: 0; right: 0; z-index: 25;
    padding: 10px 14px;
    background: linear-gradient(180deg, rgba(0,0,0,.68), transparent);
    display: flex; align-items: center; justify-content: space-between;
    color: #fff;
  }
  .live-badge {
    display: flex; align-items: center; gap: 6px;
    background: linear-gradient(90deg, #ff2a55, #ff6b00);
    padding: 4px 10px; border-radius: 8px; font-weight: 900; font-size: clamp(11px, 2.2vw, 16px);
    box-shadow: 0 0 15px rgba(255,42,85,.7);
  }
  .live-dot { width: 8px; height: 8px; background: #fff; border-radius: 50%; animation: blink 1s infinite; }
  @keyframes blink { 50% { opacity: .25; } }
  .viewer-pill {
    background: rgba(0,0,0,.45); backdrop-filter: blur(6px);
    padding: 4px 12px; border-radius: 20px; font-size: clamp(11px, 2.2vw, 15px);
    display: flex; align-items: center; gap: 8px; border: 1px solid rgba(255,255,255,.15);
  }

  .stats-box {
    position: absolute; top: 52px; right: 10px; z-index: 24;
    display: flex; flex-direction: column; gap: 5px; width: 40%;
  }
  .stat-row {
    background: rgba(15,8,12,.66); backdrop-filter: blur(6px);
    border-radius: 14px; padding: 4px 9px; color: #fff;
    border: 1px solid rgba(255,255,255,.12);
  }
  .stat-label {
    display: flex; justify-content: space-between;
    font-size: clamp(9px, 1.8vw, 13px); font-weight: 900; margin-bottom: 2px;
  }
  .bar-bg { width: 100%; height: 6px; background: rgba(255,255,255,.15); border-radius: 6px; overflow: hidden; }
  .bar-fill { height: 100%; width: 70%; border-radius: 6px; transition: width .35s ease; }
  #moodFill { background: linear-gradient(90deg, #00e676, #ffea00, #ff4081); }
  #spiceFill { background: linear-gradient(90deg, #ffab00, #ff3d00, #ff0055); width: 10%; }

  .leaderboard-box {
    position: absolute; top: 132px; right: 10px; z-index: 24;
    width: 40%;
    background: linear-gradient(160deg, rgba(35,18,26,.84), rgba(15,8,12,.88));
    backdrop-filter: blur(8px);
    border-radius: 16px; padding: 6px 9px;
    border: 1px solid rgba(255,215,107,.4);
    box-shadow: 0 10px 25px rgba(0,0,0,.45);
    color: #fff;
  }
  .lb-title {
    font-size: clamp(10px, 1.9vw, 14px); font-weight: 900; color: #ffd86b;
    display: flex; justify-content: space-between; align-items: center;
    margin-bottom: 4px; border-bottom: 1px solid rgba(255,215,107,.2); padding-bottom: 3px;
  }
  .lb-row {
    display: flex; align-items: center; justify-content: space-between;
    gap: 4px; padding: 2px 0; font-size: clamp(9px, 1.7vw, 12px);
    font-weight: 700; border-bottom: 1px dashed rgba(255,255,255,.08);
  }
  .lb-row:last-child { border-bottom: none; }
  .lb-left { display: flex; align-items: center; gap: 4px; min-width: 0; }
  .lb-rank { font-size: 1.1em; width: 18px; text-align: center; flex-shrink: 0; }
  .lb-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 13vw; color: #fff; }
  .lb-diamonds { color: #7df9ff; font-weight: 900; font-size: .9em; flex-shrink: 0; }

  .combo-badge {
    position: absolute; top: 39%; right: 14px; z-index: 25;
    font-size: clamp(18px, 4.5vw, 36px); font-weight: 900; color: #ffea00;
    text-shadow: 0 0 18px #ff3d00, 0 3px 6px #000;
    opacity: 0; transform: scale(.5); transition: all .25s cubic-bezier(.2,1.4,.4,1);
    pointer-events: none;
  }
  .combo-badge.show { opacity: 1; transform: scale(1.15) rotate(-6deg); }
  .combo-badge.fever { color: #fff; text-shadow: 0 0 25px #ff00aa, 0 0 45px #00e5ff; }

  .gift-menu {
    position: absolute; left: 8px; top: 21%; z-index: 24;
    display: flex; flex-direction: column; gap: 7px; width: 38%;
  }
  .gift-btn {
    background: linear-gradient(135deg, rgba(90,45,55,.78), rgba(45,22,32,.85));
    backdrop-filter: blur(8px);
    border-radius: 30px; padding: 6px 11px;
    display: flex; align-items: center; justify-content: space-between;
    color: #fff; font-weight: 900; font-size: clamp(11px, 2.1vw, 16px);
    box-shadow: 0 6px 16px rgba(0,0,0,.45), inset 0 1px 0 rgba(255,255,255,.22);
    border: 1px solid rgba(255,220,180,.25);
    cursor: pointer; transition: transform .12s ease, background .2s;
  }
  .gift-btn:active { transform: scale(.94); background: rgba(255,80,130,.55); }
  .gift-btn .price {
    display: flex; flex-direction: column; align-items: center;
    font-size: .72em; color: #ffe28a; line-height: 1.1;
  }
  .gift-btn .ico { font-size: 1.35em; filter: drop-shadow(0 2px 4px rgba(0,0,0,.5)); }

  .alerts {
    position: absolute; bottom: 22%; right: 10px; z-index: 26;
    display: flex; flex-direction: column-reverse; gap: 7px;
    width: 54%; pointer-events: none;
  }
  .alert {
    background: linear-gradient(90deg, rgba(255,45,110,.9), rgba(45,15,45,.9));
    color: #fff; padding: 7px 13px; border-radius: 28px;
    font-size: clamp(12px, 2.2vw, 18px); font-weight: 900;
    border: 2px solid #ffd86b;
    box-shadow: 0 8px 24px rgba(0,0,0,.5), 0 0 18px rgba(255,70,130,.5);
    animation: popIn .28s cubic-bezier(.2,1.4,.4,1);
    display: flex; align-items: center; gap: 7px; justify-content: flex-end;
  }
  .alert img { width: 24px; height: 24px; border-radius: 50%; border: 1px solid #fff; }
  @keyframes popIn {
    from { opacity: 0; transform: translateX(-40px) scale(.85); }
    to { opacity: 1; transform: translateX(0) scale(1); }
  }

  .comments {
    position: absolute; bottom: 3.5%; right: 8px; z-index: 26;
    width: 66%; display: flex; flex-direction: column-reverse; gap: 5px;
    pointer-events: none;
  }
  .comment {
    background: rgba(18,10,15,.68); backdrop-filter: blur(4px);
    color: #fff; padding: 5px 13px; border-radius: 22px;
    font-size: clamp(11px, 2vw, 16px); text-align: right;
    border: 1px solid rgba(255,255,255,.1);
  }

  #fxCanvas { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 22; pointer-events: none; }

  .quick-bar {
    position: absolute; bottom: 2%; left: 8px; z-index: 28;
    display: flex; gap: 5px; flex-wrap: wrap;
    transition: opacity .4s ease;
  }
  .mini-btn {
    background: rgba(0,0,0,.7); color: #fff; border: 1px solid rgba(255,255,255,.25);
    border-radius: 20px; padding: 5px 9px; font-size: clamp(10px, 1.8vw, 13px);
    font-weight: 900; cursor: pointer; backdrop-filter: blur(6px);
  }
  .mini-btn:active { transform: scale(.92); }
  .mini-btn.off { opacity: .55; }

  .flash { position: absolute; inset: 0; z-index: 29; pointer-events: none; background: #fff; opacity: 0; transition: opacity .12s ease; }
</style>
</head>
<body>

<div id="stage" class="stage">
  <div class="bg-fallback"></div>
  <img id="bgAi" class="bg-ai" alt="" />

  <div class="warm-glow"></div>
  <div id="vignette" class="vignette"></div>
  <div id="flash" class="flash"></div>

  <div class="top-hud" ondblclick="toggleQuickBar()">
    <div class="live-badge"><span class="live-dot"></span> تحدي البقرة 🐮</div>
    <div class="viewer-pill">
      <span>👁️ <b id="viewers">242</b></span>
      <span>💎 <b id="diamonds">0</b></span>
    </div>
  </div>

  <div class="stats-box">
    <div class="stat-row">
      <div class="stat-label"><span>💖 المزاج</span><span id="moodVal">85%</span></div>
      <div class="bar-bg"><div id="moodFill" class="bar-fill"></div></div>
    </div>
    <div class="stat-row">
      <div class="stat-label"><span>🌶️ الحرارة</span><span id="spiceVal">0%</span></div>
      <div class="bar-bg"><div id="spiceFill" class="bar-fill"></div></div>
    </div>
  </div>

  <div id="leaderboard" class="leaderboard-box">
    <div class="lb-title"><span>🏆 أقوى الداعمين</span><span>💎</span></div>
    <div id="lbList">
      <div style="font-size:11px; opacity:.65; text-align:center; padding:5px 0;">لسا ما في هدايا...</div>
    </div>
  </div>

  <div id="comboBadge" class="combo-badge">COMBO x2</div>

  <div id="camera" class="camera">
    <div class="frame">
      <div class="frame-inner">
        <svg viewBox="0 0 400 150" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#6ec4f7"/>
              <stop offset="100%" stop-color="#c8ecff"/>
            </linearGradient>
            <linearGradient id="grass" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#6cc23f"/>
              <stop offset="100%" stop-color="#3b7e18"/>
            </linearGradient>
          </defs>
          <rect width="400" height="150" fill="url(#sky)"/>
          <rect y="82" width="400" height="68" fill="url(#grass)"/>
          <g transform="translate(40,55) scale(0.9)">
            <ellipse cx="45" cy="55" rx="36" ry="24" fill="#fff"/>
            <path d="M15,45 Q30,30 45,48 Q30,65 15,58 Z" fill="#1a1a1a"/>
            <path d="M55,38 Q78,42 74,62 Q58,68 52,52 Z" fill="#b84a2a"/>
            <ellipse cx="28" cy="32" rx="16" ry="14" fill="#fff"/>
            <ellipse cx="20" cy="30" rx="7" ry="6" fill="#1a1a1a"/>
            <ellipse cx="32" cy="40" rx="8" ry="5" fill="#ffb6c1"/>
            <path d="M16,18 L8,4 L24,12 Z" fill="#e6c27a"/>
            <path d="M38,18 L46,4 L30,12 Z" fill="#e6c27a"/>
          </g>
          <g transform="translate(160,48) scale(1.05)">
            <ellipse cx="45" cy="55" rx="36" ry="24" fill="#fff"/>
            <path d="M10,42 Q25,28 42,48 Q25,68 10,58 Z" fill="#1a1a1a"/>
            <path d="M52,36 Q76,42 72,64 Q56,68 50,50 Z" fill="#1a1a1a"/>
            <ellipse cx="30" cy="32" rx="17" ry="14" fill="#fff"/>
            <ellipse cx="22" cy="30" rx="7" ry="6" fill="#1a1a1a"/>
            <ellipse cx="35" cy="40" rx="9" ry="5.5" fill="#ffb6c1"/>
            <path d="M18,17 L10,2 L26,11 Z" fill="#e6c27a"/>
            <path d="M42,17 L50,2 L34,11 Z" fill="#e6c27a"/>
          </g>
          <g transform="translate(285,58) scale(0.85)">
            <ellipse cx="45" cy="55" rx="36" ry="24" fill="#fff"/>
            <path d="M15,45 Q30,30 45,48 Q30,65 15,58 Z" fill="#8f2d14"/>
            <path d="M55,38 Q78,42 74,62 Q58,68 52,52 Z" fill="#b84a2a"/>
            <ellipse cx="28" cy="32" rx="16" ry="14" fill="#fff"/>
            <ellipse cx="20" cy="30" rx="7" ry="6" fill="#8f2d14"/>
            <ellipse cx="32" cy="40" rx="8" ry="5" fill="#ffb6c1"/>
            <path d="M16,18 L8,4 L24,12 Z" fill="#e6c27a"/>
            <path d="M38,18 L46,4 L30,12 Z" fill="#e6c27a"/>
          </g>
        </svg>
      </div>
    </div>

    <div class="pink-chair"></div>

    <div id="cow" class="cow-container idle">
      <svg id="svgCrown" class="svg-crown" viewBox="0 0 200 130" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="cg" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#fff4a3"/>
            <stop offset="50%" stop-color="#ffd700"/>
            <stop offset="100%" stop-color="#b87a00"/>
          </linearGradient>
        </defs>
        <path d="M20,110 L10,35 L60,70 L100,15 L140,70 L190,35 L180,110 Z" fill="url(#cg)" stroke="#fff8c4" stroke-width="4"/>
        <circle cx="100" cy="15" r="10" fill="#ff2a55"/>
        <circle cx="10" cy="35" r="8" fill="#00e5ff"/>
        <circle cx="190" cy="35" r="8" fill="#00e5ff"/>
        <rect x="22" y="95" width="156" height="18" rx="6" fill="#fff0a0" stroke="#a66b00" stroke-width="3"/>
      </svg>

      <svg id="cowSvg" viewBox="0 0 440 470" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id="whiteFur" cx="46%" cy="30%" r="70%">
            <stop offset="0%" stop-color="#ffffff"/>
            <stop offset="55%" stop-color="#f6f3ee"/>
            <stop offset="85%" stop-color="#e3dcd2"/>
            <stop offset="100%" stop-color="#c2b7a8"/>
          </radialGradient>
          <radialGradient id="blackFur" cx="40%" cy="35%" r="68%">
            <stop offset="0%" stop-color="#38383c"/>
            <stop offset="45%" stop-color="#1b1b1e"/>
            <stop offset="100%" stop-color="#09090a"/>
          </radialGradient>
          <radialGradient id="snoutG" cx="50%" cy="38%" r="62%">
            <stop offset="0%" stop-color="#ffdcd6"/>
            <stop offset="65%" stop-color="#f4aea6"/>
            <stop offset="100%" stop-color="#c4736b"/>
          </radialGradient>
          <linearGradient id="hornG" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#fce4a6"/>
            <stop offset="55%" stop-color="#d4a14c"/>
            <stop offset="100%" stop-color="#70450c"/>
          </linearGradient>
          <linearGradient id="goldChain" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#9c6c12"/>
            <stop offset="35%" stop-color="#ffe885"/>
            <stop offset="65%" stop-color="#f4c430"/>
            <stop offset="100%" stop-color="#8a5b08"/>
          </linearGradient>
        </defs>

        <ellipse cx="220" cy="355" rx="175" ry="125" fill="url(#whiteFur)"/>
        <path d="M48,330 C55,255 130,245 165,295 C185,335 155,395 95,405 C55,410 42,370 48,330 Z" fill="url(#blackFur)"/>
        <path d="M285,245 C345,235 402,285 388,355 C375,410 305,415 278,360 C255,315 245,260 285,245 Z" fill="url(#blackFur)"/>
        <path d="M175,345 C215,320 258,350 252,405 C242,445 175,440 162,395 Z" fill="url(#blackFur)"/>

        <ellipse cx="150" cy="435" rx="42" ry="24" fill="url(#whiteFur)" stroke="#cfc5b7" stroke-width="2"/>
        <ellipse cx="290" cy="435" rx="42" ry="24" fill="url(#whiteFur)" stroke="#cfc5b7" stroke-width="2"/>

        <path d="M72,140 C78,25 362,25 368,140 C385,255 322,330 220,330 C118,330 55,255 72,140 Z" fill="url(#whiteFur)" stroke="#d1c7b8" stroke-width="2.5"/>

        <path d="M72,155 C52,82 118,32 172,48 C198,92 178,192 135,228 C92,250 62,205 72,155 Z" fill="url(#blackFur)"/>
        <path d="M212,44 C278,32 368,78 356,170 C332,212 274,184 250,150 C218,118 194,72 212,44 Z" fill="url(#blackFur)"/>
        <path d="M200,48 C225,45 242,95 244,165 C248,215 262,242 220,252 C178,242 192,215 196,165 C198,95 182,52 200,48 Z" fill="#ffffff" opacity="0.95"/>

        <path d="M104,52 C90,6 122,-18 146,2 C134,20 132,38 138,56 Z" fill="url(#hornG)"/>
        <path d="M336,52 C350,6 318,-18 294,2 C306,20 308,38 302,56 Z" fill="url(#hornG)"/>

        <g>
          <ellipse cx="64" cy="122" rx="56" ry="27" transform="rotate(-16 64 122)" fill="#18181a"/>
          <ellipse cx="64" cy="122" rx="34" ry="14" transform="rotate(-16 64 122)" fill="#ffb5c5"/>
          <ellipse cx="376" cy="122" rx="56" ry="27" transform="rotate(16 376 122)" fill="#18181a"/>
          <ellipse cx="376" cy="122" rx="34" ry="14" transform="rotate(16 376 122)" fill="#ffb5c5"/>
        </g>

        <circle cx="68" cy="195" r="17" fill="none" stroke="url(#goldChain)" stroke-width="6.5"/>
        <circle cx="372" cy="195" r="17" fill="none" stroke="url(#goldChain)" stroke-width="6.5"/>

        <path d="M150,285 Q220,335 290,285" fill="none" stroke="url(#goldChain)" stroke-width="9" stroke-dasharray="12 5" stroke-linecap="round"/>
        <polygon points="220,315 232,335 220,358 208,335" fill="url(#goldChain)" stroke="#fff2a8" stroke-width="2"/>

        <g class="eye-lid">
          <ellipse cx="146" cy="160" rx="35" ry="40" fill="#ffffff" stroke="#ccc" stroke-width="2"/>
          <ellipse cx="148" cy="162" rx="23" ry="28" fill="#24110a"/>
          <ellipse cx="148" cy="162" rx="12" ry="15" fill="#080402"/>
          <circle cx="139" cy="149" r="8.5" fill="#ffffff"/>
          <circle cx="158" cy="170" r="4" fill="#ffffff"/>
          <path d="M108,138 L90,122 M118,122 L108,104 M134,115 L130,94 M154,115 L158,94 M174,122 L186,104 M184,138 L200,124" stroke="#0c0c0c" stroke-width="4.5" stroke-linecap="round"/>
        </g>

        <g class="eye-lid">
          <ellipse cx="294" cy="160" rx="35" ry="40" fill="#ffffff" stroke="#ccc" stroke-width="2"/>
          <ellipse cx="292" cy="162" rx="23" ry="28" fill="#24110a"/>
          <ellipse cx="292" cy="162" rx="12" ry="15" fill="#080402"/>
          <circle cx="283" cy="149" r="8.5" fill="#ffffff"/>
          <circle cx="302" cy="170" r="4" fill="#ffffff"/>
          <path d="M332,138 L350,122 M322,122 L332,104 M306,115 L310,94 M286,115 L282,94 M266,122 L254,104 M256,138 L240,124" stroke="#0c0c0c" stroke-width="4.5" stroke-linecap="round"/>
        </g>

        <ellipse cx="220" cy="268" rx="86" ry="54" fill="url(#snoutG)" stroke="#c2756d" stroke-width="3"/>
        <ellipse cx="188" cy="258" rx="16" ry="12" transform="rotate(-15 188 258)" fill="#2b1513"/>
        <ellipse cx="252" cy="258" rx="16" ry="12" transform="rotate(15 252 258)" fill="#2b1513"/>
        <path d="M180,292 Q220,316 260,292" fill="none" stroke="#9e554c" stroke-width="4.5" stroke-linecap="round"/>
      </svg>
    </div>
  </div>

  <div class="gift-menu">
    <div class="gift-btn" onclick="localGift('Rose','hit')"><span>اضربها</span><span class="ico">🌹</span></div>
    <div class="gift-btn" onclick="localGift('Finger Heart','hit')"><span>الشريرة</span><span class="ico">💖</span></div>
    <div class="gift-btn" onclick="localGift('Ice Cream','wipe')"><span>امسح دموعي</span><span class="price"><span>🫧</span><span>240</span></span></div>
    <div class="gift-btn" onclick="localGift('Banana','banana')"><span>اكلها موزة</span><span class="price"><span>🍌</span><span>100</span></span></div>
    <div class="gift-btn" onclick="localGift('Hot Pepper','pepper')"><span>اكلها فلفل</span><span class="price"><span>🌶️</span><span>15</span></span></div>
    <div class="gift-btn" onclick="localGift('Little Crown','crown')"><span>البسها تاج</span><span class="ico">👑</span></div>
    <div class="gift-btn" onclick="localGift('Heart','hug')"><span>لحظة الحنانة</span><span class="ico">💖</span></div>
  </div>

  <div id="crown3d" class="crown-3d">👑</div>

  <div id="alerts" class="alerts"></div>
  <div id="comments" class="comments"></div>

  <canvas id="fxCanvas"></canvas>

  <div id="quickBar" class="quick-bar">
    <button class="mini-btn" id="audioBtn" onclick="unlockAudio()">🔊 الصوت</button>
    <button class="mini-btn" id="ttsBtn" onclick="toggleTTS()">🗣️ صوت التعليق</button>
    <button class="mini-btn" onclick="goClean()">⛶ بث نظيف</button>
  </div>
</div>

<script>
  const stage = document.getElementById('stage');
  const camera = document.getElementById('camera');
  const cow = document.getElementById('cow');
  const vignette = document.getElementById('vignette');
  const flash = document.getElementById('flash');
  const alerts = document.getElementById('alerts');
  const comments = document.getElementById('comments');
  const comboBadge = document.getElementById('comboBadge');
  const crown3d = document.getElementById('crown3d');
  const svgCrown = document.getElementById('svgCrown');
  const moodFill = document.getElementById('moodFill');
  const moodVal = document.getElementById('moodVal');
  const spiceFill = document.getElementById('spiceFill');
  const spiceVal = document.getElementById('spiceVal');
  const diamondsEl = document.getElementById('diamonds');
  const viewersEl = document.getElementById('viewers');
  const lbList = document.getElementById('lbList');
  const quickBar = document.getElementById('quickBar');

  let state = { mood: 85, spice: 0, diamonds: 0, combo: 0, comboTimer: null, fever: false };
  let queue = [];
  let processing = false;
  let audioCtx = null;
  let ttsEnabled = true;
  let arabicVoice = null;

  function goClean() {
    unlockAudioSilent();
    const el = document.documentElement;
    if (el.requestFullscreen) el.requestFullscreen().catch(()=>{});
    else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
    if (screen.orientation && screen.orientation.lock) {
      screen.orientation.lock('portrait').catch(()=>{});
    }
    document.body.classList.add('clean');
    setTimeout(() => { quickBar.classList.add('hidden'); }, 1200);
  }

  function toggleQuickBar() {
    quickBar.classList.toggle('hidden');
  }

  function pickArabicVoice() {
    if (!('speechSynthesis' in window)) return;
    const voices = window.speechSynthesis.getVoices() || [];
    const arVoices = voices.filter(v => (v.lang || '').toLowerCase().startsWith('ar'));
    arabicVoice = arVoices.find(v => /sa|eg|jo|lb|sy|ps/i.test(v.lang)) || arVoices[0] || null;
  }
  if ('speechSynthesis' in window) {
    pickArabicVoice();
    window.speechSynthesis.onvoiceschanged = pickArabicVoice;
  }

  function toggleTTS() {
    ttsEnabled = !ttsEnabled;
    const btn = document.getElementById('ttsBtn');
    btn.classList.toggle('off', !ttsEnabled);
    btn.textContent = ttsEnabled ? '🗣️ صوت التعليق' : '🔇 التعليق مسكر';
    if (!ttsEnabled && 'speechSynthesis' in window) window.speechSynthesis.cancel();
  }

  function loadBgOnce() {
    const bg = document.getElementById('bgAi');
    const cached = localStorage.getItem('cow_bg_v1');
    if (cached) {
      bg.src = cached;
      return;
    }
    const bgUrl = "https://image.pollinations.ai/prompt/cozy%20warm%20luxury%20bedroom%2C%20pink%20fluffy%20velvet%20sofa%20in%20center%2C%20warm%20golden%20bedside%20lamp%20on%20left%2C%20cinematic%20lighting%2C%20photorealistic%2C%208k%2C%20vertical%209%3A16?width=900&height=1600&seed=77&nologo=true";
    bg.onload = () => {
      try { localStorage.setItem('cow_bg_v1', bgUrl); } catch (e) {}
    };
    bg.src = bgUrl;
    bg.onerror = () => {
      bg.style.display = 'none';
    };
  }

  function unlockAudio() {
    if (!audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) audioCtx = new AC();
    }
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
    const btn = document.getElementById('audioBtn');
    if (btn) btn.textContent = '🔊 الصوت شغال';
    playMoo(1);
  }

  function unlockAudioSilent() {
    if (!audioCtx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) audioCtx = new AC();
    }
    if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume();
  }

  function playMoo(pitch = 1) {
    if (!audioCtx) return;
    try {
      const t = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      const filter = audioCtx.createBiquadFilter();

      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(140 * pitch, t);
      osc.frequency.exponentialRampToValueAtTime(92 * pitch, t + 0.45);
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(650, t);

      gain.gain.setValueAtTime(0.001, t);
      gain.gain.linearRampToValueAtTime(0.18, t + 0.08);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.52);

      osc.connect(filter); filter.connect(gain); gain.connect(audioCtx.destination);
      osc.start(t); osc.stop(t + 0.55);
    } catch (e) {}
  }

  function playSFX(action) {
    if (!audioCtx) return;
    try {
      const t = audioCtx.currentTime;
      if (action === 'hit') {
        const osc = audioCtx.createOscillator();
        const g = audioCtx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(160, t);
        osc.frequency.exponentialRampToValueAtTime(42, t + 0.18);
        g.gain.setValueAtTime(0.35, t);
        g.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
        osc.connect(g); g.connect(audioCtx.destination);
        osc.start(t); osc.stop(t + 0.24);
        playMoo(1.35);
      } else if (action === 'banana') {
        [520, 660, 820].forEach((f, i) => {
          const o = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          o.type = 'sine'; o.frequency.setValueAtTime(f, t + i * 0.07);
          g.gain.setValueAtTime(0.14, t + i * 0.07);
          g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.07 + 0.14);
          o.connect(g); g.connect(audioCtx.destination);
          o.start(t + i * 0.07); o.stop(t + i * 0.07 + 0.15);
        });
        playMoo(1.1);
      } else if (action === 'pepper') {
        for (let i = 0; i < 6; i++) {
          const o = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          o.type = 'square';
          o.frequency.setValueAtTime(i % 2 ? 880 : 660, t + i * 0.08);
          g.gain.setValueAtTime(0.12, t + i * 0.08);
          g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.08 + 0.07);
          o.connect(g); g.connect(audioCtx.destination);
          o.start(t + i * 0.08); o.stop(t + i * 0.08 + 0.08);
        }
        playMoo(1.6);
      } else if (action === 'crown') {
        [523, 659, 784, 1046].forEach((f, i) => {
          const o = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          o.type = 'triangle'; o.frequency.setValueAtTime(f, t + i * 0.09);
          g.gain.setValueAtTime(0.18, t + i * 0.09);
          g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.09 + 0.4);
          o.connect(g); g.connect(audioCtx.destination);
          o.start(t + i * 0.09); o.stop(t + i * 0.09 + 0.42);
        });
      } else if (action === 'wipe') {
        [740, 590, 880].forEach((f, i) => {
          const o = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          o.type = 'sine'; o.frequency.setValueAtTime(f, t + i * 0.12);
          o.frequency.exponentialRampToValueAtTime(f * 0.6, t + i * 0.12 + 0.15);
          g.gain.setValueAtTime(0.14, t + i * 0.12);
          g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.12 + 0.2);
          o.connect(g); g.connect(audioCtx.destination);
          o.start(t + i * 0.12); o.stop(t + i * 0.12 + 0.22);
        });
      } else {
        [440, 554, 659].forEach((f, i) => {
          const o = audioCtx.createOscillator();
          const g = audioCtx.createGain();
          o.type = 'sine'; o.frequency.setValueAtTime(f, t + i * 0.1);
          g.gain.setValueAtTime(0.15, t + i * 0.1);
          g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.1 + 0.35);
          o.connect(g); g.connect(audioCtx.destination);
          o.start(t + i * 0.1); o.stop(t + i * 0.1 + 0.38);
        });
      }
    } catch (e) {}
  }

  function speakArabic(text) {
    if (!ttsEnabled || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = arabicVoice ? arabicVoice.lang : 'ar-SA';
      if (arabicVoice) u.voice = arabicVoice;
      u.rate = 1.15;
      u.pitch = 1.15;
      u.volume = 1.0;
      window.speechSynthesis.speak(u);
    } catch (e) {}
  }

  function renderLeaderboard(top) {
    if (!Array.isArray(top) || top.length === 0) {
      lbList.innerHTML = '<div style="font-size:11px; opacity:.65; text-align:center; padding:5px 0;">لسا ما في هدايا...</div>';
      return;
    }
    const medals = ['🥇', '🥈', '🥉', '4️⃣', '5️⃣'];
    lbList.innerHTML = top.map((item, i) => {
      const safeName = (item.user || 'مجهول').replace(/[<>&]/g, '');
      return `
        <div class="lb-row">
          <div class="lb-left">
            <span class="lb-rank">${medals[i] || '•'}</span>
            <span class="lb-name">${safeName}</span>
          </div>
          <span class="lb-diamonds">💎 ${item.diamonds}</span>
        </div>
      `;
    }).join('');
  }

  const fxCanvas = document.getElementById('fxCanvas');
  const fxCtx = fxCanvas.getContext('2d');
  let particles = [];

  function resizeFx() {
    fxCanvas.width = window.innerWidth;
    fxCanvas.height = window.innerHeight;
  }
  window.addEventListener('resize', resizeFx);
  resizeFx();

  function spawnParticles(action) {
    const w = fxCanvas.width, h = fxCanvas.height;
    const cx = w * 0.52, cy = h * 0.58;

    const configs = {
      hit:    { emojis: ['🌹','💥','💢','🥊'], n: 18, speed: 9, gravity: 0.25 },
      banana: { emojis: ['🍌','✨','💛'], n: 16, speed: 8, gravity: 0.18 },
      pepper: { emojis: ['🌶️','🔥','💨'], n: 26, speed: 11, gravity: -0.05 },
      crown:  { emojis: ['👑','✨','⭐','💎'], n: 24, speed: 7, gravity: -0.08 },
      wipe:   { emojis: ['💧','🫧','🧻'], n: 18, speed: 5, gravity: 0.22 },
      hug:    { emojis: ['💖','💕','💗','✨'], n: 22, speed: 6, gravity: -0.14 },
      fever:  { emojis: ['🔥','👑','💎','🌟','💖'], n: 45, speed: 13, gravity: -0.1 },
      generic:{ emojis: ['🎁','✨'], n: 12, speed: 7, gravity: 0.12 }
    };
    const cfg = configs[action] || configs.generic;

    for (let i = 0; i < cfg.n; i++) {
      const ang = Math.random() * Math.PI * 2;
      const spd = (0.4 + Math.random() * 0.8) * cfg.speed;
      particles.push({
        x: cx + (Math.random() - 0.5) * 120,
        y: cy + (Math.random() - 0.5) * 120,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 3,
        g: cfg.gravity,
        life: 1,
        size: 26 + Math.random() * 26,
        emoji: cfg.emojis[Math.floor(Math.random() * cfg.emojis.length)],
        rot: (Math.random() - 0.5) * 0.2
      });
    }
  }

  function animateFx() {
    fxCtx.clearRect(0, 0, fxCanvas.width, fxCanvas.height);
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.x += p.vx;
      p.y += p.vy;
      p.vy += p.g;
      p.vx *= 0.985;
      p.life -= 0.016;

      if (p.life <= 0) {
        particles.splice(i, 1);
        continue;
      }
      fxCtx.save();
      fxCtx.globalAlpha = Math.max(0, Math.min(1, p.life));
      fxCtx.translate(p.x, p.y);
      fxCtx.rotate(p.rot);
      fxCtx.font = `${p.size}px serif`;
      fxCtx.textAlign = 'center';
      fxCtx.textBaseline = 'middle';
      fxCtx.fillText(p.emoji, 0, 0);
      fxCtx.restore();
    }
    requestAnimationFrame(animateFx);
  }
  animateFx();

  function updateStats(action) {
    if (action === 'hit') { state.mood = Math.max(10, state.mood - 12); state.spice = Math.max(0, state.spice - 5); }
    if (action === 'banana') { state.mood = Math.min(100, state.mood + 15); }
    if (action === 'pepper') { state.spice = Math.min(100, state.spice + 28); state.mood = Math.max(5, state.mood - 5); }
    if (action === 'crown') { state.mood = Math.min(100, state.mood + 25); }
    if (action === 'wipe') { state.mood = Math.min(100, state.mood + 18); state.spice = Math.max(0, state.spice - 18); }
    if (action === 'hug' || action === 'fever') { state.mood = Math.min(100, state.mood + 20); }

    setTimeout(() => {
      state.spice = Math.max(0, state.spice - 12);
      renderStats();
    }, 2800);

    renderStats();
  }

  function renderStats() {
    moodFill.style.width = state.mood + '%';
    moodVal.textContent = state.mood + '%';
    spiceFill.style.width = state.spice + '%';
    spiceVal.textContent = state.spice + '%';
  }

  function bumpCombo() {
    state.combo++;
    clearTimeout(state.comboTimer);
    state.comboTimer = setTimeout(() => {
      state.combo = 0;
      state.fever = false;
      comboBadge.classList.remove('show', 'fever');
      camera.classList.remove('fever-zoom');
      vignette.classList.remove('fever');
    }, 4500);

    if (state.combo >= 2) {
      comboBadge.textContent = `COMBO x${state.combo}`;
      comboBadge.classList.add('show');
      if (state.combo >= 5) {
        state.fever = true;
        comboBadge.textContent = `🔥 FEVER x${state.combo}`;
        comboBadge.classList.add('fever');
        camera.classList.add('fever-zoom');
        vignette.classList.add('fever');
      }
    }
  }

  function localGift(giftName, action) {
    unlockAudioSilent();
    const viewerName = 'ضيف_اللايف';
    fetch(`/test/gift/${encodeURIComponent(giftName)}?user=${encodeURIComponent(viewerName)}&count=1`).catch(() => {
      enqueueAction({ type: 'gift', user: viewerName, gift: giftName, action, diamonds: 5 });
    });
  }

  function enqueueAction(item) {
    queue.push(item);
    if (!processing) processQueue();
  }

  async function processQueue() {
    processing = true;
    while (queue.length) {
      const item = queue.shift();
      await executeAction(item);
      await new Promise(r => setTimeout(r, 950));
    }
    processing = false;
  }

  async function executeAction(data) {
    unlockAudioSilent();

    if (data.type === 'leaderboard') {
      renderLeaderboard(data.top);
      return;
    }

    if (data.type === 'comment') {
      addComment(data.user, data.text);
      return;
    }

    const action = data.action || 'generic';
    bumpCombo();
    updateStats(action);
    playSFX(action);
    spawnParticles(action);

    if (data.diamonds) {
      state.diamonds += data.diamonds;
      diamondsEl.textContent = state.diamonds;
    }

    const labels = {
      hit: `🌹 ${data.user} ضربها!`,
      banana: `🍌 ${data.user} أكلها موزة!`,
      pepper: `🌶️ ${data.user} أكلها فلفل حار!`,
      crown: `👑 ${data.user} لبّسها تاج ملكي!`,
      wipe: `💧 ${data.user} مسح دموعها!`,
      hug: `💖 ${data.user} لحظة الحنانة!`,
      fever: `🔥 ${data.user} أطلق وضع الأسطورة!`,
      generic: `🎁 ${data.user} أرسل ${data.gift}`
    };
    addAlert(labels[action] || labels.generic, data.avatar);

    const voiceLines = {
      hit: 'آي! ليش ضربتوها يا شريرين!',
      banana: 'ممم موزة طيبة!',
      pepper: 'يا حر الفلفل! أووووي حار!',
      crown: 'تاج ملكي! ملكة الجمال!',
      wipe: 'لا تبكي يا حلوة، مسحنا دموعك!',
      hug: 'لحظة حنان ودلع!',
      fever: 'فيفر مود! أسطورة اللايف!'
    };
    speakArabic(`${data.user || 'مشاهد'} ${voiceLines[action] || 'أرسل هدية جديدة!'}`);

    flash.style.opacity = action === 'crown' || action === 'fever' ? '0.45' : '0.18';
    setTimeout(() => { flash.style.opacity = '0'; }, 110);

    vignette.className = 'vignette ' + action;
    if (action === 'hit') {
      camera.classList.remove('shake'); void camera.offsetWidth; camera.classList.add('shake');
    }

    cow.className = 'cow-container ' + action;
    if (action === 'crown' || action === 'fever') {
      crown3d.classList.remove('show'); void crown3d.offsetWidth; crown3d.classList.add('show');
      svgCrown.classList.add('show');
    }

    playMoo(action === 'pepper' ? 1.55 : action === 'hit' ? 1.3 : 1.0);

    setTimeout(() => {
      cow.className = 'cow-container idle';
      vignette.className = 'vignette';
      svgCrown.classList.remove('show');
    }, 1500);
  }

  function addAlert(text, avatarUrl) {
    const div = document.createElement('div');
    div.className = 'alert';
    if (avatarUrl) {
      const img = document.createElement('img');
      img.src = avatarUrl;
      div.appendChild(img);
    }
    const span = document.createElement('span');
    span.textContent = text;
    div.appendChild(span);
    alerts.appendChild(div);
    setTimeout(() => div.remove(), 5200);
  }

  function addComment(user, text) {
    const div = document.createElement('div');
    div.className = 'comment';
    div.textContent = `${user}: ${text}`;
    comments.appendChild(div);
    while (comments.children.length > 6) comments.firstChild.remove();
  }

  cow.addEventListener('click', () => {
    unlockAudioSilent();
    playMoo(1.05 + Math.random() * 0.2);
    cow.className = 'cow-container hug';
    spawnParticles('hug');
    setTimeout(() => { cow.className = 'cow-container idle'; }, 700);
  });

  let viewers = 242;
  setInterval(() => {
    viewers += Math.floor(Math.random() * 5) - 1;
    if (viewers < 180) viewers = 180;
    viewersEl.textContent = viewers;
  }, 4000);

  const WS_URL = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
  let ws;
  function connect() {
    ws = new WebSocket(WS_URL);
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === 'leaderboard') {
        renderLeaderboard(data.top);
      } else if (data.type === 'gift' || data.type === 'comment') {
        enqueueAction(data);
      }
    };
    ws.onclose = () => setTimeout(connect, 2000);
    ws.onerror = () => ws.close();
  }
  connect();

  loadBgOnce();
  renderStats();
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


@app.get("/leaderboard")
async def get_leaderboard():
    return {"top": get_top_leaderboard()}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "leaderboard", "top": get_top_leaderboard()}, ensure_ascii=False))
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

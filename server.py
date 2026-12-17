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
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>Nova Realistic Cow LIVE</title>
<link href="https://fonts.googleapis.com/css2?family=Cairo:wght@700;900&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Cairo', sans-serif; user-select: none; -webkit-tap-highlight-color: transparent; }
  html, body { width: 100vw; height: 100vh; overflow: hidden; background: #1a0d08; }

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
    position: absolute; top: 16%; left: 53%; transform: translateX(-50%);
    width: 41%; height: 14%;
    background: linear-gradient(135deg, #fff2b2, #d49b2a 30%, #7d4c07 60%, #ffdf80 90%);
    padding: 5px; border-radius: 6px; z-index: 6;
    box-shadow: 0 14px 35px rgba(0,0,0,.65), inset 0 0 8px #fff8d6;
  }
  .frame-inner {
    width: 100%; height: 100%; overflow: hidden; position: relative;
    background: linear-gradient(180deg, #78c4f2 0%, #b6e2ff 52%, #5fb034 52%, #3f8520 100%);
    display: flex; align-items: center; justify-content: space-around;
  }
  .frame-inner img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: none; }

  .chair-glow {
    position: absolute; bottom: 8%; left: 50%; transform: translateX(-50%);
    width: 84vw; max-width: 760px; height: 58vh;
    background: radial-gradient(circle at 50% 28%, rgba(255,185,210,.75), rgba(235,90,135,.35) 65%, transparent 78%);
    filter: blur(12px); z-index: 3;
  }

  .cow-container {
    position: absolute; bottom: 4%; left: 50%; transform: translateX(-50%);
    width: 78vw; max-width: 680px; height: 66vh;
    z-index: 7; pointer-events: auto; cursor: pointer;
    transition: transform .22s cubic-bezier(.2,.9,.3,1.3), filter .22s ease;
    filter: drop-shadow(0 18px 24px rgba(0,0,0,.7));
    display: flex; align-items: flex-end; justify-content: center;
  }
  #cowCanvas { width: 100%; height: 100%; object-fit: contain; display: none; }
  #cowFallback { width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 16px 20px rgba(0,0,0,.5)); }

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
    position: absolute; top: 2%; left: 50%; transform: translateX(-50%) translateY(-120px) scale(.4);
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
    position: absolute; top: 6%; left: 50%; transform: translateX(-50%);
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
    display: flex; gap: 5px;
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

  <div class="top-hud">
    <div class="live-badge"><span class="live-dot"></span> LIVE FEST 26</div>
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
        <img id="paintingAi" alt="" />
        <span class="p-cow" style="font-size:3.8vw">🐄</span>
        <span class="p-cow" style="font-size:4.8vw">🐄</span>
        <span class="p-cow" style="font-size:3.8vw">🐄</span>
      </div>
    </div>

    <div class="chair-glow"></div>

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

      <canvas id="cowCanvas"></canvas>

      <svg id="cowFallback" viewBox="0 0 420 440" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id="furG" cx="48%" cy="32%" r="68%">
            <stop offset="0%" stop-color="#ffffff"/>
            <stop offset="62%" stop-color="#f5f0e8"/>
            <stop offset="100%" stop-color="#cfc3b4"/>
          </radialGradient>
          <radialGradient id="snoutG" cx="50%" cy="40%" r="60%">
            <stop offset="0%" stop-color="#ffd9d2"/>
            <stop offset="70%" stop-color="#f2ada4"/>
            <stop offset="100%" stop-color="#c97e76"/>
          </radialGradient>
          <linearGradient id="hornG" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#fae19c"/>
            <stop offset="100%" stop-color="#7a4c10"/>
          </linearGradient>
        </defs>
        <ellipse cx="210" cy="340" rx="165" ry="135" fill="url(#furG)"/>
        <path d="M65,265 C115,215 175,245 160,325 C145,390 55,375 50,315 Z" fill="#161618"/>
        <path d="M300,240 C355,230 385,290 355,350 C325,405 255,360 270,290 Z" fill="#161618"/>
        <path d="M185,365 C225,345 255,375 245,415 C225,435 170,425 170,390 Z" fill="#161618"/>
        <path d="M75,120 C82,22 338,22 345,120 C360,235 300,310 210,310 C120,310 60,235 75,120 Z" fill="url(#furG)" stroke="#cfc3b4" stroke-width="3"/>
        <path d="M75,145 C58,85 120,38 170,50 C192,95 170,185 130,218 C92,238 66,195 75,145 Z" fill="#141416"/>
        <path d="M210,48 C270,38 350,82 338,160 C312,200 262,172 240,140 C212,112 190,72 210,48 Z" fill="#141416"/>
        <path d="M100,48 C88,8 116,-14 138,4 C128,20 126,38 132,52 Z" fill="url(#hornG)"/>
        <path d="M320,48 C332,8 304,-14 282,4 C292,20 294,38 288,52 Z" fill="url(#hornG)"/>
        <ellipse cx="70" cy="112" rx="54" ry="26" transform="rotate(-18 70 112)" fill="#18181a"/>
        <ellipse cx="70" cy="112" rx="33" ry="14" transform="rotate(-18 70 112)" fill="#ffb3c1"/>
        <ellipse cx="350" cy="112" rx="54" ry="26" transform="rotate(18 350 112)" fill="#18181a"/>
        <ellipse cx="350" cy="112" rx="33" ry="14" transform="rotate(18 350 112)" fill="#ffb3c1"/>
        <circle cx="74" cy="182" r="16" fill="none" stroke="#ffd86b" stroke-width="6"/>
        <circle cx="346" cy="182" r="16" fill="none" stroke="#ffd86b" stroke-width="6"/>
        <ellipse cx="145" cy="152" rx="34" ry="38" fill="#fff"/>
        <ellipse cx="145" cy="152" rx="22" ry="26" fill="#2a160e"/>
        <circle cx="137" cy="141" r="8" fill="#fff"/>
        <circle cx="154" cy="160" r="4" fill="#fff"/>
        <path d="M108,132 L92,118 M118,118 L108,102 M134,112 L130,94 M154,112 L158,94 M172,118 L184,102" stroke="#111" stroke-width="4.5" stroke-linecap="round"/>
        <ellipse cx="275" cy="152" rx="34" ry="38" fill="#fff"/>
        <ellipse cx="275" cy="152" rx="22" ry="26" fill="#2a160e"/>
        <circle cx="267" cy="141" r="8" fill="#fff"/>
        <circle cx="284" cy="160" r="4" fill="#fff"/>
        <path d="M312,132 L328,118 M302,118 L312,102 M286,112 L290,94 M266,112 L262,94 M248,118 L236,102" stroke="#111" stroke-width="4.5" stroke-linecap="round"/>
        <ellipse cx="210" cy="252" rx="82" ry="52" fill="url(#snoutG)" stroke="#c97e76" stroke-width="3"/>
        <ellipse cx="180" cy="244" rx="15" ry="11" transform="rotate(-15 180 244)" fill="#2c1715"/>
        <ellipse cx="240" cy="244" rx="15" ry="11" transform="rotate(15 240 244)" fill="#2c1715"/>
        <path d="M172,276 Q210,298 248,276" fill="none" stroke="#9e5a52" stroke-width="4.5" stroke-linecap="round"/>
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

  <div class="quick-bar">
    <button class="mini-btn" id="audioBtn" onclick="unlockAudio()">🔊 الصوت</button>
    <button class="mini-btn" id="ttsBtn" onclick="toggleTTS()">🗣️ صوت التعليق</button>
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

  let state = { mood: 85, spice: 0, diamonds: 0, combo: 0, comboTimer: null, fever: false };
  let queue = [];
  let processing = false;
  let audioCtx = null;
  let ttsEnabled = true;
  let arabicVoice = null;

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

  function loadAiAssets() {
    const bgUrl = "https://image.pollinations.ai/prompt/cozy%20warm%20luxury%20bedroom%2C%20pink%20fluffy%20velvet%20sofa%20in%20center%2C%20warm%20golden%20bedside%20lamp%20on%20left%2C%20cinematic%20lighting%2C%20photorealistic%2C%208k%2C%20vertical%209%3A16?width=900&height=1600&seed=77&nologo=true";
    const bg = document.getElementById('bgAi');
    bg.src = bgUrl;
    bg.onerror = () => { bg.style.display = 'none'; };

    const paintUrl = "https://image.pollinations.ai/prompt/classic%20oil%20painting%20of%20two%20happy%20black%20and%20white%20holstein%20cows%20smiling%20in%20green%20meadow%2C%20blue%20sky%2C%20warm%20vintage%20art?width=600&height=340&seed=12&nologo=true";
    const pImg = document.getElementById('paintingAi');
    pImg.src = paintUrl;
    pImg.onload = () => {
      pImg.style.display = 'block';
      document.querySelectorAll('.frame-inner .p-cow').forEach(el => el.style.display = 'none');
    };

    const cowUrl = "https://image.pollinations.ai/prompt/cute%20photorealistic%20black%20and%20white%20holstein%20dairy%20cow%20sitting%20upright%20like%20a%20pet%2C%20big%20expressive%20eyes%2C%20pink%20snout%2C%20full%20body%20centered%2C%20plain%20solid%20pure%20chroma%20key%20green%20background%20%2300ff00%2C%20flat%20studio%20lighting%2C%20no%20shadows%20on%20background%2C%208k?width=800&height=1000&seed=108&nologo=true";
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => processGreenScreenCow(img);
    img.onerror = () => {};
    img.src = cowUrl;
  }

  function rgbToHsv(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    let h = 0, s = 0, v = max;
    const d = max - min;
    s = max === 0 ? 0 : d / max;
    if (max !== min) {
      switch (max) {
        case r: h = (g - b) / d + (g < b ? 6 : 0); break;
        case g: h = (b - r) / d + 2; break;
        case b: h = (r - g) / d + 4; break;
      }
      h /= 6;
    }
    return [h, s, v];
  }

  function processGreenScreenCow(img) {
    const c = document.getElementById('cowCanvas');
    const w = 420, h = 520;
    c.width = w; c.height = h;
    const ctx = c.getContext('2d', { willReadFrequently: true });

    // قص آخر 6% من الأسفل لإزالة الـ watermark
    const srcH = img.height * 0.93;
    ctx.drawImage(img, 0, 0, img.width, srcH, 0, 0, w, h);

    try {
      const idata = ctx.getImageData(0, 0, w, h);
      const d = idata.data;
      const visited = new Uint8Array(w * h);
      const stack = [];

      // إزالة الخلفية الخضرا بذكاء HSV من الحواف للداخل
      const isGreenKey = (i) => {
        const r = d[i], g = d[i+1], b = d[i+2];
        const [hh, ss, vv] = rgbToHsv(r, g, b);
        const hueDeg = hh * 360;
        // أخضر بكل درجاته (فاتح، غامق، ظل)
        return hueDeg > 62 && hueDeg < 172 && ss > 0.16 && vv > 0.08 && g > r * 1.04 && g > b * 1.04;
      };

      for (let x = 0; x < w; x += 2) stack.push(x, 0, x, h - 1);
      for (let y = 0; y < h; y += 2) stack.push(0, y, w - 1, y);

      while (stack.length) {
        const y = stack.pop(), x = stack.pop();
        if (x < 0 || x >= w || y < 0 || y >= h) continue;
        const idx = y * w + x;
        if (visited[idx]) continue;
        visited[idx] = 1;
        const pi = idx * 4;

        if (!isGreenKey(pi)) continue;

        d[pi+3] = 0;
        // Despill: تقليل الأخضر الزائد عالحواف
        d[pi+1] = Math.min(d[pi+1], Math.max(d[pi], d[pi+2]));

        stack.push(x + 1, y, x - 1, y, x, y + 1, x, y - 1);
      }

      // Despill إضافي لأي بكسل لسا فيه أخضر خفيف متبقي
      for (let i = 0; i < d.length; i += 4) {
        if (d[i+3] === 0) continue;
        const r = d[i], g = d[i+1], b = d[i+2];
        if (g > r * 1.15 && g > b * 1.15) {
          d[i+1] = Math.round(Math.max(r, b));
        }
      }

      ctx.putImageData(idata, 0, 0);
      c.style.display = 'block';
      document.getElementById('cowFallback').style.display = 'none';
    } catch (e) {
      c.style.display = 'none';
    }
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

  // الضغط على الأزرار محلياً يرسل للسيرفر عشان يتحدث الـ Leaderboard لكل الشاشات
  function localGift(giftName, action) {
    unlockAudioSilent();
    const testUser = encodeURIComponent('أنت (تجربة)');
    fetch(`/test/gift/${encodeURIComponent(giftName)}?user=${testUser}&count=1`).catch(() => {
      enqueueAction({ type: 'gift', user: 'أنت (تجربة)', gift: giftName, action, diamonds: 5 });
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

  loadAiAssets();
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
async def test_gift(gift_name: str, user: str = "TestUser", count: int = 1):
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
async def test_comment(text: str = "هلا والله", user: str = "TestUser"):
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

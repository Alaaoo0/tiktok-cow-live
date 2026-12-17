const http = require('http');
const fs = require('fs');
const path = require('path');
const WebSocket = require('ws');
const pkg = require('tiktok-live-connector');
const ConnectionClass = pkg.TikTokLiveConnection || pkg.WebcastPushConnection;

const PORT = process.env.PORT || 3000;
const CONFIG_FILE = path.join(__dirname, 'config.json');
const UPLOAD_FILE = path.join(__dirname, 'cow_upload.png');

let config = {
  username: process.env.TIKTOK_USERNAME || 'nova_scrolls',
  apiKey: process.env.EULER_API_KEY || 'euler_h373aXoDCVkDQmvrs8sTS6kvhyYwJL7adw68CXMax1G',
  paused: false,
  useCustomPhoto: false,
  zoom: 1,
  posX: 0,
  posY: 0
};

if (fs.existsSync(CONFIG_FILE)) {
  try { config = Object.assign(config, JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'))); } catch (e) {}
  if (fs.existsSync(UPLOAD_FILE) && !config.useCustomPhoto) config.useCustomPhoto = true;
}
function saveConfig() {
  try { fs.writeFileSync(CONFIG_FILE, JSON.stringify(config, null, 2)); } catch (e) {}
}

let connection = null;
let isConnected = false;

const HTML_COW = `<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>البقرة التفاعلية الواقعية</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Arial, sans-serif; user-select: none; }
  html, body { width: 100%; height: 100dvh; background: #1a0d06; color: #fff; overflow: hidden; display: flex; flex-direction: column; }

  /* الغرفة الدافئة مثل الصورة المرجعية */
  .room-scene { flex: 1; position: relative; overflow: hidden; background: #d68650; display: flex; justify-content: center; align-items: flex-end; }
  .wall-bg { position: absolute; inset: 0; background: radial-gradient(circle at 24% 36%, #fff7cc 0%, #ffd180 24%, #e08e55 58%, #8c4728 100%); }

  /* اللمبة والطاولة يسار */
  .lamp-glow { position: absolute; left: 5%; top: 20%; width: 170px; height: 170px; background: radial-gradient(circle, rgba(255,245,157,0.95) 0%, rgba(255,183,77,0.5) 45%, transparent 72%); z-index: 2; pointer-events: none; }
  .lamp-shade { position: absolute; left: 11%; top: 23%; width: 82px; height: 104px; background: radial-gradient(ellipse at 50% 40%, #fffde7, #ffe082 55%, #ffa000 90%); border-radius: 50% 50% 35% 35%; box-shadow: 0 0 35px #ffeb3b; z-index: 3; }
  .lamp-stand { position: absolute; left: calc(11% + 33px); top: calc(23% + 102px); width: 16px; height: 78px; background: linear-gradient(90deg, #5d4037, #d7ccc8, #4e342e); border-radius: 4px; z-index: 3; }

  /* اللوحة الذهبية للبقرات فوق يمين */
  .gold-frame { position: absolute; right: 7%; top: 8%; width: 176px; height: 128px; background: linear-gradient(135deg, #ffe082, #b8860b, #ffd54f, #795548); padding: 9px; border-radius: 5px; box-shadow: 0 10px 25px rgba(0,0,0,0.55), inset 0 0 8px #fff59d; z-index: 4; }
  .frame-canvas { width: 100%; height: 100%; background: linear-gradient(180deg, #81d4fa 0%, #e1f5fe 46%, #66bb6a 47%, #2e7d32 100%); border: 2px solid #4e342e; display: flex; align-items: flex-end; justify-content: center; gap: 3px; padding-bottom: 3px; overflow: hidden; }

  /* الكنبة الوردية المنفوشة */
  .sofa-back { position: absolute; bottom: 16%; left: 2%; right: 2%; height: 45%; background: radial-gradient(circle at 50% 25%, #ffcdd2 0%, #f48fb1 42%, #ec407a 82%, #ad1457 100%); border-radius: 75px 75px 20px 20px; box-shadow: inset 0 14px 28px rgba(255,255,255,0.6), 0 8px 25px rgba(0,0,0,0.35); z-index: 5; }
  .sofa-fluff { position: absolute; bottom: 0; left: 0; right: 0; height: 25%; background: repeating-linear-gradient(90deg, #f8bbd0 0px, #f48fb1 14px, #f06292 28px); border-radius: 45px 45px 0 0; box-shadow: inset 0 12px 22px rgba(255,255,255,0.65); z-index: 12; }
  .pillow-left { position: absolute; bottom: 14%; left: -4%; width: 150px; height: 135px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #fce4ec, #f48fb1 65%, #c2185b); box-shadow: 0 10px 22px rgba(0,0,0,0.35); z-index: 7; }
  .pillow-right { position: absolute; bottom: 12%; right: -3%; width: 155px; height: 145px; border-radius: 50%; background: radial-gradient(circle at 45% 35%, #fff, #f8bbd0 62%, #e91e63); box-shadow: 0 10px 22px rgba(0,0,0,0.35); z-index: 7; }

  /* قائمة الهدايا يسار مثل الصورة تماماً */
  .gift-guide { position: absolute; left: 8px; top: 14%; z-index: 28; display: flex; flex-direction: column; gap: 9px; max-width: 150px; }
  .gift-row { display: flex; align-items: center; gap: 7px; background: linear-gradient(90deg, rgba(255,255,255,0.22), rgba(255,255,255,0.04)); padding: 4px 8px 4px 4px; border-radius: 20px; text-shadow: 0 2px 4px #000; font-weight: 800; font-size: 12px; color: #fff; }
  .gift-row .ic { width: 30px; height: 30px; border-radius: 50%; background: rgba(0,0,0,0.35); display: inline-flex; align-items: center; justify-content: center; font-size: 19px; box-shadow: 0 0 8px rgba(255,255,255,0.35); }
  .gift-row .sub { font-size: 10px; color: #ffe082; display: block; font-weight: normal; }

  /* حاوية البقرة (الصورة الواقعية أو الرسمة 3D) */
  .cow-stage { position: relative; width: min(96vw, 430px); height: min(68vh, 540px); z-index: 10; display: flex; justify-content: center; align-items: flex-end; margin-bottom: 3%; transition: transform 0.45s cubic-bezier(0.34, 1.56, 0.64, 1); will-change: transform; }
  .cow-stage.reach { transform: translateY(-24px) scale(1.04) rotate(1.5deg); }
  .cow-stage.chew { animation: chewBody 0.28s infinite alternate ease-in-out; }
  @keyframes chewBody {
    from { transform: translateY(0px) scale(1); }
    to   { transform: translateY(4px) scale(1.025, 0.975); }
  }
  .cow-stage.spicy { animation: spicyShake 0.14s infinite; filter: drop-shadow(0 0 30px #ff1744); }
  @keyframes spicyShake {
    0% { transform: translate(0,0) rotate(0deg); }
    25% { transform: translate(-7px,-4px) rotate(-3deg); }
    50% { transform: translate(7px,2px) rotate(3deg); }
    75% { transform: translate(-5px,3px) rotate(-2deg); }
    100% { transform: translate(0,0) rotate(0deg); }
  }
  .cow-stage.happy { animation: happyBounce 0.5s ease; }
  @keyframes happyBounce {
    0% { transform: scale(1); }
    45% { transform: scale(1.05) translateY(-14px); }
    100% { transform: scale(1) translateY(0); }
  }

  /* الصورة الواقعية */
  .cow-photo { width: 100%; height: 100%; object-fit: contain; border-radius: 20px; filter: drop-shadow(0 14px 24px rgba(0,0,0,0.55)); transition: transform 0.35s ease; transform-origin: center center; }
  .cow-stage.chew .cow-photo { animation: chewPhoto 0.26s infinite alternate; }
  @keyframes chewPhoto {
    from { transform: scale(var(--zoom, 1)) translate(0,0); }
    to   { transform: scale(calc(var(--zoom, 1) * 1.03), calc(var(--zoom, 1) * 0.97)) translate(0, 4px); }
  }

  /* SVG الواقعي بفلتر الشعر */
  .cow-svg { width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 14px 24px rgba(0,0,0,0.5)); }

  /* إيد/حافر إضافي يمد لاستقبال البرسيم فوق أي صورة */
  .reach-arm-overlay { position: absolute; left: 16%; bottom: 26%; font-size: 54px; z-index: 24; opacity: 0; transform: translate(-30px, 60px) rotate(-25deg); transition: all 0.45s cubic-bezier(0.34, 1.56, 0.64, 1); filter: drop-shadow(0 6px 10px rgba(0,0,0,0.5)); pointer-events: none; }
  .cow-stage.reach .reach-arm-overlay { opacity: 1; transform: translate(35px, -65px) rotate(-8deg) scale(1.15); }

  /* البرسيم والعناصر الطائرة */
  .flying-item { position: absolute; font-size: 64px; z-index: 25; opacity: 0; pointer-events: none; transition: all 0.55s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 14px rgba(0,255,100,0.9)); }
  .flying-item.show { opacity: 1; }

  .crown-overlay { position: absolute; top: 8%; left: 50%; transform: translateX(-50%) scale(0); font-size: 72px; z-index: 22; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); filter: drop-shadow(0 4px 10px rgba(0,0,0,0.6)); }
  .crown-overlay.on { transform: translateX(-50%) scale(1); }

  .glasses-overlay { position: absolute; top: 29%; left: 50%; transform: translateX(-50%) scale(0); font-size: 62px; z-index: 23; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .glasses-overlay.on { transform: translateX(-50%) scale(1); }

  .tear-overlay { position: absolute; top: 40%; width: 18px; height: 26px; background: radial-gradient(circle at 35% 35%, #e1f5fe, #4fc3f7 65%, #0288d1); border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%; z-index: 23; opacity: 0; transition: opacity 0.3s; box-shadow: 0 0 8px #4fc3f7; }
  .tear-left { left: 36%; }
  .tear-right { right: 36%; }
  .tear-overlay.on { opacity: 0.95; }

  .toast-float { position: absolute; top: 13%; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.85); border: 2px solid #ffd54f; color: #fff; padding: 6px 16px; border-radius: 22px; font-weight: bold; font-size: 13.5px; z-index: 40; animation: popFade 2.1s forwards; white-space: nowrap; }
  @keyframes popFade {
    0% { opacity: 0; transform: translateX(-50%) scale(0.7); }
    15% { opacity: 1; transform: translateX(-50%) scale(1.08); }
    80% { opacity: 1; }
    100% { opacity: 0; transform: translateX(-50%) translateY(-25px); }
  }

  .particle { position: absolute; font-size: 28px; pointer-events: none; z-index: 35; animation: flyUp 1.15s forwards ease-out; }
  @keyframes flyUp {
    0% { opacity: 1; transform: translate(0, 0) scale(0.8) rotate(0deg); }
    100% { opacity: 0; transform: translate(var(--dx), var(--dy)) scale(1.45) rotate(var(--rot)); }
  }

  /* الشريط السفلي */
  .cow-bottom { height: 56px; background: #170b05; border-top: 1px solid #5d4037; display: flex; align-items: center; justify-content: space-between; padding: 0 8px; z-index: 30; gap: 5px; }
  .conn { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: bold; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #f44336; }
  .dot.online { background: #00e676; box-shadow: 0 0 8px #00e676; }
  .btn { background: #4e342e; color: #fff; border: 1px solid #ffb74d; padding: 7px 9px; border-radius: 8px; font-size: 12px; font-weight: bold; cursor: pointer; }
  .btn:active { transform: scale(0.95); }
  .btn.blue { background: #162c4a; border-color: #42a5f5; }
  .btn.red { background: #4a1c1c; border-color: #e53935; }

  .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.86); display: none; align-items: center; justify-content: center; z-index: 100; padding: 12px; overflow-y: auto; }
  .modal.open { display: flex; }
  .modal-box { background: #1b221b; border: 2px solid #d4af37; border-radius: 14px; width: 100%; max-width: 420px; padding: 15px; display: flex; flex-direction: column; gap: 8px; margin: auto; }
  .modal-box h3 { color: #ffd700; text-align: center; font-size: 17px; }
  .modal-box label { font-size: 12px; color: #b0bec5; margin-bottom: -4px; }
  .modal-box input[type="text"] { background: #0d140d; border: 1px solid #455a64; color: #fff; padding: 9px; border-radius: 8px; font-size: 13px; direction: ltr; }
  .modal-box input[type="file"] { background: #0d140d; border: 1px dashed #ffd54f; color: #fff; padding: 8px; border-radius: 8px; font-size: 12px; }
  .modal-actions { display: flex; gap: 7px; margin-top: 5px; flex-wrap: wrap; }
  .modal-actions button { flex: 1; padding: 9px; font-size: 12px; min-width: 100px; }
  .slider-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #ffe0b2; }
  .slider-row input { flex: 1; }
</style>
</head>
<body>

<div class="room-scene" id="room">
  <div class="wall-bg"></div>
  <div class="lamp-glow"></div>
  <div class="lamp-shade"></div>
  <div class="lamp-stand"></div>

  <div class="gold-frame">
    <div class="frame-canvas">
      <span style="font-size:32px;filter:drop-shadow(0 2px 2px #000);">🐄</span>
      <span style="font-size:38px;filter:drop-shadow(0 2px 2px #000);">🐂</span>
      <span style="font-size:32px;filter:drop-shadow(0 2px 2px #000);">🐄</span>
    </div>
  </div>

  <div class="sofa-back"></div>
  <div class="pillow-left"></div>
  <div class="pillow-right"></div>
  <div class="sofa-fluff"></div>

  <div class="gift-guide">
    <div class="gift-row"><span class="ic">🧻</span><div>امسح دموعي<span class="sub">240 🪙</span></div></div>
    <div class="gift-row"><span class="ic">🍌</span><div>اكلها موزة<span class="sub">100 🪙</span></div></div>
    <div class="gift-row"><span class="ic">🌶️</span><div>اكلها فلفل<span class="sub">5 🪙</span></div></div>
    <div class="gift-row"><span class="ic">👑</span><div>البسها تاج<span class="sub">50 🪙</span></div></div>
    <div class="gift-row"><span class="ic">✨</span><div>لحظة الجمال<span class="sub">20 🪙</span></div></div>
    <div class="gift-row"><span class="ic">🌿</span><div>برسيم (تمد إيدها)<span class="sub">أي هدية</span></div></div>
  </div>

  <div class="cow-stage" id="cowStage">
    <div class="crown-overlay" id="crownOverlay">👑</div>
    <div class="glasses-overlay" id="glassesOverlay">🕶️</div>
    <div class="tear-overlay tear-left" id="tearLeft"></div>
    <div class="tear-overlay tear-right" id="tearRight"></div>
    <div class="reach-arm-overlay" id="reachArm">🦵</div>
    <div class="flying-item" id="flyingItem">🌿</div>

    <!-- الصورة الواقعية المرفوعة -->
    <img id="cowPhoto" class="cow-photo" style="display:none;" alt="cow">

    <!-- بقرة 3D بفلتر شعر واقعي -->
    <svg id="cowSvg" class="cow-svg" viewBox="0 0 400 460">
      <defs>
        <radialGradient id="whiteFur" cx="45%" cy="35%" r="65%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="65%" stop-color="#f2f2f2"/>
          <stop offset="100%" stop-color="#c8c8c8"/>
        </radialGradient>
        <radialGradient id="blackFur" cx="40%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#3b3b3b"/>
          <stop offset="55%" stop-color="#141414"/>
          <stop offset="100%" stop-color="#030303"/>
        </radialGradient>
        <radialGradient id="snoutGrad" cx="50%" cy="40%" r="60%">
          <stop offset="0%" stop-color="#ffccd5"/>
          <stop offset="65%" stop-color="#e899a8"/>
          <stop offset="100%" stop-color="#b86b7a"/>
        </radialGradient>
        <linearGradient id="hornGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#fff3e0"/>
          <stop offset="50%" stop-color="#d7b899"/>
          <stop offset="100%" stop-color="#6d4c41"/>
        </linearGradient>
        <!-- فلتر خشونة الشعر الواقعي -->
        <filter id="furTex" x="-8%" y="-8%" width="116%" height="116%">
          <feTurbulence type="fractalNoise" baseFrequency="0.09" numOctaves="3" result="noise"/>
          <feDisplacementMap in="SourceGraphic" in2="noise" scale="4.5" xChannelSelector="R" yChannelSelector="G"/>
        </filter>
      </defs>

      <g>
        <ellipse cx="200" cy="355" rx="138" ry="106" fill="url(#whiteFur)" filter="url(#furTex)"/>
        <path d="M85 315 Q135 275 185 315 Q160 385 95 405 Q65 365 85 315 Z" fill="url(#blackFur)" filter="url(#furTex)"/>
        <path d="M235 295 Q310 280 340 350 Q315 425 230 415 Q210 350 235 295 Z" fill="url(#blackFur)" filter="url(#furTex)"/>
        <ellipse cx="200" cy="435" rx="135" ry="22" fill="rgba(0,0,0,0.28)"/>

        <!-- الرجل المرفوعة -->
        <g>
          <path d="M115 365 Q75 345 55 275" stroke="url(#whiteFur)" stroke-width="44" stroke-linecap="round" fill="none"/>
          <path d="M108 352 Q78 335 65 280" stroke="url(#blackFur)" stroke-width="18" stroke-dasharray="22 28" stroke-linecap="round" fill="none"/>
          <ellipse cx="53" cy="265" rx="24" ry="20" fill="#f5d0d6" stroke="#c48b96" stroke-width="3"/>
          <ellipse cx="48" cy="258" rx="7" ry="5" fill="#e598a8"/>
          <ellipse cx="58" cy="268" rx="7" ry="5" fill="#e598a8"/>
        </g>

        <!-- الرأس -->
        <g>
          <g transform="translate(72, 195) rotate(-14)">
            <ellipse cx="0" cy="0" rx="44" ry="22" fill="url(#blackFur)"/>
            <ellipse cx="4" cy="1" rx="27" ry="11" fill="#f48fb1"/>
          </g>
          <g transform="translate(318, 195) rotate(14)">
            <ellipse cx="0" cy="0" rx="44" ry="22" fill="url(#whiteFur)"/>
            <ellipse cx="-4" cy="1" rx="27" ry="11" fill="#f48fb1"/>
          </g>

          <path d="M135 132 Q118 78 152 88 Q146 108 156 132 Z" fill="url(#hornGrad)" stroke="#5d4037" stroke-width="2"/>
          <path d="M262 132 Q280 78 246 88 Q252 108 242 132 Z" fill="url(#hornGrad)" stroke="#5d4037" stroke-width="2"/>

          <path d="M112 210 Q110 125 200 122 Q290 125 288 210 Q282 280 200 285 Q118 280 112 210 Z" fill="url(#whiteFur)" filter="url(#furTex)"/>
          <path d="M112 210 Q115 135 175 130 Q165 190 128 238 Q108 230 112 210 Z" fill="url(#blackFur)" filter="url(#furTex)"/>
          <path d="M276 185 Q295 235 262 265 Q248 225 258 182 Z" fill="url(#blackFur)" filter="url(#furTex)"/>

          <path d="M180 130 Q200 165 220 130 Q210 115 200 112 Q190 115 180 130 Z" fill="#ffffff" opacity="0.92"/>

          <!-- العيون البرموش -->
          <g>
            <ellipse cx="152" cy="205" rx="18" ry="21" fill="#1a0f0a"/>
            <ellipse cx="152" cy="207" rx="13" ry="15" fill="#4e2c1b"/>
            <circle cx="152" cy="207" r="8" fill="#0d0704"/>
            <circle cx="145" cy="198" r="5" fill="#ffffff"/>
            <circle cx="158" cy="214" r="2.5" fill="#ffffff" opacity="0.7"/>
            <path d="M132 198 Q124 190 128 184" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
            <path d="M136 188 Q132 178 136 173" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>

            <ellipse cx="245" cy="205" rx="18" ry="21" fill="#1a0f0a"/>
            <ellipse cx="245" cy="207" rx="13" ry="15" fill="#4e2c1b"/>
            <circle cx="245" cy="207" r="8" fill="#0d0704"/>
            <circle cx="238" cy="198" r="5" fill="#ffffff"/>
            <circle cx="251" cy="214" r="2.5" fill="#ffffff" opacity="0.7"/>
            <path d="M265 198 Q273 190 269 184" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
            <path d="M261 188 Q265 178 261 173" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
          </g>

          <!-- الأنف والفم -->
          <g>
            <ellipse cx="200" cy="258" rx="64" ry="44" fill="url(#snoutGrad)" stroke="#b06b7a" stroke-width="2"/>
            <ellipse cx="182" cy="242" rx="22" ry="10" fill="rgba(255,255,255,0.35)" transform="rotate(-10 182 242)"/>
            <ellipse cx="174" cy="254" rx="9" ry="13" fill="#5d192a" transform="rotate(-12 174 254)"/>
            <ellipse cx="226" cy="254" rx="9" ry="13" fill="#5d192a" transform="rotate(12 226 254)"/>
            <path d="M170 280 Q200 298 230 280" stroke="#6a1b2a" stroke-width="5" fill="none" stroke-linecap="round"/>
          </g>
        </g>
      </g>
    </svg>
  </div>
</div>

<div class="cow-bottom">
  <div class="conn"><span class="dot" id="wsDot"></span><span id="wsText">جاري الاتصال...</span></div>
  <div style="display:flex; gap:5px; flex-wrap:wrap;">
    <button class="btn" onclick="triggerCowAction('clover','برسيم تجريبي','')">🌿 برسيم</button>
    <button class="btn" onclick="triggerCowAction('pepper','فلفل تجريبي','')">🌶️ فلفل</button>
    <button class="btn blue" onclick="togglePause()" id="pauseBtn">⏸️ إيقاف</button>
    <button class="btn" onclick="openSettings()">⚙️ الإعدادات</button>
  </div>
</div>

<div class="modal" id="settingsModal">
  <div class="modal-box">
    <h3>⚙️ إعدادات بث البقرة الواقعية</h3>
    <label>اسم حساب تيك توك (بدون @)</label>
    <input type="text" id="cfgUser" placeholder="nova_scrolls">
    <label>مفتاح EulerStream API</label>
    <input type="text" id="cfgKey" placeholder="euler_...">

    <label>📷 اختر صورة البقرة الواقعية من جهازك (من الاستوديو)</label>
    <input type="file" id="cowPhotoInput" accept="image/*">

    <div class="slider-row">
      <span>تكبير</span>
      <input type="range" id="zoomRange" min="0.6" max="2.5" step="0.05" value="1">
    </div>
    <div class="slider-row">
      <span>تحريك أفقي</span>
      <input type="range" id="posXRange" min="-60" max="60" step="1" value="0">
    </div>
    <div class="slider-row">
      <span>تحريك عمودي</span>
      <input type="range" id="posYRange" min="-60" max="60" step="1" value="0">
    </div>

    <div class="modal-actions">
      <button class="btn" onclick="saveSettings()">💾 حفظ وإعادة اتصال</button>
      <button class="btn red" onclick="resetToSvgCow()">🔄 استخدام رسمة 3D</button>
      <button class="btn red" onclick="closeSettings()">إغلاق</button>
    </div>
    <div class="modal-actions">
      <button class="btn blue" onclick="toggleConnection()" id="connBtn">⏹️ إيقاف الربط</button>
      <button class="btn red" onclick="shutdownApp()">⏻ إيقاف التطبيق</button>
    </div>
  </div>
</div>

<script>
const cowStage = document.getElementById('cowStage');
const flyingItem = document.getElementById('flyingItem');
const tearLeft = document.getElementById('tearLeft');
const tearRight = document.getElementById('tearRight');
const crownOverlay = document.getElementById('crownOverlay');
const glassesOverlay = document.getElementById('glassesOverlay');
const cowPhoto = document.getElementById('cowPhoto');
const cowSvg = document.getElementById('cowSvg');
const reachArm = document.getElementById('reachArm');

let actionQueue = [];
let busy = false;
let isPaused = false;
let currentPhotoData = '';
let currentZoom = 1;
let currentPosX = 0;
let currentPosY = 0;

function applyPhotoTransform() {
  cowPhoto.style.setProperty('--zoom', currentZoom);
  cowPhoto.style.transform = 'translate(' + currentPosX + 'px, ' + currentPosY + 'px) scale(' + currentZoom + ')';
}

function applyCowMode(photoSrc) {
  if (photoSrc) {
    cowPhoto.src = photoSrc;
    cowPhoto.style.display = 'block';
    cowSvg.style.display = 'none';
    reachArm.style.display = 'block';
    applyPhotoTransform();
  } else {
    cowPhoto.style.display = 'none';
    cowSvg.style.display = 'block';
    reachArm.style.display = 'none';
  }
}

function showToast(text) {
  if (!text) return;
  const t = document.createElement('div');
  t.className = 'toast-float';
  t.innerText = text;
  document.getElementById('room').appendChild(t);
  setTimeout(() => t.remove(), 2100);
}

function spawnParticles(symbol, count) {
  const room = document.getElementById('room');
  for (let i = 0; i < count; i++) {
    const p = document.createElement('div');
    p.className = 'particle';
    p.innerText = symbol;
    p.style.left = (42 + Math.random() * 16) + '%';
    p.style.top = (38 + Math.random() * 15) + '%';
    p.style.setProperty('--dx', (Math.random() * 160 - 80) + 'px');
    p.style.setProperty('--dy', (-Math.random() * 150 - 40) + 'px');
    p.style.setProperty('--rot', (Math.random() * 90 - 45) + 'deg');
    room.appendChild(p);
    setTimeout(() => p.remove(), 1150);
  }
}

function triggerCowAction(action, label, user) {
  if (isPaused) return;
  actionQueue.push({ action, label, user });
  if (!busy) processQueue();
}

function processQueue() {
  if (actionQueue.length === 0) { busy = false; return; }
  busy = true;
  const item = actionQueue.shift();
  const { action, label, user } = item;

  showToast((user ? user + ': ' : '') + (label || action));

  if (action === 'clover') {
    cowStage.classList.add('reach');
    flyingItem.innerText = '🌿';
    flyingItem.style.left = '8%';
    flyingItem.style.top = '46%';
    flyingItem.style.transform = 'scale(1) rotate(0deg)';
    flyingItem.classList.add('show');

    setTimeout(() => {
      flyingItem.style.left = '24%';
      flyingItem.style.top = '31%';
      flyingItem.style.transform = 'scale(1.25) rotate(-18deg)';
    }, 350);

    setTimeout(() => {
      flyingItem.style.left = '46%';
      flyingItem.style.top = '43%';
      flyingItem.style.transform = 'scale(1) rotate(12deg)';
      cowStage.classList.add('chew');
      spawnParticles('🌿', 8);
    }, 850);

    setTimeout(() => {
      flyingItem.classList.remove('show');
      flyingItem.style.transform = 'scale(1)';
      cowStage.classList.remove('reach', 'chew');
      cowStage.classList.add('happy');
      spawnParticles('💚', 8);
    }, 1750);

    setTimeout(() => {
      cowStage.classList.remove('happy');
      processQueue();
    }, 2350);
  }
  else if (action === 'banana') {
    cowStage.classList.add('reach');
    flyingItem.innerText = '🍌';
    flyingItem.style.left = '10%';
    flyingItem.style.top = '40%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '46%';
      flyingItem.style.top = '43%';
      cowStage.classList.add('chew');
      spawnParticles('🍌', 6);
    }, 550);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      cowStage.classList.remove('reach', 'chew');
      cowStage.classList.add('happy');
      spawnParticles('✨', 6);
    }, 1700);
    setTimeout(() => { cowStage.classList.remove('happy'); processQueue(); }, 2250);
  }
  else if (action === 'pepper') {
    flyingItem.innerText = '🌶️';
    flyingItem.style.left = '10%';
    flyingItem.style.top = '42%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '47%';
      flyingItem.style.top = '43%';
      cowStage.classList.add('spicy');
      spawnParticles('🔥', 10);
      spawnParticles('💨', 5);
    }, 550);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      cowStage.classList.remove('spicy');
      processQueue();
    }, 1900);
  }
  else if (action === 'wipe') {
    tearLeft.classList.add('on');
    tearRight.classList.add('on');
    flyingItem.innerText = '🧻';
    flyingItem.style.left = '28%';
    flyingItem.style.top = '36%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '45%';
      flyingItem.style.top = '35%';
      tearLeft.classList.remove('on');
      tearRight.classList.remove('on');
      spawnParticles('💖', 8);
    }, 650);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      processQueue();
    }, 1450);
  }
  else if (action === 'crown') {
    crownOverlay.classList.add('on');
    spawnParticles('👑', 6);
    spawnParticles('✨', 8);
    setTimeout(() => processQueue(), 1300);
  }
  else if (action === 'beauty') {
    glassesOverlay.classList.add('on');
    spawnParticles('✨', 10);
    spawnParticles('💖', 6);
    setTimeout(() => processQueue(), 1500);
  }
  else {
    processQueue();
  }
}

function togglePause() {
  isPaused = !isPaused;
  document.getElementById('pauseBtn').innerText = isPaused ? '▶️ تشغيل' : '⏸️ إيقاف';
  fetch('/api/pause', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ paused: isPaused }) });
}

function openSettings() {
  document.getElementById('settingsModal').classList.add('open');
  fetch('/api/config').then(r => r.json()).then(c => {
    document.getElementById('cfgUser').value = c.username || '';
    document.getElementById('cfgKey').value = c.apiKey || '';
    document.getElementById('connBtn').innerText = c.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    currentZoom = c.zoom || 1;
    currentPosX = c.posX || 0;
    currentPosY = c.posY || 0;
    document.getElementById('zoomRange').value = currentZoom;
    document.getElementById('posXRange').value = currentPosX;
    document.getElementById('posYRange').value = currentPosY;
    if (c.useCustomPhoto) {
      applyCowMode('/cow_upload.png?t=' + Date.now());
    } else if (c.hasCowPng) {
      applyCowMode('/cow.png?t=' + Date.now());
    } else {
      applyCowMode('');
    }
  });
}
function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

document.getElementById('zoomRange').addEventListener('input', e => {
  currentZoom = parseFloat(e.target.value);
  applyPhotoTransform();
});
document.getElementById('posXRange').addEventListener('input', e => {
  currentPosX = parseFloat(e.target.value);
  applyPhotoTransform();
});
document.getElementById('posYRange').addEventListener('input', e => {
  currentPosY = parseFloat(e.target.value);
  applyPhotoTransform();
});

// اختيار صورة من الاستوديو ورفعها للسيرفر
document.getElementById('cowPhotoInput').addEventListener('change', function(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = function() {
    currentPhotoData = reader.result;
    applyCowMode(currentPhotoData);
  };
  reader.readAsDataURL(file);
});

function saveSettings() {
  const username = document.getElementById('cfgUser').value.trim();
  const apiKey = document.getElementById('cfgKey').value.trim();

  const payload = {
    username,
    apiKey,
    zoom: currentZoom,
    posX: currentPosX,
    posY: currentPosY,
    photoData: currentPhotoData || undefined
  };

  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify(payload)
  }).then(r => r.json()).then(res => {
    document.getElementById('connBtn').innerText = res.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    currentPhotoData = '';
    alert('تم الحفظ بنجاح ✅');
    closeSettings();
  });
}

function resetToSvgCow() {
  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ useCustomPhoto: false })
  }).then(() => {
    applyCowMode('');
    alert('تم الرجوع للرسمة 3D');
  });
}

function toggleConnection() {
  fetch('/api/toggle', { method: 'POST' }).then(r => r.json()).then(res => {
    document.getElementById('connBtn').innerText = res.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
  });
}

function shutdownApp() {
  if (!confirm('بدك توقف التطبيق والسيرفر؟')) return;
  fetch('/api/shutdown', { method: 'POST' }).catch(()=>{});
  document.body.innerHTML = '<div style="display:flex;height:100vh;align-items:center;justify-content:center;background:#000;color:#ff5252;font-size:22px;font-weight:bold;">تم إيقاف التطبيق ⏻</div>';
  setTimeout(() => window.close(), 600);
}

const WS_URL = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host;
let ws = null;
function connectWS() {
  ws = new WebSocket(WS_URL);
  ws.onopen = () => { document.getElementById('wsDot').classList.add('online'); document.getElementById('wsText').innerText = 'متصل ✅'; };
  ws.onclose = () => { document.getElementById('wsDot').classList.remove('online'); document.getElementById('wsText').innerText = 'انقطع - إعادة محاولة...'; setTimeout(connectWS, 3000); };
  ws.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data);
      if (data.type === 'cow') triggerCowAction(data.action, data.label, data.user);
    } catch (e) {}
  };
}

// تحميل الصورة الواقعية والإعدادات عند الفتح
fetch('/api/config').then(r => r.json()).then(c => {
  currentZoom = c.zoom || 1;
  currentPosX = c.posX || 0;
  currentPosY = c.posY || 0;
  if (c.useCustomPhoto) applyCowMode('/cow_upload.png?t=' + Date.now());
  else if (c.hasCowPng) applyCowMode('/cow.png?t=' + Date.now());
  else applyCowMode('');
  isPaused = !!c.paused;
  if (isPaused) document.getElementById('pauseBtn').innerText = '▶️ تشغيل';
}).catch(()=>{});

connectWS();
</script>
</body>
</html>`;

function detectCowAction(text) {
  if (!text) return 'clover';
  const t = text.toString().toLowerCase();
  if (t.includes('موز') || t.includes('banana')) return 'banana';
  if (t.includes('فلفل') || t.includes('pepper') || t.includes('شطه') || t.includes('شطة')) return 'pepper';
  if (t.includes('امسح') || t.includes('دموع') || t.includes('wipe') || t.includes('tissue')) return 'wipe';
  if (t.includes('تاج') || t.includes('crown')) return 'crown';
  if (t.includes('جمال') || t.includes('beauty') || t.includes('نظارة')) return 'beauty';
  return 'clover';
}

const server = http.createServer((req, res) => {
  const url = req.url.split('?')[0];

  if (url === '/api/health' || url === '/ping') {
    res.writeHead(200, { 'Content-Type': 'text/plain' });
    res.end('ok');
    return;
  }

  if (url === '/cow_upload.png') {
    if (fs.existsSync(UPLOAD_FILE)) {
      res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' });
      fs.createReadStream(UPLOAD_FILE).pipe(res);
      return;
    }
    res.writeHead(404); res.end('not found');
    return;
  }

  if (url === '/cow.png') {
    const p = path.join(__dirname, 'cow.png');
    if (fs.existsSync(p)) {
      res.writeHead(200, { 'Content-Type': 'image/png' });
      fs.createReadStream(p).pipe(res);
      return;
    }
    res.writeHead(404); res.end('not found');
    return;
  }

  if (url === '/api/config' && req.method === 'GET') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      username: config.username,
      apiKey: config.apiKey,
      connected: isConnected,
      paused: config.paused,
      useCustomPhoto: !!config.useCustomPhoto && fs.existsSync(UPLOAD_FILE),
      hasCowPng: fs.existsSync(path.join(__dirname, 'cow.png')),
      zoom: config.zoom || 1,
      posX: config.posX || 0,
      posY: config.posY || 0
    }));
    return;
  }

  if (url === '/api/config' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      try {
        const parsed = JSON.parse(body);
        if (parsed.username) config.username = parsed.username.replace(/^@/, '').trim();
        if (parsed.apiKey) config.apiKey = parsed.apiKey.trim();
        if (parsed.zoom !== undefined) config.zoom = parseFloat(parsed.zoom);
        if (parsed.posX !== undefined) config.posX = parseFloat(parsed.posX);
        if (parsed.posY !== undefined) config.posY = parseFloat(parsed.posY);
        if (parsed.useCustomPhoto === false) config.useCustomPhoto = false;
        if (parsed.photoData && parsed.photoData.startsWith('data:image/')) {
          const base64 = parsed.photoData.split(',')[1];
          fs.writeFileSync(UPLOAD_FILE, Buffer.from(base64, 'base64'));
          config.useCustomPhoto = true;
        }
        saveConfig();
        connectToTikTok();
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: true, connected: true }));
      } catch (e) {
        res.writeHead(400); res.end('bad request');
      }
    });
    return;
  }

  if (url === '/api/toggle' && req.method === 'POST') {
    if (isConnected) { stopTikTok(); res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ connected: false })); }
    else { connectToTikTok(); res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ connected: true })); }
    return;
  }
  if (url === '/api/pause' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      try { config.paused = !!JSON.parse(body).paused; saveConfig(); } catch(e){}
      res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ paused: config.paused }));
    });
    return;
  }
  if (url === '/api/shutdown' && req.method === 'POST') {
    res.writeHead(200, {'Content-Type':'application/json'});
    res.end(JSON.stringify({ ok: true }));
    setTimeout(() => process.exit(0), 300);
    return;
  }

  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(HTML_COW);
});

const wss = new WebSocket.Server({ server });
function broadcast(data) {
  wss.clients.forEach(client => { if (client.readyState === WebSocket.OPEN) client.send(JSON.stringify(data)); });
}

function stopTikTok() {
  if (connection) { try { connection.disconnect(); } catch (e) {} connection = null; }
  isConnected = false;
}

function connectToTikTok() {
  stopTikTok();
  if (!ConnectionClass) return;
  try {
    connection = new ConnectionClass(config.username, {
      signApiKey: config.apiKey,
      processInitialData: false,
      enableExtendedGiftInfo: true
    });
    isConnected = true;
    connection.connect().then(state => {
      console.log('✅ متصل ببث @' + config.username + ' - roomId: ' + state.roomId);
    }).catch(err => {
      isConnected = false;
      console.error('❌ فشل الاتصال ببث @' + config.username + ':', err.message || err);
      setTimeout(() => { if (!isConnected) connectToTikTok(); }, 15000);
    });

    connection.on('chat', data => {
      const user = data.user?.uniqueId || data.uniqueId || 'user';
      const msg = data.comment || data.content || '';
      const t = msg.toLowerCase();
      if (t.includes('موز') || t.includes('فلفل') || t.includes('امسح') || t.includes('تاج') || t.includes('جمال') || t.includes('برسيم')) {
        const act = detectCowAction(msg);
        broadcast({ type: 'cow', action: act, label: msg, user });
      }
    });

    connection.on('gift', data => {
      const user = data.user?.uniqueId || data.uniqueId || 'user';
      const giftName = data.giftName || data.gift?.name || 'Gift';
      const count = data.repeatCount || data.repeat_count || 1;
      const singleCoins = data.diamondCount || data.gift?.diamond_count || 1;
      const totalCoins = Math.max(1, singleCoins * count);

      const action = detectCowAction(giftName);
      const labels = {
        clover: 'برسيم 🌿 (' + totalCoins + '🪙)',
        banana: 'موزة 🍌 (' + totalCoins + '🪙)',
        pepper: 'فلفل 🌶️ (' + totalCoins + '🪙)',
        wipe: 'امسح دموعي 🧻 (' + totalCoins + '🪙)',
        crown: 'البسها تاج 👑 (' + totalCoins + '🪙)',
        beauty: 'لحظة الجمال ✨ (' + totalCoins + '🪙)'
      };

      console.log('🎁 ' + user + ' أرسل ' + giftName + ' x' + count + ' -> ' + action);
      broadcast({ type: 'cow', action, label: labels[action], user });
    });

    connection.on('disconnected', () => {
      isConnected = false;
      setTimeout(() => { if (!isConnected) connectToTikTok(); }, 10000);
    });
  } catch (err) {
    isConnected = false;
    console.error('❌ خطأ اتصال:', err.message);
  }
}

process.on('uncaughtException', err => console.error('⚠️ خطأ عام:', err.message));
process.on('unhandledRejection', err => console.error('⚠️ خطأ وعد:', err.message));

server.listen(PORT, '0.0.0.0', () => {
  console.log('✅ لعبة البقرة الواقعية شغالة على البورت ' + PORT);
  connectToTikTok();
});

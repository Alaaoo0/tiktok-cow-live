const http = require('http');
const fs = require('fs');
const path = require('path');
const WebSocket = require('ws');
const pkg = require('tiktok-live-connector');
const ConnectionClass = pkg.TikTokLiveConnection || pkg.WebcastPushConnection;

const PORT = process.env.PORT || 3000;
const CONFIG_FILE = path.join(__dirname, 'config.json');

let config = {
  username: process.env.TIKTOK_USERNAME || 'nova_scrolls',
  apiKey: process.env.EULER_API_KEY || 'euler_h373aXoDCVkDQmvrs8sTS6kvhyYwJL7adw68CXMax1G',
  cowImageUrl: process.env.COW_IMAGE_URL || '',
  paused: false
};

if (fs.existsSync(CONFIG_FILE)) {
  try { config = Object.assign(config, JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'))); } catch (e) {}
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
  html, body { width: 100%; height: 100dvh; background: #1a0f0a; color: #fff; overflow: hidden; display: flex; flex-direction: column; }

  /* الشريط العلوي */
  .cow-top { display: flex; justify-content: space-between; align-items: center; padding: 6px 10px; background: linear-gradient(180deg, #3a2010, #241208); border-bottom: 2px solid #e6a15c; z-index: 30; height: 58px; flex-shrink: 0; gap: 6px; }
  .meter-box { flex: 1; background: rgba(0,0,0,0.5); border: 1px solid #ffb74d; border-radius: 10px; padding: 4px 8px; }
  .meter-label { font-size: 11px; color: #ffe0b2; display: flex; justify-content: space-between; font-weight: bold; }
  .bar-bg { height: 9px; background: #2d160a; border-radius: 6px; overflow: hidden; margin-top: 4px; }
  .bar-fill { height: 100%; width: 15%; background: linear-gradient(90deg, #43a047, #a5d6a7); transition: width 0.4s; }

  /* الغرفة الواقعية */
  .room-scene { flex: 1; position: relative; overflow: hidden; background: #f3b077; display: flex; justify-content: center; align-items: flex-end; }
  .wall-glow { position: absolute; inset: 0; background: radial-gradient(circle at 22% 38%, #fff3c4 0%, #f7b267 28%, #d97f54 65%, #8c4a32 100%); }

  /* اللمبة والطاولة */
  .lamp-shade { position: absolute; left: 9%; top: 23%; width: 84px; height: 105px; background: radial-gradient(ellipse at 50% 35%, #fffde7 0%, #ffe082 45%, #ffb300 85%, #e65100 100%); border-radius: 50% 50% 35% 35%; box-shadow: 0 0 45px #ffeb3b, 0 0 110px rgba(255,170,0,0.85); z-index: 2; }
  .lamp-base { position: absolute; left: calc(9% + 34px); top: calc(23% + 103px); width: 16px; height: 70px; background: linear-gradient(90deg, #5d4037, #d7ccc8, #5d4037); border-radius: 4px; z-index: 2; }
  .flowers { position: absolute; left: 4%; top: 48%; font-size: 30px; z-index: 3; filter: drop-shadow(0 4px 6px rgba(0,0,0,0.4)); }

  /* اللوحة الذهبية للبقرات */
  .gold-frame { position: absolute; right: 7%; top: 9%; width: 175px; height: 128px; background: linear-gradient(135deg, #ffe082, #bf8f00, #ffd54f, #8d6e00); padding: 9px; border-radius: 4px; box-shadow: 0 10px 25px rgba(0,0,0,0.55), inset 0 0 6px #fff59d; z-index: 3; }
  .frame-canvas { width: 100%; height: 100%; background: linear-gradient(180deg, #81d4fa 0%, #b3e5fc 45%, #66bb6a 46%, #388e3c 100%); border: 2px solid #5d4037; display: flex; align-items: flex-end; justify-content: center; gap: 4px; padding-bottom: 4px; overflow: hidden; }

  /* الكنبة الوردية المنفوشة */
  .sofa-back { position: absolute; bottom: 18%; left: 3%; right: 3%; height: 44%; background: radial-gradient(circle at 50% 30%, #ffcdd2 0%, #f48fb1 40%, #ec407a 80%, #ad1457 100%); border-radius: 70px 70px 20px 20px; box-shadow: inset 0 14px 28px rgba(255,255,255,0.55), 0 8px 25px rgba(0,0,0,0.35); z-index: 4; }
  .sofa-fluff { position: absolute; bottom: 0; left: 0; right: 0; height: 26%; background: repeating-linear-gradient(90deg, #f8bbd0 0px, #f48fb1 14px, #f06292 28px); border-radius: 40px 40px 0 0; box-shadow: inset 0 12px 20px rgba(255,255,255,0.6); z-index: 12; }
  .pillow-left { position: absolute; bottom: 16%; left: -4%; width: 145px; height: 130px; border-radius: 50%; background: radial-gradient(circle at 40% 35%, #fce4ec, #f48fb1 65%, #c2185b); box-shadow: 0 10px 22px rgba(0,0,0,0.35); z-index: 6; }
  .pillow-right { position: absolute; bottom: 14%; right: -2%; width: 150px; height: 140px; border-radius: 50%; background: radial-gradient(circle at 45% 35%, #fff, #f8bbd0 60%, #e91e63); box-shadow: 0 10px 22px rgba(0,0,0,0.35); z-index: 6; }

  /* حاوية البقرة */
  .cow-wrapper { position: relative; width: min(95vw, 420px); height: min(66vh, 520px); z-index: 10; display: flex; justify-content: center; align-items: flex-end; margin-bottom: 4%; transition: transform 0.45s cubic-bezier(0.34, 1.56, 0.64, 1); will-change: transform; }
  .cow-wrapper.reach { transform: translateY(-22px) scale(1.04) rotate(2deg); }
  .cow-wrapper.chew { animation: chewBody 0.3s infinite alternate ease-in-out; }
  @keyframes chewBody {
    from { transform: translateY(0px) scale(1); }
    to   { transform: translateY(4px) scale(1.015, 0.99); }
  }
  .cow-wrapper.spicy { animation: spicyShake 0.14s infinite; filter: drop-shadow(0 0 28px #ff1744); }
  @keyframes spicyShake {
    0% { transform: translate(0,0) rotate(0deg); }
    25% { transform: translate(-7px,-4px) rotate(-3deg); }
    50% { transform: translate(7px,2px) rotate(3deg); }
    75% { transform: translate(-5px,3px) rotate(-2deg); }
    100% { transform: translate(0,0) rotate(0deg); }
  }
  .cow-wrapper.happy { animation: happyBounce 0.5s ease; }
  @keyframes happyBounce {
    0% { transform: scale(1); }
    45% { transform: scale(1.06) translateY(-14px); }
    100% { transform: scale(1) translateY(0); }
  }

  .cow-media { width: 100%; height: 100%; object-fit: contain; filter: drop-shadow(0 12px 20px rgba(0,0,0,0.45)); }
  .cow-svg { width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 12px 22px rgba(0,0,0,0.45)); }

  /* الفم والأنف المتحركين داخل SVG */
  .snout-group { transform-origin: 200px 245px; transition: transform 0.2s; }
  .cow-wrapper.chew .snout-group { animation: snoutChew 0.25s infinite alternate; }
  @keyframes snoutChew {
    from { transform: scale(1, 1); }
    to   { transform: scale(1.07, 0.88) translateY(4px); }
  }

  .cow-arm-3d { transform-origin: 110px 320px; transition: transform 0.5s cubic-bezier(0.34, 1.56, 0.64, 1); }
  .cow-wrapper.reach .cow-arm-3d { transform: translate(42px, -75px) rotate(-28deg) scale(1.1); }

  /* العناصر المضافة فوق البقرة */
  .flying-item { position: absolute; font-size: 58px; z-index: 25; opacity: 0; pointer-events: none; transition: all 0.55s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 12px rgba(0,255,100,0.85)); }
  .flying-item.show { opacity: 1; }
  .crown-overlay { position: absolute; top: 9%; left: 50%; transform: translateX(-50%) scale(0); font-size: 68px; z-index: 22; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); filter: drop-shadow(0 4px 8px rgba(0,0,0,0.5)); }
  .crown-overlay.on { transform: translateX(-50%) scale(1); }
  .glasses-overlay { position: absolute; top: 27%; left: 50%; transform: translateX(-50%) scale(0); font-size: 58px; z-index: 23; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .glasses-overlay.on { transform: translateX(-50%) scale(1); }

  /* قائمة الهدايا اليسرى مثل صورة الهاتف */
  .gift-guide { position: absolute; left: 8px; top: 10px; z-index: 28; display: flex; flex-direction: column; gap: 8px; background: rgba(40,18,8,0.62); padding: 9px 10px; border-radius: 16px; border: 1px solid rgba(255,183,77,0.45); max-width: 148px; backdrop-filter: blur(3px); }
  .gift-row { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 11.5px; font-weight: bold; color: #fff; text-shadow: 0 1px 3px #000; }
  .gift-row .ic { font-size: 22px; filter: drop-shadow(0 2px 4px #000); }
  .gift-row .price { font-size: 10px; color: #ffd54f; direction: ltr; }

  .toast-float { position: absolute; top: 14%; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.84); border: 2px solid #81c784; color: #fff; padding: 6px 15px; border-radius: 20px; font-weight: bold; font-size: 13px; z-index: 40; animation: popFade 2s forwards; white-space: nowrap; }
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
  .cow-bottom { height: 54px; background: #1e0f07; border-top: 1px solid #5d4037; display: flex; align-items: center; justify-content: space-between; padding: 0 8px; z-index: 30; gap: 5px; }
  .conn { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: bold; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #f44336; }
  .dot.online { background: #00e676; box-shadow: 0 0 8px #00e676; }
  .btn { background: #4e342e; color: #fff; border: 1px solid #ffb74d; padding: 7px 9px; border-radius: 8px; font-size: 12px; font-weight: bold; cursor: pointer; }
  .btn:active { transform: scale(0.95); }
  .btn.blue { background: #162c4a; border-color: #42a5f5; }
  .btn.red { background: #4a1c1c; border-color: #e53935; }

  .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.84); display: none; align-items: center; justify-content: center; z-index: 100; padding: 14px; overflow-y: auto; }
  .modal.open { display: flex; }
  .modal-box { background: #1b221b; border: 2px solid #d4af37; border-radius: 14px; width: 100%; max-width: 410px; padding: 15px; display: flex; flex-direction: column; gap: 9px; margin: auto; }
  .modal-box h3 { color: #ffd700; text-align: center; font-size: 17px; }
  .modal-box label { font-size: 12px; color: #b0bec5; margin-bottom: -5px; }
  .modal-box input { background: #0d140d; border: 1px solid #455a64; color: #fff; padding: 9px; border-radius: 8px; font-size: 13px; direction: ltr; }
  .modal-actions { display: flex; gap: 7px; margin-top: 5px; flex-wrap: wrap; }
  .modal-actions button { flex: 1; padding: 9px; font-size: 12px; min-width: 105px; }
</style>
</head>
<body>

<div class="cow-top">
  <div class="meter-box">
    <div class="meter-label"><span>🌿 شبع البقرة (البرسيم)</span><span id="fullPct">15%</span></div>
    <div class="bar-bg"><div class="bar-fill" id="fullBar"></div></div>
  </div>
  <div class="meter-box" style="border-color:#f48fb1;">
    <div class="meter-label"><span>💖 السعادة</span><span id="happyPct">85%</span></div>
    <div class="bar-bg"><div class="bar-fill" id="happyBar" style="background:linear-gradient(90deg,#ec407a,#f48fb1);"></div></div>
  </div>
</div>

<div class="room-scene" id="room">
  <div class="wall-glow"></div>
  <div class="lamp-shade"></div>
  <div class="lamp-base"></div>
  <div class="flowers">💐</div>

  <div class="gold-frame">
    <div class="frame-canvas">
      <!-- 3 بقرات داخل اللوحة -->
      <span style="font-size:32px;filter:drop-shadow(0 2px 2px #000);">🐄</span>
      <span style="font-size:36px;filter:drop-shadow(0 2px 2px #000);">🐂</span>
      <span style="font-size:32px;filter:drop-shadow(0 2px 2px #000);">🐄</span>
    </div>
  </div>

  <div class="sofa-back"></div>
  <div class="pillow-left"></div>
  <div class="pillow-right"></div>
  <div class="sofa-fluff"></div>

  <div class="gift-guide">
    <div class="gift-row"><span>امسح دموعي</span><span class="ic">🧻</span><span class="price">1🪙</span></div>
    <div class="gift-row"><span>اكلها موزة</span><span class="ic">🍌</span><span class="price">100🪙</span></div>
    <div class="gift-row"><span>اكلها فلفل</span><span class="ic">🌶️</span><span class="price">5🪙</span></div>
    <div class="gift-row"><span>البسها تاج</span><span class="ic">👑</span><span class="price">50🪙</span></div>
    <div class="gift-row"><span>لحظة الجمال</span><span class="ic">✨</span><span class="price">20🪙</span></div>
    <div class="gift-row" style="color:#a5d6a7;"><span>برسيم (تمد إيدها)</span><span class="ic">🌿</span><span class="price">أي هدية</span></div>
  </div>

  <div class="cow-wrapper" id="cowWrapper">
    <div class="crown-overlay" id="crownOverlay">👑</div>
    <div class="glasses-overlay" id="glassesOverlay">🕶️</div>
    <div class="flying-item" id="flyingItem">🌿</div>

    <!-- إذا تم وضع رابط صورة واقعية بالاعدادات تظهر الصورة، وإلا تظهر البقرة ثلاثية الأبعاد -->
    <img id="cowRealImg" class="cow-media" style="display:none;" alt="cow">

    <!-- بقرة ثلاثية الأبعاد واقعية متمددة على الكنبة (SVG مع إضاءة وظلال وشعر) -->
    <svg id="cowSvg" class="cow-svg" viewBox="0 0 400 460">
      <defs>
        <!-- تدرجات واقعية للجسم الأبيض والأسود -->
        <radialGradient id="whiteFur" cx="45%" cy="35%" r="65%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="65%" stop-color="#f2f2f2"/>
          <stop offset="100%" stop-color="#cfcfcf"/>
        </radialGradient>
        <radialGradient id="blackFur" cx="40%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#3a3a3a"/>
          <stop offset="55%" stop-color="#151515"/>
          <stop offset="100%" stop-color="#050505"/>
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
        <!-- فلتر نعومة الشعر والظل -->
        <filter id="softFur" x="-5%" y="-5%" width="110%" height="110%">
          <feGaussianBlur stdDeviation="1.2"/>
        </filter>
      </defs>

      <!-- الجسم الممتد على الكنبة -->
      <g class="cow-body-group">
        <!-- جسم أبيض عريض -->
        <ellipse cx="200" cy="355" rx="138" ry="106" fill="url(#whiteFur)"/>
        <!-- بقع سوداء كبيرة على الكتفين والأطراف -->
        <path d="M85 315 Q135 275 185 315 Q160 385 95 405 Q65 365 85 315 Z" fill="url(#blackFur)"/>
        <path d="M235 295 Q310 280 340 350 Q315 425 230 415 Q210 350 235 295 Z" fill="url(#blackFur)"/>
        <!-- تظليل أسفل الجسم -->
        <ellipse cx="200" cy="435" rx="135" ry="22" fill="rgba(0,0,0,0.28)"/>

        <!-- الرجل/الحافر المرفوع للتمد لاستقبال البرسيم -->
        <g class="cow-arm-3d" id="cowArm3d">
          <path d="M115 365 Q75 345 55 275" stroke="url(#whiteFur)" stroke-width="44" stroke-linecap="round" fill="none"/>
          <path d="M108 352 Q78 335 65 280" stroke="url(#blackFur)" stroke-width="18" stroke-dasharray="22 28" stroke-linecap="round" fill="none"/>
          <!-- حافر وردي واقعي -->
          <ellipse cx="53" cy="265" rx="24" ry="20" fill="#f5d0d6" stroke="#c48b96" stroke-width="3"/>
          <ellipse cx="48" cy="258" rx="7" ry="5" fill="#e598a8"/>
          <ellipse cx="58" cy="268" rx="7" ry="5" fill="#e598a8"/>
        </g>

        <!-- الرأس الكبير -->
        <g class="cow-head-group">
          <!-- الأذن اليسرى -->
          <g transform="translate(72, 195) rotate(-14)">
            <ellipse cx="0" cy="0" rx="44" ry="22" fill="url(#blackFur)"/>
            <ellipse cx="4" cy="1" rx="27" ry="11" fill="#f48fb1"/>
          </g>
          <!-- الأذن اليمنى -->
          <g transform="translate(318, 195) rotate(14)">
            <ellipse cx="0" cy="0" rx="44" ry="22" fill="url(#whiteFur)"/>
            <ellipse cx="-4" cy="1" rx="27" ry="11" fill="#f48fb1"/>
          </g>

          <!-- القرون -->
          <path d="M135 132 Q118 78 152 88 Q146 108 156 132 Z" fill="url(#hornGrad)" stroke="#5d4037" stroke-width="2"/>
          <path d="M262 132 Q280 78 246 88 Q252 108 242 132 Z" fill="url(#hornGrad)" stroke="#5d4037" stroke-width="2"/>

          <!-- شكل الرأس الأبيض -->
          <path d="M112 210 Q110 125 200 122 Q290 125 288 210 Q282 280 200 285 Q118 280 112 210 Z" fill="url(#whiteFur)"/>

          <!-- بقعة سوداء حول العين اليسرى والجبهة -->
          <path d="M112 210 Q115 135 175 130 Q165 190 128 238 Q108 230 112 210 Z" fill="url(#blackFur)"/>
          <!-- بقعة سوداء على الخد الأيمن -->
          <path d="M276 185 Q295 235 262 265 Q248 225 258 182 Z" fill="url(#blackFur)"/>

          <!-- شعر أبيض ناعم على الجبهة -->
          <path d="M180 130 Q200 165 220 130 Q210 115 200 112 Q190 115 180 130 Z" fill="#ffffff" opacity="0.9"/>

          <!-- العيون اللامعة مع الرموش -->
          <g>
            <!-- العين اليسرى -->
            <ellipse cx="152" cy="205" rx="18" ry="21" fill="#1a0f0a"/>
            <ellipse cx="152" cy="207" rx="13" ry="15" fill="#4e2c1b"/>
            <circle cx="152" cy="207" r="8" fill="#0d0704"/>
            <circle cx="145" cy="198" r="5" fill="#ffffff"/>
            <circle cx="158" cy="214" r="2.5" fill="#ffffff" opacity="0.7"/>
            <!-- رموش -->
            <path d="M132 198 Q124 190 128 184" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
            <path d="M136 188 Q132 178 136 173" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>

            <!-- العين اليمنى -->
            <ellipse cx="245" cy="205" rx="18" ry="21" fill="#1a0f0a"/>
            <ellipse cx="245" cy="207" rx="13" ry="15" fill="#4e2c1b"/>
            <circle cx="245" cy="207" r="8" fill="#0d0704"/>
            <circle cx="238" cy="198" r="5" fill="#ffffff"/>
            <circle cx="251" cy="214" r="2.5" fill="#ffffff" opacity="0.7"/>
            <!-- رموش -->
            <path d="M265 198 Q273 190 269 184" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
            <path d="M261 188 Q265 178 261 173" stroke="#111" stroke-width="3" fill="none" stroke-linecap="round"/>
          </g>

          <!-- الدموع -->
          <ellipse id="tear1" cx="136" cy="232" rx="6" ry="8" fill="#64b5f6" opacity="0.9"/>
          <ellipse id="tear2" cx="260" cy="232" rx="6" ry="8" fill="#64b5f6" opacity="0.9"/>

          <!-- الأنف والفم الواقعي -->
          <g class="snout-group" id="snoutGroup">
            <ellipse cx="200" cy="258" rx="64" ry="44" fill="url(#snoutGrad)" stroke="#b06b7a" stroke-width="2"/>
            <!-- لمعة رطوبة على الأنف -->
            <ellipse cx="182" cy="242" rx="22" ry="10" fill="rgba(255,255,255,0.35)" transform="rotate(-10 182 242)"/>
            <!-- فتحات الأنف -->
            <ellipse cx="174" cy="254" rx="9" ry="13" fill="#5d192a" transform="rotate(-12 174 254)"/>
            <ellipse cx="226" cy="254" rx="9" ry="13" fill="#5d192a" transform="rotate(12 226 254)"/>
            <!-- خط الفم -->
            <path id="mouthLine" d="M170 280 Q200 298 230 280" stroke="#6a1b2a" stroke-width="5" fill="none" stroke-linecap="round"/>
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
    <h3>⚙️ إعدادات بث البقرة</h3>
    <label>اسم حساب تيك توك (بدون @)</label>
    <input type="text" id="cfgUser" placeholder="nova_scrolls">
    <label>مفتاح EulerStream API</label>
    <input type="text" id="cfgKey" placeholder="euler_...">
    <label>رابط صورة بقرة واقعية (اختياري - PNG/JPG)</label>
    <input type="text" id="cfgCowImg" placeholder="https://.../cow.png">
    <div class="modal-actions">
      <button class="btn" onclick="saveSettings()">💾 حفظ وإعادة اتصال</button>
      <button class="btn red" onclick="closeSettings()">إغلاق</button>
    </div>
    <div class="modal-actions">
      <button class="btn blue" onclick="toggleConnection()" id="connBtn">⏹️ إيقاف الربط</button>
      <button class="btn red" onclick="shutdownApp()">⏻ إيقاف التطبيق</button>
    </div>
  </div>
</div>

<script>
const cowWrapper = document.getElementById('cowWrapper');
const flyingItem = document.getElementById('flyingItem');
const tear1 = document.getElementById('tear1');
const tear2 = document.getElementById('tear2');
const crownOverlay = document.getElementById('crownOverlay');
const glassesOverlay = document.getElementById('glassesOverlay');
const cowRealImg = document.getElementById('cowRealImg');
const cowSvg = document.getElementById('cowSvg');

let fullness = 15;
let happiness = 85;
let actionQueue = [];
let busy = false;
let isPaused = false;

function updateBars() {
  fullness = Math.min(100, Math.max(0, fullness));
  happiness = Math.min(100, Math.max(0, happiness));
  document.getElementById('fullPct').innerText = Math.round(fullness) + '%';
  document.getElementById('happyPct').innerText = Math.round(happiness) + '%';
  document.getElementById('fullBar').style.width = fullness + '%';
  document.getElementById('happyBar').style.width = happiness + '%';
}

function showToast(text) {
  if (!text) return;
  const t = document.createElement('div');
  t.className = 'toast-float';
  t.innerText = text;
  document.getElementById('room').appendChild(t);
  setTimeout(() => t.remove(), 2000);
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

function applyCustomCowImage(url) {
  if (url && url.trim().length > 5) {
    cowRealImg.src = url.trim();
    cowRealImg.style.display = 'block';
    cowSvg.style.display = 'none';
  } else {
    cowRealImg.style.display = 'none';
    cowSvg.style.display = 'block';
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
    // تمد إيدها ورقبتها وتاكل البرسيم
    cowWrapper.classList.add('reach');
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
      flyingItem.style.top = '42%';
      flyingItem.style.transform = 'scale(1) rotate(12deg)';
      cowWrapper.classList.add('chew');
      spawnParticles('🌿', 7);
    }, 850);

    setTimeout(() => {
      flyingItem.classList.remove('show');
      flyingItem.style.transform = 'scale(1)';
      cowWrapper.classList.remove('reach', 'chew');
      cowWrapper.classList.add('happy');
      spawnParticles('💚', 8);
      fullness += 12;
      happiness += 8;
      updateBars();
    }, 1750);

    setTimeout(() => {
      cowWrapper.classList.remove('happy');
      processQueue();
    }, 2350);
  }
  else if (action === 'banana') {
    cowWrapper.classList.add('reach');
    flyingItem.innerText = '🍌';
    flyingItem.style.left = '10%';
    flyingItem.style.top = '40%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '46%';
      flyingItem.style.top = '42%';
      cowWrapper.classList.add('chew');
      spawnParticles('🍌', 5);
    }, 550);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      cowWrapper.classList.remove('reach', 'chew');
      cowWrapper.classList.add('happy');
      spawnParticles('✨', 6);
      fullness += 8;
      happiness += 10;
      updateBars();
    }, 1700);
    setTimeout(() => { cowWrapper.classList.remove('happy'); processQueue(); }, 2250);
  }
  else if (action === 'pepper') {
    flyingItem.innerText = '🌶️';
    flyingItem.style.left = '10%';
    flyingItem.style.top = '42%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '47%';
      flyingItem.style.top = '42%';
      cowWrapper.classList.add('spicy');
      spawnParticles('🔥', 9);
      spawnParticles('💨', 5);
      happiness = Math.max(10, happiness - 10);
      updateBars();
    }, 550);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      cowWrapper.classList.remove('spicy');
      processQueue();
    }, 1900);
  }
  else if (action === 'wipe') {
    tear1.setAttribute('opacity', '1');
    tear2.setAttribute('opacity', '1');
    flyingItem.innerText = '🧻';
    flyingItem.style.left = '28%';
    flyingItem.style.top = '36%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '45%';
      flyingItem.style.top = '35%';
      tear1.setAttribute('opacity', '0');
      tear2.setAttribute('opacity', '0');
      spawnParticles('💖', 7);
      happiness += 15;
      updateBars();
    }, 600);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      processQueue();
    }, 1400);
  }
  else if (action === 'crown') {
    crownOverlay.classList.add('on');
    spawnParticles('👑', 6);
    spawnParticles('✨', 8);
    happiness += 12;
    updateBars();
    setTimeout(() => processQueue(), 1300);
  }
  else if (action === 'beauty') {
    glassesOverlay.classList.add('on');
    spawnParticles('✨', 10);
    spawnParticles('💖', 6);
    happiness += 15;
    updateBars();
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
    document.getElementById('cfgCowImg').value = c.cowImageUrl || '';
    document.getElementById('connBtn').innerText = c.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    applyCustomCowImage(c.cowImageUrl);
  });
}
function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

function saveSettings() {
  const username = document.getElementById('cfgUser').value.trim();
  const apiKey = document.getElementById('cfgKey').value.trim();
  const cowImageUrl = document.getElementById('cfgCowImg').value.trim();
  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ username, apiKey, cowImageUrl })
  }).then(r => r.json()).then(res => {
    document.getElementById('connBtn').innerText = res.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    applyCustomCowImage(cowImageUrl);
    alert('تم الحفظ بنجاح');
    closeSettings();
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

// تحميل الصورة الواقعية إن وجدت
fetch('/api/config').then(r => r.json()).then(c => {
  if (c.cowImageUrl) applyCustomCowImage(c.cowImageUrl);
  isPaused = !!c.paused;
  if (isPaused) document.getElementById('pauseBtn').innerText = '▶️ تشغيل';
}).catch(()=>{});

updateBars();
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
  if (url === '/api/config' && req.method === 'GET') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      username: config.username,
      apiKey: config.apiKey,
      cowImageUrl: config.cowImageUrl,
      connected: isConnected,
      paused: config.paused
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
        if (parsed.cowImageUrl !== undefined) config.cowImageUrl = parsed.cowImageUrl.trim();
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

  // إذا وضع المستخدم صورة cow.png في نفس المجلد، اعرضها تلقائياً كصورة واقعية
  if (url === '/cow.png' && fs.existsSync(path.join(__dirname, 'cow.png'))) {
    res.writeHead(200, { 'Content-Type': 'image/png' });
    fs.createReadStream(path.join(__dirname, 'cow.png')).pipe(res);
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

const http = require('http');
const fs = require('fs');
const path = require('path');
const WebSocket = require('ws');
const pkg = require('tiktok-live-connector');
const ConnectionClass = pkg.TikTokLiveConnection || pkg.WebcastPushConnection;

const PORT = process.env.PORT || 3000;
const CONFIG_FILE = path.join(__dirname, 'config.json');
const UPLOAD_FILE = path.join(__dirname, 'cow_upload.png');

// صورة بقرة حقيقية افتراضية عالية الدقة
const DEFAULT_REAL_COW = 'https://upload.wikimedia.org/wikipedia/commons/thumb/0/0c/Cow_female_black_white.jpg/640px-Cow_female_black_white.jpg';

let memoryUploadBase64 = null;

let config = {
  username: process.env.TIKTOK_USERNAME || 'nova_scrolls',
  apiKey: process.env.EULER_API_KEY || 'euler_h373aXoDCVkDQmvrs8sTS6kvhyYwJL7adw68CXMax1G',
  paused: false,
  imageUrl: '',
  videoUrl: '',
  zoom: 1,
  posX: 0,
  posY: 0,
  mouthX: 50,
  mouthY: 58,
  mouthSize: 100,
  jawDrop: 34
};

if (fs.existsSync(CONFIG_FILE)) {
  try { config = Object.assign(config, JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'))); } catch (e) {}
}
if (fs.existsSync(UPLOAD_FILE)) {
  try { memoryUploadBase64 = fs.readFileSync(UPLOAD_FILE).toString('base64'); } catch (e) {}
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
<title>البقرة الحقيقية التفاعلية</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Arial, sans-serif; user-select: none; }
  html, body { width: 100%; height: 100dvh; background: #140904; color: #fff; overflow: hidden; display: flex; flex-direction: column; }

  .room { flex: 1; position: relative; overflow: hidden; background: #261307; }
  #bgCanvas, #cowCanvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
  #cowCanvas { z-index: 10; transition: transform 0.25s ease; }
  #cowCanvas.reach { transform: translateY(-18px) scale(1.03); }
  #cowCanvas.spicy { animation: shake 0.12s infinite; filter: drop-shadow(0 0 25px #ff1744); }
  @keyframes shake {
    0% { transform: translate(0,0) rotate(0deg); }
    25% { transform: translate(-6px,-3px) rotate(-1.5deg); }
    50% { transform: translate(6px,2px) rotate(1.5deg); }
    75% { transform: translate(-4px,2px) rotate(-1deg); }
    100% { transform: translate(0,0) rotate(0deg); }
  }

  .video-overlay { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; z-index: 9; display: none; }
  .video-overlay.playing { display: block; }

  /* قائمة الهدايا اليسرى مثل صورة الهاتف */
  .gift-guide { position: absolute; left: 6px; top: 11%; z-index: 28; display: flex; flex-direction: column; gap: 8px; max-width: 156px; }
  .gift-row { display: flex; align-items: center; gap: 7px; background: linear-gradient(90deg, rgba(255,255,255,0.22), rgba(255,255,255,0.03)); padding: 3px 8px 3px 3px; border-radius: 22px; text-shadow: 0 2px 4px #000; font-weight: 800; font-size: 12px; color: #fff; }
  .gift-row .ic { width: 30px; height: 30px; border-radius: 50%; background: rgba(0,0,0,0.48); display: inline-flex; align-items: center; justify-content: center; font-size: 18px; box-shadow: 0 0 8px rgba(255,255,255,0.4); flex-shrink: 0; }
  .gift-row .sub { font-size: 10px; color: #ffd54f; display: block; font-weight: bold; }

  .mult-pop { position: absolute; left: 32%; top: 43%; font-size: 34px; font-weight: 900; font-style: italic; color: #fff; text-shadow: 0 0 12px #000, 0 2px 6px #000; z-index: 25; opacity: 0; transform: scale(0.5); transition: all 0.25s cubic-bezier(0.34,1.56,0.64,1); pointer-events: none; direction: ltr; }
  .mult-pop.show { opacity: 1; transform: scale(1.15); }

  .flying-item { position: absolute; font-size: 58px; z-index: 26; opacity: 0; pointer-events: none; transition: all 0.55s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 12px rgba(0,255,100,0.9)); }
  .flying-item.show { opacity: 1; }

  .overlay-emoji { position: absolute; z-index: 24; pointer-events: none; transform: translate(-50%, -50%) scale(0); transition: transform 0.35s cubic-bezier(0.34,1.56,0.64,1); filter: drop-shadow(0 4px 10px rgba(0,0,0,0.6)); }
  .overlay-emoji.on { transform: translate(-50%, -50%) scale(1); }
  #crownOverlay { font-size: 68px; }
  #glassesOverlay { font-size: 56px; }
  #tissueOverlay { font-size: 56px; }

  .toast-float { position: absolute; top: 8%; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.86); border: 2px solid #ffd54f; color: #fff; padding: 6px 16px; border-radius: 22px; font-weight: bold; font-size: 13px; z-index: 40; animation: popFade 2s forwards; white-space: nowrap; }
  @keyframes popFade { 0% { opacity: 0; transform: translateX(-50%) scale(0.7); } 15% { opacity: 1; transform: translateX(-50%) scale(1.06); } 80% { opacity: 1; } 100% { opacity: 0; transform: translateX(-50%) translateY(-20px); } }

  .particle { position: absolute; font-size: 26px; pointer-events: none; z-index: 35; animation: flyUp 1.1s forwards ease-out; }
  @keyframes flyUp { 0% { opacity: 1; transform: translate(0,0) scale(0.8); } 100% { opacity: 0; transform: translate(var(--dx), var(--dy)) scale(1.4); } }

  .bottom { height: 54px; background: #160a04; border-top: 1px solid #5d4037; display: flex; align-items: center; justify-content: space-between; padding: 0 8px; z-index: 30; gap: 5px; }
  .conn { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: bold; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #f44336; }
  .dot.online { background: #00e676; box-shadow: 0 0 8px #00e676; }
  .btn { background: #4e342e; color: #fff; border: 1px solid #ffb74d; padding: 7px 9px; border-radius: 8px; font-size: 12px; font-weight: bold; cursor: pointer; }
  .btn.blue { background: #162c4a; border-color: #42a5f5; }
  .btn.red { background: #4a1c1c; border-color: #e53935; }

  .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.88); display: none; align-items: center; justify-content: center; z-index: 100; padding: 12px; overflow-y: auto; }
  .modal.open { display: flex; }
  .modal-box { background: #1b221b; border: 2px solid #d4af37; border-radius: 14px; width: 100%; max-width: 420px; padding: 15px; display: flex; flex-direction: column; gap: 8px; margin: auto; }
  .modal-box h3 { color: #ffd700; text-align: center; font-size: 17px; }
  .modal-box label { font-size: 12px; color: #b0bec5; margin-bottom: -4px; }
  .modal-box input[type="text"] { background: #0d140d; border: 1px solid #455a64; color: #fff; padding: 8px; border-radius: 8px; font-size: 12px; direction: ltr; }
  .modal-box input[type="file"] { background: #0d140d; border: 1px dashed #ffd54f; color: #fff; padding: 8px; border-radius: 8px; font-size: 12px; }
  .slider-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #ffe0b2; }
  .slider-row input { flex: 1; }
  .modal-actions { display: flex; gap: 7px; margin-top: 4px; flex-wrap: wrap; }
  .modal-actions button { flex: 1; padding: 9px; font-size: 12px; min-width: 100px; }
</style>
</head>
<body>

<div class="room" id="room">
  <canvas id="bgCanvas"></canvas>
  <video id="eatVideo" class="video-overlay" muted playsinline loop></video>
  <canvas id="cowCanvas"></canvas>

  <div class="mult-pop" id="multPop">1x</div>
  <div class="overlay-emoji" id="crownOverlay">👑</div>
  <div class="overlay-emoji" id="glassesOverlay">🕶️</div>
  <div class="overlay-emoji" id="tissueOverlay">🧻</div>
  <div class="flying-item" id="flyingItem">🌿</div>

  <div class="gift-guide">
    <div class="gift-row"><span class="ic">🌹</span><div>اكلها برسيم / وردة<span class="sub">تمد راسها وتمضغ</span></div></div>
    <div class="gift-row"><span class="ic">🧻</span><div>امسح دموعي<span class="sub">240 🪙</span></div></div>
    <div class="gift-row"><span class="ic">🍌</span><div>اكلها موزة<span class="sub">100 🪙</span></div></div>
    <div class="gift-row"><span class="ic">🌶️</span><div>اكلها فلفل<span class="sub">5 🪙</span></div></div>
    <div class="gift-row"><span class="ic">👑</span><div>البسها تاج<span class="sub">50 🪙</span></div></div>
    <div class="gift-row"><span class="ic">✨</span><div>لحظة الجمال<span class="sub">20 🪙</span></div></div>
  </div>
</div>

<div class="bottom">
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
    <h3>⚙️ إعدادات البقرة الحقيقية</h3>
    <label>اسم حساب تيك توك (بدون @)</label>
    <input type="text" id="cfgUser" placeholder="nova_scrolls">
    <label>مفتاح EulerStream API</label>
    <input type="text" id="cfgKey" placeholder="euler_...">
    <label>رابط صورة بقرة واقعية (URL)</label>
    <input type="text" id="cfgImgUrl" placeholder="https://.../cow.jpg">

    <label>📷 أو ارفع صورة البقرة الحقيقية من الاستوديو</label>
    <input type="file" id="cowPhotoInput" accept="image/*">

    <label>🎬 رابط فيديو بقرة تاكل (اختياري MP4)</label>
    <input type="text" id="cfgVidUrl" placeholder="https://.../cow-eat.mp4">

    <div class="slider-row"><span>تكبير</span><input type="range" id="zoomRange" min="0.6" max="2.5" step="0.05" value="1"></div>
    <div class="slider-row"><span>حركة أفقية</span><input type="range" id="posXRange" min="-120" max="120" step="2" value="0"></div>
    <div class="slider-row"><span>حركة عمودية</span><input type="range" id="posYRange" min="-120" max="120" step="2" value="0"></div>
    <div class="slider-row"><span>مكان الفم أفقياً %</span><input type="range" id="mouthXRange" min="10" max="90" step="1" value="50"></div>
    <div class="slider-row"><span>مكان الفم عمودياً %</span><input type="range" id="mouthYRange" min="15" max="90" step="1" value="58"></div>
    <div class="slider-row"><span>عرض الفم</span><input type="range" id="mouthSizeRange" min="50" max="220" step="5" value="100"></div>
    <div class="slider-row"><span>مقدار فتح الفك</span><input type="range" id="jawDropRange" min="10" max="80" step="2" value="34"></div>

    <div class="modal-actions">
      <button class="btn" onclick="previewChew()">👄 تجربة فتح الفم</button>
      <button class="btn" onclick="saveSettings()">💾 حفظ</button>
      <button class="btn red" onclick="closeSettings()">إغلاق</button>
    </div>
    <div class="modal-actions">
      <button class="btn blue" onclick="toggleConnection()" id="connBtn">⏹️ إيقاف الربط</button>
      <button class="btn red" onclick="shutdownApp()">⏻ إيقاف التطبيق</button>
    </div>
  </div>
</div>

<script>
const room = document.getElementById('room');
const bgCanvas = document.getElementById('bgCanvas');
const cowCanvas = document.getElementById('cowCanvas');
const bCtx = bgCanvas.getContext('2d');
const cCtx = cowCanvas.getContext('2d');
const eatVideo = document.getElementById('eatVideo');
const flyingItem = document.getElementById('flyingItem');
const multPop = document.getElementById('multPop');
const crownOverlay = document.getElementById('crownOverlay');
const glassesOverlay = document.getElementById('glassesOverlay');
const tissueOverlay = document.getElementById('tissueOverlay');

let isPaused = false;
let cowImg = new Image();
cowImg.crossOrigin = 'anonymous';
let imgLoaded = false;

let currentConfig = {
  imageUrl: '',
  videoUrl: '',
  zoom: 1,
  posX: 0,
  posY: 0,
  mouthX: 50,
  mouthY: 58,
  mouthSize: 100,
  jawDrop: 34
};

let tempPhotoData = '';
let activeUrl = '';

// حالة البقرة الحية
const state = {
  chewing: 0,
  chewPhase: 0,
  mouthOpen: 0,
  reach: 0,
  spicy: 0,
  happy: 0,
  blink: 0,
  blinkTimer: 0,
  foodInMouth: '',
  videoPlaying: false
};

function loadCowSource(src) {
  activeUrl = src;
  cowImg = new Image();
  cowImg.crossOrigin = 'anonymous';
  cowImg.onload = () => { imgLoaded = true; };
  cowImg.onerror = () => {
    if (src !== 'https://upload.wikimedia.org/wikipedia/commons/thumb/0/0c/Cow_female_black_white.jpg/640px-Cow_female_black_white.jpg') {
      cowImg.src = 'https://upload.wikimedia.org/wikipedia/commons/thumb/0/0c/Cow_female_black_white.jpg/640px-Cow_female_black_white.jpg';
    }
  };
  cowImg.src = src;
}

function resize() {
  const r = room.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  bgCanvas.width = r.width * dpr; bgCanvas.height = r.height * dpr;
  cowCanvas.width = r.width * dpr; cowCanvas.height = r.height * dpr;
  bCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  cCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener('resize', resize);

// ===== خلفية الغرفة الدافئة + اللوحة الذهبية + الكنبة الوردية =====
function drawRoom(ctx, W, H) {
  const g = ctx.createRadialGradient(W * 0.22, H * 0.35, 20, W * 0.3, H * 0.4, Math.max(W, H) * 1.1);
  g.addColorStop(0, '#fff8d6');
  g.addColorStop(0.25, '#ffd180');
  g.addColorStop(0.6, '#dc8a52');
  g.addColorStop(1, '#7a3b1e');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  // اللمبة
  const lg = ctx.createRadialGradient(W * 0.15, H * 0.32, 4, W * 0.15, H * 0.32, W * 0.26);
  lg.addColorStop(0, 'rgba(255,253,210,0.95)');
  lg.addColorStop(0.4, 'rgba(255,200,80,0.45)');
  lg.addColorStop(1, 'rgba(255,150,0,0)');
  ctx.fillStyle = lg;
  ctx.beginPath(); ctx.arc(W * 0.15, H * 0.32, W * 0.26, 0, Math.PI * 2); ctx.fill();

  ctx.fillStyle = '#5d4037';
  ctx.fillRect(W * 0.14, H * 0.36, W * 0.02, H * 0.18);
  ctx.fillStyle = '#ffe082';
  ctx.beginPath(); ctx.ellipse(W * 0.15, H * 0.31, W * 0.07, H * 0.06, 0, 0, Math.PI * 2); ctx.fill();

  // اللوحة الذهبية (3 بقرات)
  const fx = W * 0.63, fy = H * 0.09, fw = W * 0.27, fh = H * 0.16;
  const fg = ctx.createLinearGradient(fx, fy, fx + fw, fy + fh);
  fg.addColorStop(0, '#ffe082'); fg.addColorStop(0.5, '#b8860b'); fg.addColorStop(1, '#ffd54f');
  ctx.fillStyle = fg; ctx.fillRect(fx, fy, fw, fh);
  ctx.fillStyle = '#81d4fa'; ctx.fillRect(fx + 8, fy + 8, fw - 16, fh - 16);
  ctx.fillStyle = '#66bb6a'; ctx.fillRect(fx + 8, fy + fh * 0.55, fw - 16, fh * 0.45 - 8);
  const mCow = (cx, cy, c1, c2) => {
    ctx.fillStyle = c1; ctx.beginPath(); ctx.ellipse(cx, cy, fw * 0.09, fh * 0.2, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = c2; ctx.beginPath(); ctx.ellipse(cx - fw * 0.03, cy, fw * 0.04, fh * 0.12, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cx + fw * 0.04, cy - fh * 0.05, fw * 0.045, fh * 0.1, 0, 0, Math.PI * 2); ctx.fill();
  };
  mCow(fx + fw * 0.3, fy + fh * 0.58, '#222', '#111');
  mCow(fx + fw * 0.53, fy + fh * 0.56, '#f5f5f5', '#222');
  mCow(fx + fw * 0.76, fy + fh * 0.58, '#c65d3b', '#7f2d19');

  // الكنبة الوردية المنفوشة
  const sy = H * 0.62;
  const sg = ctx.createRadialGradient(W * 0.5, sy + 30, 20, W * 0.5, sy + 80, W * 0.7);
  sg.addColorStop(0, '#ffcdd2'); sg.addColorStop(0.45, '#f48fb1'); sg.addColorStop(0.85, '#ec407a'); sg.addColorStop(1, '#ad1457');
  ctx.fillStyle = sg;
  ctx.beginPath(); ctx.roundRect(W * 0.02, sy, W * 0.96, H * 0.40, 65); ctx.fill();
  ctx.fillStyle = '#f8bbd0';
  ctx.beginPath(); ctx.roundRect(0, H * 0.86, W, H * 0.14, 30); ctx.fill();
  ctx.strokeStyle = 'rgba(255,255,255,0.45)'; ctx.lineWidth = 3;
  for (let x = 0; x < W; x += 24) { ctx.beginPath(); ctx.moveTo(x, H * 0.87); ctx.lineTo(x + 8, H); ctx.stroke(); }
}

// ===== رسم الصورة الحقيقية مع تحريك الفك الحقيقي للبقرة (Cutout Puppet) =====
function drawRealCowPhoto(ctx, W, H, time) {
  ctx.clearRect(0, 0, W, H);
  if (!imgLoaded) return;

  const cfg = currentConfig;
  const zoom = cfg.zoom || 1;
  const posX = cfg.posX || 0;
  const posY = cfg.posY || 0;

  // اهتزاز للفلفل وقفزة سعادة
  let shakeX = 0, shakeY = 0, tilt = 0;
  if (state.spicy > 0) { shakeX = Math.sin(time * 0.08) * 6; shakeY = Math.cos(time * 0.07) * 4; }
  if (state.happy > 0) { shakeY += -Math.abs(Math.sin(time * 0.02)) * 8; }
  if (state.reach > 0) { shakeY += -12; tilt = -0.02; }
  // تنفس هادئ
  const breathe = Math.sin(time * 0.0025) * 0.008;

  ctx.save();
  ctx.translate(W / 2 + posX + shakeX, H / 2 + posY + shakeY);
  ctx.rotate(tilt);
  ctx.scale(zoom * (1 + breathe), zoom * (1 + breathe));

  // حساب أبعاد الصورة بشكل contain
  const imgRatio = cowImg.width / cowImg.height;
  const canvasRatio = W / H;
  let drawW, drawH;
  if (imgRatio > canvasRatio) { drawW = W; drawH = W / imgRatio; }
  else { drawH = H; drawW = H * imgRatio; }

  const dx = -drawW / 2;
  const dy = -drawH / 2;

  // 1) رسم الصورة الأساسية كاملة
  ctx.drawImage(cowImg, dx, dy, drawW, drawH);

  // 2) حساب مكان الفم على الشاشة
  const mX = (W * (cfg.mouthX / 100)) - (W / 2 + posX);
  const mY = (H * (cfg.mouthY / 100)) - (H / 2 + posY);
  const mW = W * (cfg.mouthSize / 100) * 0.38;
  const mH = mW * 0.34;
  const drop = (cfg.jawDrop || 34) * state.mouthOpen;

  if (drop > 1) {
    // فتحة الفم الداكنة خلف الفك المتحرك
    ctx.save();
    ctx.fillStyle = 'rgba(45, 6, 14, 0.88)';
    ctx.beginPath();
    ctx.ellipse(mX, mY + drop * 0.35, mW * 0.78, drop * 0.68, 0, 0, Math.PI * 2);
    ctx.fill();

    // لسان/داخل فم واقعي خفيف
    ctx.fillStyle = 'rgba(180, 55, 75, 0.55)';
    ctx.beginPath();
    ctx.ellipse(mX, mY + drop * 0.55, mW * 0.42, drop * 0.32, 0, 0, Math.PI * 2);
    ctx.fill();

    // لو في أكل داخل التم (برسيم / وردة / موزة)
    if (state.foodInMouth) {
      ctx.font = Math.round(mW * 0.95) + 'px serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(state.foodInMouth, mX, mY + drop * 0.32);
    }
    ctx.restore();

    // 3) قص الفك السفلي الحقيقي من الصورة نفسها وتنزيله لتحت
    ctx.save();
    ctx.beginPath();
    ctx.ellipse(mX, mY + drop + mH * 0.35, mW * 0.95, mH * 0.72, 0, 0, Math.PI * 2);
    ctx.clip();
    // إعادة رسم نفس الصورة لكن منزاحة لتحت بمقدار drop
    ctx.drawImage(cowImg, dx, dy + drop, drawW, drawH);
    // ظل خفيف أعلى الفك المتحرك يعطي عمق واقعي
    const sh = ctx.createLinearGradient(0, mY - 4, 0, mY + drop * 0.9 + 8);
    sh.addColorStop(0, 'rgba(0,0,0,0.42)');
    sh.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = sh;
    ctx.fillRect(mX - mW * 1.1, mY - 4, mW * 2.2, drop * 0.9 + 12);
    ctx.restore();
  }

  // 4) خيوط عشب تطلع من التم أثناء المضغ
  if (state.chewing > 0) {
    ctx.strokeStyle = '#43a047';
    ctx.lineWidth = 4;
    ctx.lineCap = 'round';
    for (let i = -2; i <= 2; i++) {
      ctx.beginPath();
      ctx.moveTo(mX + i * 9, mY + drop * 0.25);
      ctx.quadraticCurveTo(mX + i * 12 + Math.sin(time * 0.025 + i) * 7, mY + drop * 0.9, mX + i * 14 - 4, mY + drop + 28);
      ctx.stroke();
    }
  }

  // 5) الدموع الحقيقية عند البكاء (شريحة لامعة)
  if (state.tears) {
    ctx.fillStyle = 'rgba(120, 200, 255, 0.85)';
    ctx.beginPath(); ctx.ellipse(mX - mW * 0.5, mY - mH * 0.7, 6, 12, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(mX + mW * 0.5, mY - mH * 0.7, 6, 12, 0, 0, Math.PI * 2); ctx.fill();
  }

  ctx.restore();
}

// ===== حلقة الرسم =====
let lastT = performance.now();
function loop(now) {
  const dt = Math.min(60, now - lastT);
  lastT = now;
  const r = room.getBoundingClientRect();

  if (state.chewing > 0) {
    state.chewing -= dt;
    state.chewPhase += dt * 0.022;
    state.mouthOpen = 0.45 + Math.sin(state.chewPhase) * 0.55;
    if (state.chewing <= 0) {
      state.mouthOpen = 0;
      state.foodInMouth = '';
      if (state.videoPlaying) { eatVideo.pause(); eatVideo.classList.remove('playing'); state.videoPlaying = false; }
    }
  } else {
    state.mouthOpen = Math.max(0, Math.sin(now * 0.0025) * 0.08);
  }
  if (state.reach > 0) state.reach -= dt;
  if (state.spicy > 0) state.spicy -= dt;
  if (state.happy > 0) state.happy -= dt;

  drawRoom(bCtx, r.width, r.height);
  drawRealCowPhoto(cCtx, r.width, r.height, now);
  requestAnimationFrame(loop);
}

// ===== صوت مضغ واقعي =====
let audioCtx = null;
function playChewSound() {
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    for (let i = 0; i < 5; i++) {
      setTimeout(() => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(150 + Math.random() * 70, audioCtx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(60, audioCtx.currentTime + 0.09);
        gain.gain.setValueAtTime(0.09, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.1);
        osc.connect(gain); gain.connect(audioCtx.destination);
        osc.start(); osc.stop(audioCtx.currentTime + 0.11);
      }, i * 190);
    }
  } catch (e) {}
}

function showToast(text) {
  if (!text) return;
  const t = document.createElement('div');
  t.className = 'toast-float';
  t.innerText = text;
  room.appendChild(t);
  setTimeout(() => t.remove(), 2000);
}
function spawnParticles(sym, count) {
  for (let i = 0; i < count; i++) {
    const p = document.createElement('div');
    p.className = 'particle';
    p.innerText = sym;
    p.style.left = (42 + Math.random() * 16) + '%';
    p.style.top = (38 + Math.random() * 14) + '%';
    p.style.setProperty('--dx', (Math.random() * 160 - 80) + 'px');
    p.style.setProperty('--dy', (-Math.random() * 140 - 40) + 'px');
    room.appendChild(p);
    setTimeout(() => p.remove(), 1150);
  }
}
function showMult(t) {
  multPop.innerText = t || '1x';
  multPop.classList.add('show');
  clearTimeout(multPop._t);
  multPop._t = setTimeout(() => multPop.classList.remove('show'), 1500);
}

// ===== تشغيل حركات الأكل الحقيقية =====
let queue = [], busy = false;
function triggerCowAction(action, label, user) {
  if (isPaused) return;
  queue.push({ action, label, user });
  if (!busy) processQueue();
}

function processQueue() {
  if (queue.length === 0) { busy = false; return; }
  busy = true;
  const { action, label, user } = queue.shift();
  showToast((user ? user + ': ' : '') + (label || action));

  const mX = currentConfig.mouthX;
  const mY = currentConfig.mouthY;

  if (action === 'clover') {
    showMult('1x');
    state.reach = 900;
    if (currentConfig.videoUrl) {
      eatVideo.src = currentConfig.videoUrl;
      eatVideo.classList.add('playing');
      eatVideo.play().catch(()=>{});
      state.videoPlaying = true;
    }
    flyingItem.innerText = '🌿';
    flyingItem.style.left = '8%'; flyingItem.style.top = '48%';
    flyingItem.classList.add('show');
    setTimeout(() => { flyingItem.style.left = mX + '%'; flyingItem.style.top = mY + '%'; flyingItem.style.transform = 'scale(0.55)'; }, 650);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      state.foodInMouth = '🌿';
      state.chewing = 1700;
      state.happy = 1200;
      playChewSound();
      spawnParticles('🌿', 9);
    }, 1100);
    setTimeout(() => { spawnParticles('💚', 8); busy = false; processQueue(); }, 2300);
  }
  else if (action === 'banana') {
    showMult('100x');
    state.reach = 800;
    flyingItem.innerText = '🍌';
    flyingItem.style.left = '10%'; flyingItem.style.top = '44%';
    flyingItem.classList.add('show');
    setTimeout(() => { flyingItem.style.left = mX + '%'; flyingItem.style.top = mY + '%'; flyingItem.style.transform = 'scale(0.55)'; }, 550);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      state.foodInMouth = '🍌';
      state.chewing = 1600;
      state.happy = 1200;
      playChewSound();
      spawnParticles('🍌', 6);
    }, 1000);
    setTimeout(() => { busy = false; processQueue(); }, 2200);
  }
  else if (action === 'pepper') {
    flyingItem.innerText = '🌶️';
    flyingItem.style.left = '10%'; flyingItem.style.top = '46%';
    flyingItem.classList.add('show');
    setTimeout(() => { flyingItem.style.left = mX + '%'; flyingItem.style.top = mY + '%'; flyingItem.style.transform = 'scale(0.55)'; }, 500);
    setTimeout(() => {
      flyingItem.classList.remove('show');
      state.foodInMouth = '🌶️';
      state.spicy = 1600;
      state.chewing = 900;
      spawnParticles('🔥', 10);
      spawnParticles('💨', 6);
    }, 950);
    setTimeout(() => { busy = false; processQueue(); }, 2100);
  }
  else if (action === 'wipe') {
    state.tears = true;
    tissueOverlay.style.left = (mX - 10) + '%';
    tissueOverlay.style.top = (mY - 14) + '%';
    tissueOverlay.classList.add('on');
    setTimeout(() => {
      state.tears = false;
      tissueOverlay.classList.remove('on');
      state.happy = 1300;
      spawnParticles('💖', 8);
    }, 1000);
    setTimeout(() => { busy = false; processQueue(); }, 1500);
  }
  else if (action === 'crown') {
    crownOverlay.style.left = mX + '%';
    crownOverlay.style.top = Math.max(12, mY - 38) + '%';
    crownOverlay.classList.add('on');
    state.happy = 1200;
    spawnParticles('👑', 7);
    setTimeout(() => { busy = false; processQueue(); }, 1400);
  }
  else if (action === 'beauty') {
    glassesOverlay.style.left = mX + '%';
    glassesOverlay.style.top = Math.max(18, mY - 24) + '%';
    glassesOverlay.classList.add('on');
    state.happy = 1400;
    spawnParticles('✨', 10);
    setTimeout(() => { busy = false; processQueue(); }, 1500);
  }
  else {
    busy = false;
  }
}

// ===== الإعدادات والمعاينة =====
function readSliders() {
  currentConfig.zoom = parseFloat(document.getElementById('zoomRange').value);
  currentConfig.posX = parseFloat(document.getElementById('posXRange').value);
  currentConfig.posY = parseFloat(document.getElementById('posYRange').value);
  currentConfig.mouthX = parseFloat(document.getElementById('mouthXRange').value);
  currentConfig.mouthY = parseFloat(document.getElementById('mouthYRange').value);
  currentConfig.mouthSize = parseFloat(document.getElementById('mouthSizeRange').value);
  currentConfig.jawDrop = parseFloat(document.getElementById('jawDropRange').value);
}

['zoomRange','posXRange','posYRange','mouthXRange','mouthYRange','mouthSizeRange','jawDropRange'].forEach(id => {
  document.getElementById(id).addEventListener('input', readSliders);
});

function previewChew() {
  readSliders();
  state.mouthOpen = 1;
  state.chewing = 1400;
  state.foodInMouth = '🌿';
  playChewSound();
}

function openSettings() {
  document.getElementById('settingsModal').classList.add('open');
  fetch('/api/config').then(r => r.json()).then(c => {
    currentConfig = Object.assign(currentConfig, c);
    document.getElementById('cfgUser').value = c.username || '';
    document.getElementById('cfgKey').value = c.apiKey || '';
    document.getElementById('cfgImgUrl').value = c.imageUrl || '';
    document.getElementById('cfgVidUrl').value = c.videoUrl || '';
    document.getElementById('zoomRange').value = c.zoom || 1;
    document.getElementById('posXRange').value = c.posX || 0;
    document.getElementById('posYRange').value = c.posY || 0;
    document.getElementById('mouthXRange').value = c.mouthX || 50;
    document.getElementById('mouthYRange').value = c.mouthY || 58;
    document.getElementById('mouthSizeRange').value = c.mouthSize || 100;
    document.getElementById('jawDropRange').value = c.jawDrop || 34;
    document.getElementById('connBtn').innerText = c.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    if (c.hasUpload) loadCowSource('/cow_upload.png?t=' + Date.now());
    else if (c.imageUrl) loadCowSource(c.imageUrl);
    else loadCowSource('${DEFAULT_REAL_COW}');
  });
}
function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

document.getElementById('cowPhotoInput').addEventListener('change', ev => {
  const f = ev.target.files[0];
  if (!f) return;
  const rd = new FileReader();
  rd.onload = () => {
    tempPhotoData = rd.result;
    loadCowSource(tempPhotoData);
  };
  rd.readAsDataURL(f);
});

function saveSettings() {
  readSliders();
  fetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: document.getElementById('cfgUser').value.trim(),
      apiKey: document.getElementById('cfgKey').value.trim(),
      imageUrl: document.getElementById('cfgImgUrl').value.trim(),
      videoUrl: document.getElementById('cfgVidUrl').value.trim(),
      zoom: currentConfig.zoom,
      posX: currentConfig.posX,
      posY: currentConfig.posY,
      mouthX: currentConfig.mouthX,
      mouthY: currentConfig.mouthY,
      mouthSize: currentConfig.mouthSize,
      jawDrop: currentConfig.jawDrop,
      photoData: tempPhotoData || undefined
    })
  }).then(r => r.json()).then(() => {
    tempPhotoData = '';
    alert('تم الحفظ ✅');
    closeSettings();
  });
}

function togglePause() {
  isPaused = !isPaused;
  document.getElementById('pauseBtn').innerText = isPaused ? '▶️ تشغيل' : '⏸️ إيقاف';
  fetch('/api/pause', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ paused: isPaused }) });
}
function toggleConnection() {
  fetch('/api/toggle', { method: 'POST' }).then(r => r.json()).then(res => {
    document.getElementById('connBtn').innerText = res.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
  });
}
function shutdownApp() {
  if (!confirm('بدك توقف التطبيق؟')) return;
  fetch('/api/shutdown', { method: 'POST' }).catch(()=>{});
}

// ===== WebSocket =====
const WS_URL = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host;
function connectWS() {
  const ws = new WebSocket(WS_URL);
  ws.onopen = () => { document.getElementById('wsDot').classList.add('online'); document.getElementById('wsText').innerText = 'متصل ✅'; };
  ws.onclose = () => { document.getElementById('wsDot').classList.remove('online'); document.getElementById('wsText').innerText = 'انقطع - إعادة محاولة...'; setTimeout(connectWS, 3000); };
  ws.onmessage = ev => {
    try {
      const d = JSON.parse(ev.data);
      if (d.type === 'cow') triggerCowAction(d.action, d.label, d.user);
    } catch (e) {}
  };
}

resize();
requestAnimationFrame(loop);

fetch('/api/config').then(r => r.json()).then(c => {
  currentConfig = Object.assign(currentConfig, c);
  if (c.hasUpload) loadCowSource('/cow_upload.png?t=' + Date.now());
  else if (c.imageUrl) loadCowSource(c.imageUrl);
  else loadCowSource('${DEFAULT_REAL_COW}');
  isPaused = !!c.paused;
}).catch(() => loadCowSource('${DEFAULT_REAL_COW}'));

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
  if (url === '/api/health' || url === '/ping') { res.writeHead(200); res.end('ok'); return; }

  if (url === '/cow_upload.png') {
    if (memoryUploadBase64) {
      res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' });
      res.end(Buffer.from(memoryUploadBase64, 'base64'));
      return;
    }
    if (fs.existsSync(UPLOAD_FILE)) {
      res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' });
      fs.createReadStream(UPLOAD_FILE).pipe(res);
      return;
    }
    res.writeHead(404); res.end('not found'); return;
  }

  if (url === '/api/config' && req.method === 'GET') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      username: config.username,
      apiKey: config.apiKey,
      connected: isConnected,
      paused: config.paused,
      imageUrl: config.imageUrl || '',
      videoUrl: config.videoUrl || '',
      hasUpload: !!memoryUploadBase64 || fs.existsSync(UPLOAD_FILE),
      zoom: config.zoom,
      posX: config.posX,
      posY: config.posY,
      mouthX: config.mouthX,
      mouthY: config.mouthY,
      mouthSize: config.mouthSize,
      jawDrop: config.jawDrop
    }));
    return;
  }

  if (url === '/api/config' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => body += chunk);
    req.on('end', () => {
      try {
        const p = JSON.parse(body);
        if (p.username) config.username = p.username.replace(/^@/, '').trim();
        if (p.apiKey) config.apiKey = p.apiKey.trim();
        if (p.imageUrl !== undefined) config.imageUrl = p.imageUrl;
        if (p.videoUrl !== undefined) config.videoUrl = p.videoUrl;
        if (p.zoom !== undefined) config.zoom = p.zoom;
        if (p.posX !== undefined) config.posX = p.posX;
        if (p.posY !== undefined) config.posY = p.posY;
        if (p.mouthX !== undefined) config.mouthX = p.mouthX;
        if (p.mouthY !== undefined) config.mouthY = p.mouthY;
        if (p.mouthSize !== undefined) config.mouthSize = p.mouthSize;
        if (p.jawDrop !== undefined) config.jawDrop = p.jawDrop;
        if (p.photoData && p.photoData.startsWith('data:image/')) {
          memoryUploadBase64 = p.photoData.split(',')[1];
          try { fs.writeFileSync(UPLOAD_FILE, Buffer.from(memoryUploadBase64, 'base64')); } catch (e) {}
        }
        saveConfig();
        connectToTikTok();
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: true, connected: true }));
      } catch (e) { res.writeHead(400); res.end('bad'); }
    });
    return;
  }

  if (url === '/api/toggle' && req.method === 'POST') {
    if (isConnected) { stopTikTok(); res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ connected: false })); }
    else { connectToTikTok(); res.writeHead(200, {'Content-Type':'application/json'}); res.end(JSON.stringify({ connected: true })); }
    return;
  }
  if (url === '/api/pause' && req.method === 'POST') {
    let b = ''; req.on('data', c => b += c);
    req.on('end', () => { try { config.paused = !!JSON.parse(b).paused; saveConfig(); } catch(e){} res.writeHead(200); res.end('{}'); });
    return;
  }
  if (url === '/api/shutdown' && req.method === 'POST') {
    res.writeHead(200); res.end('{}'); setTimeout(() => process.exit(0), 300); return;
  }

  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(HTML_COW);
});

const wss = new WebSocket.Server({ server });
function broadcast(d) { wss.clients.forEach(c => { if (c.readyState === WebSocket.OPEN) c.send(JSON.stringify(d)); }); }
function stopTikTok() { if (connection) { try { connection.disconnect(); } catch(e){} connection = null; } isConnected = false; }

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
    connection.connect().then(st => console.log('✅ متصل @' + config.username + ' room ' + st.roomId)).catch(e => {
      isConnected = false; console.error('❌ فشل الاتصال:', e.message || e);
      setTimeout(() => { if (!isConnected) connectToTikTok(); }, 15000);
    });
    connection.on('chat', d => {
      const u = d.user?.uniqueId || 'user', m = d.comment || '';
      const t = m.toLowerCase();
      if (t.includes('موز') || t.includes('فلفل') || t.includes('امسح') || t.includes('تاج') || t.includes('جمال') || t.includes('برسيم')) {
        broadcast({ type: 'cow', action: detectCowAction(m), label: m, user: u });
      }
    });
    connection.on('gift', d => {
      const u = d.user?.uniqueId || 'user';
      const gn = d.giftName || d.gift?.name || 'Gift';
      const cnt = d.repeatCount || d.repeat_count || 1;
      const act = detectCowAction(gn);
      broadcast({ type: 'cow', action: act, label: gn + ' x' + cnt, user: u });
    });
    connection.on('disconnected', () => { isConnected = false; setTimeout(() => { if (!isConnected) connectToTikTok(); }, 10000); });
  } catch (e) { isConnected = false; }
}

process.on('uncaughtException', e => console.error('⚠️', e.message));
process.on('unhandledRejection', e => console.error('⚠️', e.message));
server.listen(PORT, '0.0.0.0', () => { console.log('✅ البقرة الحقيقية شغالة على ' + PORT); connectToTikTok(); });

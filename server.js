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
  posY: 0,
  mouthX: 50,   // نسبة مكان الفم أفقياً %
  mouthY: 52,   // نسبة مكان الفم عمودياً %
  mouthSize: 100 // حجم فتحة الفم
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
<title>البقرة التفاعلية الحقيقية</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Arial, sans-serif; user-select: none; }
  html, body { width: 100%; height: 100dvh; background: #140904; color: #fff; overflow: hidden; display: flex; flex-direction: column; }

  .room { flex: 1; position: relative; overflow: hidden; background: #1a0d06; display: flex; justify-content: center; align-items: flex-end; }

  /* خلفية الغرفة الدافئة بالـ Canvas */
  #sceneCanvas { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 1; }

  /* واجهة الهدايا يسار مثل صورة البث تماماً */
  .gift-guide { position: absolute; left: 6px; top: 11%; z-index: 28; display: flex; flex-direction: column; gap: 8px; max-width: 158px; direction: rtl; }
  .gift-row { display: flex; align-items: center; gap: 7px; background: linear-gradient(90deg, rgba(255,255,255,0.22), rgba(255,255,255,0.03)); padding: 3px 8px 3px 3px; border-radius: 22px; text-shadow: 0 2px 4px #000; font-weight: 800; font-size: 12px; color: #fff; }
  .gift-row .ic { width: 30px; height: 30px; border-radius: 50%; background: rgba(0,0,0,0.45); display: inline-flex; align-items: center; justify-content: center; font-size: 18px; box-shadow: 0 0 8px rgba(255,255,255,0.4); flex-shrink: 0; }
  .gift-row .sub { font-size: 10px; color: #ffd54f; display: block; font-weight: bold; }

  /* حاوية الصورة المرفوعة (إن وجدت) */
  .photo-layer { position: absolute; inset: 0; z-index: 5; display: none; justify-content: center; align-items: flex-end; pointer-events: none; overflow: hidden; }
  .photo-layer.active { display: flex; }
  .photo-layer img { width: 100%; height: 100%; object-fit: contain; transform-origin: center center; }

  /* طبقة فم البقرة المتحرك فوق الصورة المرفوعة */
  .mouth-warp-overlay { position: absolute; z-index: 16; width: 90px; height: 65px; pointer-events: none; transform: translate(-50%, -50%); display: none; }
  .mouth-warp-overlay.active { display: block; }
  .jaw-lower { position: absolute; left: 8%; right: 8%; bottom: 0; height: 55%; background: radial-gradient(ellipse at 50% 20%, #f6b2c2, #c96f83 75%, #6d1f31); border-radius: 50% 50% 45% 45%; transform-origin: top center; transform: scaleY(0.25) translateY(-6px); opacity: 0; transition: transform 0.12s ease, opacity 0.12s; box-shadow: 0 4px 8px rgba(0,0,0,0.45); }
  .mouth-cavity { position: absolute; left: 15%; right: 15%; top: 20%; height: 48%; background: radial-gradient(circle at 50% 35%, #b33b52, #4a0b16 80%); border-radius: 50%; opacity: 0; transition: opacity 0.12s; }

  /* البقرة Canvas الواقعية */
  #cowCanvas { position: relative; z-index: 10; width: 100%; height: 100%; display: block; }

  /* شارة 1x مثل البث */
  .mult-pop { position: absolute; left: 34%; top: 44%; font-size: 34px; font-weight: 900; font-style: italic; color: #fff; text-shadow: 0 0 12px #000, 0 2px 6px #000; z-index: 25; opacity: 0; transform: scale(0.5); transition: all 0.25s cubic-bezier(0.34,1.56,0.64,1); pointer-events: none; direction: ltr; }
  .mult-pop.show { opacity: 1; transform: scale(1.15); }

  /* عناصر طائرة للفم */
  .flying-item { position: absolute; font-size: 56px; z-index: 26; opacity: 0; pointer-events: none; transition: all 0.5s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 12px rgba(0,255,100,0.9)); }
  .flying-item.show { opacity: 1; }

  .crown-overlay { position: absolute; top: 12%; left: 50%; transform: translateX(-50%) scale(0); font-size: 68px; z-index: 22; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .crown-overlay.on { transform: translateX(-50%) scale(1); }

  .glasses-overlay { position: absolute; top: 30%; left: 50%; transform: translateX(-50%) scale(0); font-size: 58px; z-index: 23; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .glasses-overlay.on { transform: translateX(-50%) scale(1); }

  .toast-float { position: absolute; top: 8%; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.85); border: 2px solid #ffd54f; color: #fff; padding: 6px 16px; border-radius: 22px; font-weight: bold; font-size: 13px; z-index: 40; animation: popFade 2s forwards; white-space: nowrap; }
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

  .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.86); display: none; align-items: center; justify-content: center; z-index: 100; padding: 12px; overflow-y: auto; }
  .modal.open { display: flex; }
  .modal-box { background: #1b221b; border: 2px solid #d4af37; border-radius: 14px; width: 100%; max-width: 420px; padding: 15px; display: flex; flex-direction: column; gap: 8px; margin: auto; }
  .modal-box h3 { color: #ffd700; text-align: center; font-size: 17px; }
  .modal-box label { font-size: 12px; color: #b0bec5; margin-bottom: -4px; }
  .modal-box input[type="text"] { background: #0d140d; border: 1px solid #455a64; color: #fff; padding: 9px; border-radius: 8px; font-size: 13px; direction: ltr; }
  .modal-box input[type="file"] { background: #0d140d; border: 1px dashed #ffd54f; color: #fff; padding: 8px; border-radius: 8px; font-size: 12px; }
  .slider-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #ffe0b2; }
  .slider-row input { flex: 1; }
  .modal-actions { display: flex; gap: 7px; margin-top: 4px; flex-wrap: wrap; }
  .modal-actions button { flex: 1; padding: 9px; font-size: 12px; min-width: 100px; }
</style>
</head>
<body>

<div class="room" id="room">
  <canvas id="sceneCanvas"></canvas>

  <!-- الصورة الواقعية المرفوعة من الهاتف -->
  <div class="photo-layer" id="photoLayer">
    <img id="cowPhoto" alt="cow">
  </div>

  <!-- طبقة تحريك الفم فوق الصورة -->
  <div class="mouth-warp-overlay" id="mouthWarp">
    <div class="mouth-cavity" id="mouthCavity"></div>
    <div class="jaw-lower" id="jawLower"></div>
  </div>

  <!-- البقرة الواقعية بالـ Canvas -->
  <canvas id="cowCanvas"></canvas>

  <div class="mult-pop" id="multPop">1x</div>
  <div class="crown-overlay" id="crownOverlay">👑</div>
  <div class="glasses-overlay" id="glassesOverlay">🕶️</div>
  <div class="flying-item" id="flyingItem">🌿</div>

  <div class="gift-guide">
    <div class="gift-row"><span class="ic">🌹</span><div>اكلها برسيم / وردة<span class="sub">تمد إيدها وتمضغ</span></div></div>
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

    <label>📷 ارفع صورة البقرة الحقيقية من جهازك (اختياري)</label>
    <input type="file" id="cowPhotoInput" accept="image/*">

    <div class="slider-row"><span>تكبير الصورة</span><input type="range" id="zoomRange" min="0.6" max="2.5" step="0.05" value="1"></div>
    <div class="slider-row"><span>مكان الفم أفقياً %</span><input type="range" id="mouthXRange" min="10" max="90" step="1" value="50"></div>
    <div class="slider-row"><span>مكان الفم عمودياً %</span><input type="range" id="mouthYRange" min="15" max="85" step="1" value="52"></div>
    <div class="slider-row"><span>حجم الفم</span><input type="range" id="mouthSizeRange" min="50" max="200" step="5" value="100"></div>

    <div class="modal-actions">
      <button class="btn" onclick="saveSettings()">💾 حفظ وإعادة اتصال</button>
      <button class="btn red" onclick="useBuiltInCow()">🔄 البقرة الافتراضية</button>
      <button class="btn red" onclick="closeSettings()">إغلاق</button>
    </div>
    <div class="modal-actions">
      <button class="btn blue" onclick="toggleConnection()" id="connBtn">⏹️ إيقاف الربط</button>
      <button class="btn red" onclick="shutdownApp()">⏻ إيقاف التطبيق</button>
    </div>
  </div>
</div>

<script>
const sceneCanvas = document.getElementById('sceneCanvas');
const cowCanvas = document.getElementById('cowCanvas');
const sCtx = sceneCanvas.getContext('2d');
const cCtx = cowCanvas.getContext('2d');
const photoLayer = document.getElementById('photoLayer');
const cowPhoto = document.getElementById('cowPhoto');
const mouthWarp = document.getElementById('mouthWarp');
const jawLower = document.getElementById('jawLower');
const mouthCavity = document.getElementById('mouthCavity');
const flyingItem = document.getElementById('flyingItem');
const multPop = document.getElementById('multPop');
const crownOverlay = document.getElementById('crownOverlay');
const glassesOverlay = document.getElementById('glassesOverlay');

let isPaused = false;
let usePhoto = false;
let photoZoom = 1, photoPosX = 0, photoPosY = 0;
let mouthX = 50, mouthY = 52, mouthSize = 100;
let tempPhotoData = '';

// حالة البقرة الحية
const cow = {
  chewing: 0,        // 0 = عادي، >0 = يمضغ
  chewPhase: 0,
  mouthOpen: 0,      // 0..1
  spicy: 0,
  happy: 0,
  reach: 0,          // مد الإيد/الرقبة
  blinkTimer: 0,
  blinking: 0,
  earTwitch: 0,
  breathe: 0,
  grassInMouth: 0,
  tears: false
};

function resizeCanvases() {
  const rect = document.getElementById('room').getBoundingClientRect();
  sceneCanvas.width = rect.width;
  sceneCanvas.height = rect.height;
  cowCanvas.width = rect.width;
  cowCanvas.height = rect.height;
  updateMouthOverlayPos();
}
window.addEventListener('resize', resizeCanvases);

function updateMouthOverlayPos() {
  const room = document.getElementById('room').getBoundingClientRect();
  mouthWarp.style.left = (room.width * (mouthX / 100)) + 'px';
  mouthWarp.style.top = (room.height * (mouthY / 100)) + 'px';
  const baseW = 90 * (mouthSize / 100);
  const baseH = 65 * (mouthSize / 100);
  mouthWarp.style.width = baseW + 'px';
  mouthWarp.style.height = baseH + 'px';
}

// ===== رسم خلفية الغرفة الدافئة (لمبة + لوحة 3 بقرات + كنبة وردية) =====
function drawRoomBackground(ctx, W, H) {
  // حائط دافئ
  const g = ctx.createRadialGradient(W * 0.22, H * 0.36, 20, W * 0.3, H * 0.4, Math.max(W, H) * 1.1);
  g.addColorStop(0, '#fff6c7');
  g.addColorStop(0.25, '#ffd080');
  g.addColorStop(0.6, '#dc8a52');
  g.addColorStop(1, '#7d3e22');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  // هالة اللمبة
  const lg = ctx.createRadialGradient(W * 0.16, H * 0.32, 5, W * 0.16, H * 0.32, W * 0.28);
  lg.addColorStop(0, 'rgba(255,253,210,0.95)');
  lg.addColorStop(0.4, 'rgba(255,200,80,0.45)');
  lg.addColorStop(1, 'rgba(255,150,0,0)');
  ctx.fillStyle = lg;
  ctx.beginPath(); ctx.arc(W * 0.16, H * 0.32, W * 0.28, 0, Math.PI * 2); ctx.fill();

  // قاعدة وغطاء اللمبة
  ctx.fillStyle = '#5d4037';
  ctx.fillRect(W * 0.15, H * 0.36, W * 0.022, H * 0.18);
  ctx.fillStyle = '#ffe082';
  ctx.beginPath();
  ctx.ellipse(W * 0.16, H * 0.31, W * 0.075, H * 0.065, 0, 0, Math.PI * 2);
  ctx.fill();

  // اللوحة الذهبية للبقرات
  const fx = W * 0.64, fy = H * 0.09, fw = W * 0.27, fh = H * 0.16;
  const fg = ctx.createLinearGradient(fx, fy, fx + fw, fy + fh);
  fg.addColorStop(0, '#ffe082'); fg.addColorStop(0.5, '#b8860b'); fg.addColorStop(1, '#ffd54f');
  ctx.fillStyle = fg;
  ctx.fillRect(fx, fy, fw, fh);
  // داخل اللوحة (سماء وعشب و3 بقرات)
  ctx.fillStyle = '#81d4fa';
  ctx.fillRect(fx + 8, fy + 8, fw - 16, fh - 16);
  ctx.fillStyle = '#66bb6a';
  ctx.fillRect(fx + 8, fy + fh * 0.55, fw - 16, fh * 0.45 - 8);
  // رسم 3 بقرات مبسطة داخل الإطار
  const drawMiniCow = (cx, cy, color1, color2) => {
    ctx.fillStyle = color1;
    ctx.beginPath(); ctx.ellipse(cx, cy, fw * 0.09, fh * 0.2, 0, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = color2;
    ctx.beginPath(); ctx.ellipse(cx - fw * 0.03, cy, fw * 0.04, fh * 0.12, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cx + fw * 0.04, cy - fh * 0.05, fw * 0.045, fh * 0.1, 0, 0, Math.PI * 2); ctx.fill();
  };
  drawMiniCow(fx + fw * 0.3, fy + fh * 0.58, '#222', '#111');
  drawMiniCow(fx + fw * 0.53, fy + fh * 0.56, '#f5f5f5', '#222');
  drawMiniCow(fx + fw * 0.76, fy + fh * 0.58, '#c65d3b', '#7f2d19');

  // الكنبة الوردية المنفوشة
  const sy = H * 0.60;
  const sg = ctx.createRadialGradient(W * 0.5, sy + 30, 20, W * 0.5, sy + 80, W * 0.65);
  sg.addColorStop(0, '#ffcdd2');
  sg.addColorStop(0.45, '#f48fb1');
  sg.addColorStop(0.85, '#ec407a');
  sg.addColorStop(1, '#ad1457');
  ctx.fillStyle = sg;
  ctx.beginPath();
  ctx.roundRect(W * 0.02, sy, W * 0.96, H * 0.42, 65);
  ctx.fill();

  // منفوشات الكنبة الوردية في الأسفل
  ctx.fillStyle = '#f8bbd0';
  ctx.beginPath();
  ctx.roundRect(0, H * 0.86, W, H * 0.14, 30);
  ctx.fill();
  // خطوط ناعمة للمنفوش
  ctx.strokeStyle = 'rgba(255,255,255,0.45)';
  ctx.lineWidth = 3;
  for (let x = 0; x < W; x += 24) {
    ctx.beginPath(); ctx.moveTo(x, H * 0.87); ctx.lineTo(x + 8, H); ctx.stroke();
  }
}

// ===== رسم البقرة الواقعية مع تحريك الفم والفك والعيون =====
function drawRealisticCow(ctx, W, H, t) {
  ctx.clearRect(0, 0, W, H);
  if (usePhoto) return;

  const cx = W * 0.5;
  const cy = H * 0.64;
  const scale = Math.min(W / 390, H / 520);

  ctx.save();
  ctx.translate(cx, cy + Math.sin(t * 0.002) * 3 * scale); // تنفس
  ctx.scale(scale, scale);

  // اهتزاز عند الفلفل
  if (cow.spicy > 0) {
    ctx.translate(Math.sin(t * 0.08) * 6, Math.cos(t * 0.07) * 4);
  }
  // قفزة سعادة
  if (cow.happy > 0) {
    ctx.translate(0, -Math.abs(Math.sin(t * 0.02)) * 10);
  }

  // ظل تحت البقرة
  ctx.fillStyle = 'rgba(0,0,0,0.28)';
  ctx.beginPath(); ctx.ellipse(0, 175, 165, 28, 0, 0, Math.PI * 2); ctx.fill();

  // جسم البقرة (أبيض مع بقع سوداء واقعية)
  const bodyGrad = ctx.createRadialGradient(-40, 20, 20, 0, 80, 220);
  bodyGrad.addColorStop(0, '#ffffff');
  bodyGrad.addColorStop(0.65, '#f0f0f0');
  bodyGrad.addColorStop(1, '#bfbfbf');
  ctx.fillStyle = bodyGrad;
  ctx.beginPath(); ctx.ellipse(0, 85, 158, 115, 0, 0, Math.PI * 2); ctx.fill();

  // بقع سوداء كبيرة على الجسم (شعر أسود لامع)
  const blackGrad = ctx.createRadialGradient(-20, -20, 10, 0, 0, 160);
  blackGrad.addColorStop(0, '#383838');
  blackGrad.addColorStop(0.5, '#141414');
  blackGrad.addColorStop(1, '#020202');
  ctx.fillStyle = blackGrad;
  ctx.beginPath();
  ctx.moveTo(-140, 40); ctx.quadraticCurveTo(-90, -15, -20, 25);
  ctx.quadraticCurveTo(-30, 115, -110, 165); ctx.quadraticCurveTo(-155, 110, -140, 40);
  ctx.fill();

  ctx.beginPath();
  ctx.moveTo(25, 5); ctx.quadraticCurveTo(120, -5, 150, 75);
  ctx.quadraticCurveTo(135, 165, 20, 175); ctx.quadraticCurveTo(-10, 95, 25, 5);
  ctx.fill();

  // الإيد/الرجل اللي تنمد لاستقبال البرسيم
  const armLift = cow.reach > 0 ? -68 : 0;
  const armRot = cow.reach > 0 ? -0.45 : -0.1;
  ctx.save();
  ctx.translate(-75, 85 + armLift);
  ctx.rotate(armRot);
  ctx.lineCap = 'round';
  ctx.strokeStyle = '#f5f5f5';
  ctx.lineWidth = 40;
  ctx.beginPath(); ctx.moveTo(0, 20); ctx.quadraticCurveTo(-35, -20, -45, -65); ctx.stroke();
  ctx.strokeStyle = '#141414';
  ctx.lineWidth = 16;
  ctx.setLineDash([22, 26]);
  ctx.beginPath(); ctx.moveTo(0, 20); ctx.quadraticCurveTo(-35, -20, -45, -65); ctx.stroke();
  ctx.setLineDash([]);
  // الحافر الوردي
  ctx.fillStyle = '#f7cdd6';
  ctx.strokeStyle = '#b97988';
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.ellipse(-48, -75, 24, 19, -0.2, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.restore();

  // الأذنين
  const earTw = Math.sin(t * 0.004) * 0.08 + (cow.earTwitch > 0 ? 0.25 : 0);
  // أذن يسار
  ctx.save(); ctx.translate(-110, -155); ctx.rotate(-0.22 + earTw);
  ctx.fillStyle = '#141414';
  ctx.beginPath(); ctx.ellipse(0, 0, 44, 22, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#f48fb1';
  ctx.beginPath(); ctx.ellipse(4, 1, 27, 11, 0, 0, Math.PI * 2); ctx.fill();
  ctx.restore();

  // أذن يمين
  ctx.save(); ctx.translate(110, -155); ctx.rotate(0.22 - earTw);
  ctx.fillStyle = '#f5f5f5';
  ctx.beginPath(); ctx.ellipse(0, 0, 44, 22, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#f48fb1';
  ctx.beginPath(); ctx.ellipse(-4, 1, 27, 11, 0, 0, Math.PI * 2); ctx.fill();
  ctx.restore();

  // القرون المنحنية
  const hornGrad = ctx.createLinearGradient(-70, -220, -45, -170);
  hornGrad.addColorStop(0, '#fff3e0'); hornGrad.addColorStop(0.5, '#d7b899'); hornGrad.addColorStop(1, '#5d4037');
  ctx.fillStyle = hornGrad;
  ctx.beginPath(); ctx.moveTo(-68, -180); ctx.quadraticCurveTo(-88, -238, -50, -228); ctx.quadraticCurveTo(-56, -205, -46, -180); ctx.fill();
  ctx.beginPath(); ctx.moveTo(68, -180); ctx.quadraticCurveTo(88, -238, 50, -228); ctx.quadraticCurveTo(56, -205, 46, -180); ctx.fill();

  // الرأس الكبير الأبيض
  const headGrad = ctx.createRadialGradient(-20, -160, 20, 0, -110, 150);
  headGrad.addColorStop(0, '#ffffff');
  headGrad.addColorStop(0.7, '#f2f2f2');
  headGrad.addColorStop(1, '#c9c9c9');
  ctx.fillStyle = headGrad;
  ctx.beginPath();
  ctx.moveTo(-90, -105);
  ctx.quadraticCurveTo(-92, -198, 0, -202);
  ctx.quadraticCurveTo(92, -198, 90, -105);
  ctx.quadraticCurveTo(84, -25, 0, -18);
  ctx.quadraticCurveTo(-84, -25, -90, -105);
  ctx.fill();

  // بقع سوداء حول العين اليسرى والجبهة (مثل الصورة الحقيقية)
  ctx.fillStyle = blackGrad;
  ctx.beginPath();
  ctx.moveTo(-90, -105); ctx.quadraticCurveTo(-86, -180, -28, -186);
  ctx.quadraticCurveTo(-38, -120, -72, -70); ctx.quadraticCurveTo(-92, -78, -90, -105);
  ctx.fill();

  // بقعة سوداء خفيفة على الخد الأيمن
  ctx.beginPath();
  ctx.moveTo(74, -130); ctx.quadraticCurveTo(95, -80, 62, -45);
  ctx.quadraticCurveTo(48, -88, 58, -132); ctx.fill();

  // خصلة الشعر الأبيض على الجبهة
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 4;
  for (let i = -18; i <= 18; i += 6) {
    ctx.beginPath();
    ctx.moveTo(i * 0.6, -196);
    ctx.quadraticCurveTo(i, -175, i * 1.3, -158);
    ctx.stroke();
  }

  // العيون اللامعة مع الرموش والرمشة
  const isBlinking = cow.blinking > 0;
  const drawEye = (ex, ey) => {
    if (isBlinking) {
      ctx.strokeStyle = '#1a0f0a'; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.arc(ex, ey, 16, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
      return;
    }
    // حدقة العين
    ctx.fillStyle = '#1a0f0a';
    ctx.beginPath(); ctx.ellipse(ex, ey, 19, 22, 0, 0, Math.PI * 2); ctx.fill();
    // قزحية بنية
    const ig = ctx.createRadialGradient(ex - 3, ey - 3, 2, ex, ey, 15);
    ig.addColorStop(0, '#8d5524'); ig.addColorStop(0.6, '#4e2c1b'); ig.addColorStop(1, '#140905');
    ctx.fillStyle = ig;
    ctx.beginPath(); ctx.ellipse(ex, ey + 2, 14, 16, 0, 0, Math.PI * 2); ctx.fill();
    // بؤبؤ
    ctx.fillStyle = '#050302';
    ctx.beginPath(); ctx.ellipse(ex, ey + 2, 8, 10, 0, 0, Math.PI * 2); ctx.fill();
    // لمعة العين
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(ex - 6, ey - 6, 5, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(ex + 6, ey + 7, 2.5, 0, Math.PI * 2); ctx.fill();
    // رموش
    ctx.strokeStyle = '#111'; ctx.lineWidth = 3; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(ex - 16, ey - 8); ctx.lineTo(ex - 24, ey - 14); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(ex - 12, ey - 15); ctx.lineTo(ex - 17, ey - 22); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(ex + 16, ey - 8); ctx.lineTo(ex + 24, ey - 14); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(ex + 12, ey - 15); ctx.lineTo(ex + 17, ey - 22); ctx.stroke();
  };
  drawEye(-48, -110);
  drawEye(45, -110);

  // الدموع
  if (cow.tears) {
    ctx.fillStyle = '#64b5f6';
    ctx.beginPath(); ctx.ellipse(-56, -82, 6, 9, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(54, -82, 6, 9, 0, 0, Math.PI * 2); ctx.fill();
  }

  // الأنف والفم المتحرك (الفك السفلي يتحرك عند المضغ والأكل)
  const openFactor = cow.mouthOpen; // 0..1
  const snoutY = -52;
  // فتحة الفم الداكنة لما يفتح تمها
  if (openFactor > 0.05) {
    ctx.fillStyle = '#5a1020';
    ctx.beginPath();
    ctx.ellipse(0, snoutY + 12 + openFactor * 16, 44, 10 + openFactor * 18, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // الأنف الوردي الكبير الرطب
  const snoutGrad = ctx.createRadialGradient(-15, snoutY - 15, 5, 0, snoutY, 75);
  snoutGrad.addColorStop(0, '#ffd6df');
  snoutGrad.addColorStop(0.55, '#ea9fb0');
  snoutGrad.addColorStop(1, '#b56b7a');
  ctx.fillStyle = snoutGrad;
  ctx.strokeStyle = '#ad6877';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(0, snoutY - openFactor * 4, 64, 42, 0, 0, Math.PI * 2);
  ctx.fill(); ctx.stroke();

  // لمعة رطوبة الأنف
  ctx.fillStyle = 'rgba(255,255,255,0.4)';
  ctx.beginPath(); ctx.ellipse(-18, snoutY - 18, 22, 9, -0.2, 0, Math.PI * 2); ctx.fill();

  // فتحات الأنف (تتوسع عند الشم/الأكل)
  const nostrilW = 9 + (cow.chewing > 0 ? 2 : 0);
  ctx.fillStyle = '#571526';
  ctx.beginPath(); ctx.ellipse(-26, snoutY - 4, nostrilW, 13, -0.2, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(26, snoutY - 4, nostrilW, 13, 0.2, 0, Math.PI * 2); ctx.fill();

  // الفك السفلي المتحرك
  const jawDrop = openFactor * 14;
  ctx.fillStyle = '#e391a3';
  ctx.strokeStyle = '#9e5b69';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.ellipse(0, snoutY + 20 + jawDrop, 46, 16, 0, 0, Math.PI * 2);
  ctx.fill(); ctx.stroke();

  // فتحة خط الفم
  ctx.strokeStyle = '#631526';
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(-26, snoutY + 12 + jawDrop * 0.6);
  ctx.quadraticCurveTo(0, snoutY + 22 + jawDrop, 26, snoutY + 12 + jawDrop * 0.6);
  ctx.stroke();

  // برسيم أخضر يطلع من تمها وهي تمضغ
  if (cow.grassInMouth > 0) {
    ctx.strokeStyle = '#43a047';
    ctx.lineWidth = 5;
    ctx.lineCap = 'round';
    for (let i = -2; i <= 2; i++) {
      ctx.beginPath();
      ctx.moveTo(i * 12, snoutY + 14);
      ctx.quadraticCurveTo(i * 16 + Math.sin(t * 0.02 + i) * 8, snoutY + 36, i * 18 - 6, snoutY + 56);
      ctx.stroke();
    }
  }

  ctx.restore();
}

// ===== حلقة الرسم والحركة الحقيقية =====
let lastT = performance.now();
function animate(now) {
  const dt = now - lastT;
  lastT = now;
  const room = document.getElementById('room').getBoundingClientRect();

  // تحديث حالة المضغ
  if (cow.chewing > 0) {
    cow.chewing -= dt;
    cow.chewPhase += dt * 0.018;
    cow.mouthOpen = 0.55 + Math.sin(cow.chewPhase) * 0.45;
    cow.grassInMouth = Math.max(0, Math.min(1, cow.chewing / 1200));
    // تحديث طبقة الفم فوق الصورة لو كانت مفعلة
    const openPct = cow.mouthOpen;
    jawLower.style.opacity = openPct > 0.2 ? '1' : '0.2';
    jawLower.style.transform = 'translateY(' + (openPct * 16) + 'px) scaleY(' + (0.35 + openPct * 0.65) + ')';
    mouthCavity.style.opacity = openPct > 0.25 ? '1' : '0';
    mouthCavity.style.height = (28 + openPct * 40) + '%';
  } else {
    // مضغ هادئ / تنفس
    cow.mouthOpen = Math.max(0, Math.sin(now * 0.003) * 0.12);
    cow.grassInMouth = 0;
    jawLower.style.opacity = '0';
    mouthCavity.style.opacity = '0';
  }

  if (cow.reach > 0) cow.reach -= dt;
  if (cow.spicy > 0) cow.spicy -= dt;
  if (cow.happy > 0) cow.happy -= dt;
  if (cow.earTwitch > 0) cow.earTwitch -= dt;
  if (cow.blinking > 0) cow.blinking -= dt;

  // رمشة عشوائية
  cow.blinkTimer += dt;
  if (cow.blinkTimer > 3200) {
    cow.blinkTimer = 0;
    cow.blinking = 160;
  }
  // نفضة أذن عشوائية
  if (Math.random() < 0.004) cow.earTwitch = 350;

  sCtx.clearRect(0, 0, sceneCanvas.width, sceneCanvas.height);
  drawRoomBackground(sCtx, room.width, room.height);
  drawRealisticCow(cCtx, room.width, room.height, now);

  requestAnimationFrame(animate);
}

// ===== تشغيل صوت مضغ واقعي خفيف باستخدام Web Audio =====
let audioCtx = null;
function playChewSound() {
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    for (let i = 0; i < 3; i++) {
      setTimeout(() => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(160 + Math.random() * 60, audioCtx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(70, audioCtx.currentTime + 0.08);
        gain.gain.setValueAtTime(0.08, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.09);
        osc.connect(gain); gain.connect(audioCtx.destination);
        osc.start(); osc.stop(audioCtx.currentTime + 0.1);
      }, i * 180);
    }
  } catch (e) {}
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
    p.style.top = (38 + Math.random() * 14) + '%';
    p.style.setProperty('--dx', (Math.random() * 160 - 80) + 'px');
    p.style.setProperty('--dy', (-Math.random() * 140 - 40) + 'px');
    room.appendChild(p);
    setTimeout(() => p.remove(), 1150);
  }
}

function showMult(text) {
  multPop.innerText = text || '1x';
  multPop.classList.add('show');
  clearTimeout(multPop._t);
  multPop._t = setTimeout(() => multPop.classList.remove('show'), 1500);
}

// ===== تنفيذ حركة الأكل الحقيقية للبقرة =====
let actionQueue = [];
let busy = false;

function triggerCowAction(action, label, user) {
  if (isPaused) return;
  actionQueue.push({ action, label, user });
  if (!busy) processQueue();
}

function processQueue() {
  if (actionQueue.length === 0) { busy = false; return; }
  busy = true;
  const { action, label, user } = actionQueue.shift();
  showToast((user ? user + ': ' : '') + (label || action));

  if (action === 'clover') {
    showMult('1x');
    cow.reach = 900;
    flyingItem.innerText = '🌿';
    flyingItem.style.left = '8%';
    flyingItem.style.top = '48%';
    flyingItem.style.transform = 'scale(1)';
    flyingItem.classList.add('show');

    setTimeout(() => {
      flyingItem.style.left = '26%';
      flyingItem.style.top = '34%';
      flyingItem.style.transform = 'scale(1.2) rotate(-15deg)';
    }, 300);

    setTimeout(() => {
      // يوصل لعند الفم وتبدأ تمضغ بحركة حقيقية
      const mX = usePhoto ? mouthX : 50;
      const mY = usePhoto ? mouthY : 58;
      flyingItem.style.left = mX + '%';
      flyingItem.style.top = mY + '%';
      flyingItem.style.transform = 'scale(0.6)';
      cow.chewing = 1500;
      cow.happy = 1200;
      playChewSound();
      spawnParticles('🌿', 9);
    }, 780);

    setTimeout(() => {
      flyingItem.classList.remove('show');
      spawnParticles('💚', 8);
    }, 1750);

    setTimeout(() => { busy = false; processQueue(); }, 2300);
  }
  else if (action === 'banana') {
    showMult('100x');
    cow.reach = 900;
    flyingItem.innerText = '🍌';
    flyingItem.style.left = '10%'; flyingItem.style.top = '42%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = (usePhoto ? mouthX : 50) + '%';
      flyingItem.style.top = (usePhoto ? mouthY : 58) + '%';
      cow.chewing = 1400; cow.happy = 1200; playChewSound();
      spawnParticles('🍌', 6);
    }, 600);
    setTimeout(() => { flyingItem.classList.remove('show'); spawnParticles('✨', 6); }, 1700);
    setTimeout(() => { busy = false; processQueue(); }, 2200);
  }
  else if (action === 'pepper') {
    flyingItem.innerText = '🌶️';
    flyingItem.style.left = '10%'; flyingItem.style.top = '44%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = (usePhoto ? mouthX : 50) + '%';
      flyingItem.style.top = (usePhoto ? mouthY : 58) + '%';
      cow.spicy = 1500;
      spawnParticles('🔥', 10);
      spawnParticles('💨', 6);
    }, 550);
    setTimeout(() => { flyingItem.classList.remove('show'); busy = false; processQueue(); }, 1900);
  }
  else if (action === 'wipe') {
    cow.tears = true;
    flyingItem.innerText = '🧻';
    flyingItem.style.left = '28%'; flyingItem.style.top = '36%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      cow.tears = false;
      cow.happy = 1400;
      flyingItem.classList.remove('show');
      spawnParticles('💖', 8);
    }, 900);
    setTimeout(() => { busy = false; processQueue(); }, 1500);
  }
  else if (action === 'crown') {
    crownOverlay.classList.add('on');
    cow.happy = 1200;
    spawnParticles('👑', 7);
    spawnParticles('✨', 8);
    setTimeout(() => { busy = false; processQueue(); }, 1300);
  }
  else if (action === 'beauty') {
    glassesOverlay.classList.add('on');
    cow.happy = 1400;
    spawnParticles('✨', 10);
    setTimeout(() => { busy = false; processQueue(); }, 1500);
  }
  else {
    busy = false;
  }
}

// ===== إعدادات الصورة والفم =====
function applyPhotoMode(src) {
  if (src) {
    usePhoto = true;
    cowPhoto.src = src;
    photoLayer.classList.add('active');
    mouthWarp.classList.add('active');
    cowCanvas.style.opacity = '0';
    applyPhotoTransform();
    updateMouthOverlayPos();
  } else {
    usePhoto = false;
    photoLayer.classList.remove('active');
    mouthWarp.classList.remove('active');
    cowCanvas.style.opacity = '1';
  }
}

function applyPhotoTransform() {
  cowPhoto.style.transform = 'translate(' + photoPosX + 'px, ' + photoPosY + 'px) scale(' + photoZoom + ')';
  updateMouthOverlayPos();
}

function openSettings() {
  document.getElementById('settingsModal').classList.add('open');
  fetch('/api/config').then(r => r.json()).then(c => {
    document.getElementById('cfgUser').value = c.username || '';
    document.getElementById('cfgKey').value = c.apiKey || '';
    document.getElementById('connBtn').innerText = c.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    photoZoom = c.zoom || 1;
    photoPosX = c.posX || 0;
    photoPosY = c.posY || 0;
    mouthX = c.mouthX || 50;
    mouthY = c.mouthY || 52;
    mouthSize = c.mouthSize || 100;
    document.getElementById('zoomRange').value = photoZoom;
    document.getElementById('mouthXRange').value = mouthX;
    document.getElementById('mouthYRange').value = mouthY;
    document.getElementById('mouthSizeRange').value = mouthSize;
    if (c.useCustomPhoto) applyPhotoMode('/cow_upload.png?t=' + Date.now());
    else applyPhotoMode('');
  });
}
function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

document.getElementById('zoomRange').addEventListener('input', e => { photoZoom = parseFloat(e.target.value); applyPhotoTransform(); });
document.getElementById('mouthXRange').addEventListener('input', e => { mouthX = parseFloat(e.target.value); updateMouthOverlayPos(); });
document.getElementById('mouthYRange').addEventListener('input', e => { mouthY = parseFloat(e.target.value); updateMouthOverlayPos(); });
document.getElementById('mouthSizeRange').addEventListener('input', e => { mouthSize = parseFloat(e.target.value); updateMouthOverlayPos(); });

document.getElementById('cowPhotoInput').addEventListener('change', ev => {
  const f = ev.target.files[0];
  if (!f) return;
  const rd = new FileReader();
  rd.onload = () => { tempPhotoData = rd.result; applyPhotoMode(tempPhotoData); };
  rd.readAsDataURL(f);
});

function saveSettings() {
  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({
      username: document.getElementById('cfgUser').value.trim(),
      apiKey: document.getElementById('cfgKey').value.trim(),
      zoom: photoZoom, posX: photoPosX, posY: photoPosY,
      mouthX, mouthY, mouthSize,
      photoData: tempPhotoData || undefined
    })
  }).then(r => r.json()).then(() => {
    tempPhotoData = '';
    alert('تم الحفظ ✅');
    closeSettings();
  });
}

function useBuiltInCow() {
  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ useCustomPhoto: false })
  }).then(() => {
    applyPhotoMode('');
    alert('رجعنا للبقرة الافتراضية المتحركة');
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
  document.body.innerHTML = '<div style="display:flex;height:100vh;align-items:center;justify-content:center;background:#000;color:#ff5252;font-size:22px;font-weight:bold;">تم الإيقاف ⏻</div>';
}

const WS_URL = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host;
function connectWS() {
  const ws = new WebSocket(WS_URL);
  ws.onopen = () => { document.getElementById('wsDot').classList.add('online'); document.getElementById('wsText').innerText = 'متصل ✅'; };
  ws.onclose = () => { document.getElementById('wsDot').classList.remove('online'); document.getElementById('wsText').innerText = 'انقطع - إعادة محاولة...'; setTimeout(connectWS, 3000); };
  ws.onmessage = ev => {
    try {
      const data = JSON.parse(ev.data);
      if (data.type === 'cow') triggerCowAction(data.action, data.label, data.user);
    } catch(e) {}
  };
}

resizeCanvases();
requestAnimationFrame(animate);
fetch('/api/config').then(r => r.json()).then(c => {
  if (c.useCustomPhoto) applyPhotoMode('/cow_upload.png?t=' + Date.now());
  isPaused = !!c.paused;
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
  if (url === '/api/health' || url === '/ping') { res.writeHead(200); res.end('ok'); return; }

  if (url === '/cow_upload.png' && fs.existsSync(UPLOAD_FILE)) {
    res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' });
    fs.createReadStream(UPLOAD_FILE).pipe(res);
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
      zoom: config.zoom || 1,
      posX: config.posX || 0,
      posY: config.posY || 0,
      mouthX: config.mouthX || 50,
      mouthY: config.mouthY || 52,
      mouthSize: config.mouthSize || 100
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
        if (p.zoom !== undefined) config.zoom = parseFloat(p.zoom);
        if (p.posX !== undefined) config.posX = parseFloat(p.posX);
        if (p.posY !== undefined) config.posY = parseFloat(p.posY);
        if (p.mouthX !== undefined) config.mouthX = parseFloat(p.mouthX);
        if (p.mouthY !== undefined) config.mouthY = parseFloat(p.mouthY);
        if (p.mouthSize !== undefined) config.mouthSize = parseFloat(p.mouthSize);
        if (p.useCustomPhoto === false) config.useCustomPhoto = false;
        if (p.photoData && p.photoData.startsWith('data:image/')) {
          fs.writeFileSync(UPLOAD_FILE, Buffer.from(p.photoData.split(',')[1], 'base64'));
          config.useCustomPhoto = true;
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

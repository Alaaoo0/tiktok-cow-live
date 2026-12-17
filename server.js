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

// ====================== صفحة لعبة البقرة ======================
const HTML_COW = `<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>البقرة التفاعلية - اطعمي البقرة برسيم</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Arial, sans-serif; user-select: none; }
  html, body { width: 100%; height: 100dvh; background: #2b1810; color: #fff; overflow: hidden; display: flex; flex-direction: column; }

  .cow-top { display: flex; justify-content: space-between; align-items: center; padding: 8px 10px; background: rgba(40,20,10,0.94); border-bottom: 2px solid #e6a15c; z-index: 30; height: 62px; flex-shrink: 0; gap: 6px; }
  .meter-box { flex: 1; background: rgba(0,0,0,0.45); border: 1px solid #ffb74d; border-radius: 10px; padding: 4px 8px; }
  .meter-label { font-size: 11px; color: #ffe0b2; display: flex; justify-content: space-between; font-weight: bold; }
  .bar-bg { height: 10px; background: #3e2723; border-radius: 6px; overflow: hidden; margin-top: 4px; }
  .bar-fill { height: 100%; width: 15%; background: linear-gradient(90deg, #66bb6a, #a5d6a7); transition: width 0.4s; }

  .room-scene { flex: 1; position: relative; overflow: hidden; background: linear-gradient(180deg, #f7c59f 0%, #e8a87c 55%, #c38d9e 100%); display: flex; justify-content: center; align-items: flex-end; }
  .wall { position: absolute; inset: 0; background: radial-gradient(circle at 30% 35%, #ffe0b2 0%, #f4a261 45%, #d68c61 100%); }
  .lamp { position: absolute; left: 8%; top: 24%; width: 62px; height: 90px; background: radial-gradient(circle, #fff59d, #ffb300); border-radius: 50% 50% 40% 40%; box-shadow: 0 0 45px #ffeb3b, 0 0 90px #ff9800; opacity: 0.85; }
  .lamp::after { content:''; position: absolute; bottom: -68px; left: 26px; width: 10px; height: 72px; background: #795548; }

  .frame { position: absolute; right: 8%; top: 11%; width: 150px; height: 110px; background: #3e2723; border: 8px solid #d4a017; border-radius: 6px; box-shadow: 0 8px 20px rgba(0,0,0,0.45); overflow: hidden; display: flex; align-items: center; justify-content: center; }
  .frame-inner { width: 100%; height: 100%; background: linear-gradient(180deg, #90caf9, #a5d6a7); display: flex; align-items: center; justify-content: center; font-size: 40px; gap: 2px; }

  .sofa { position: absolute; bottom: 0; width: 94%; height: 44%; background: radial-gradient(circle at 50% 20%, #ff8a80, #e57373 60%, #c62828); border-radius: 60px 60px 0 0; box-shadow: inset 0 12px 25px rgba(255,255,255,0.35); }

  .cow-wrapper { position: relative; width: min(92vw, 390px); height: min(67vh, 510px); z-index: 10; display: flex; justify-content: center; align-items: flex-end; margin-bottom: 14px; }
  .cow-svg { width: 100%; height: 100%; overflow: visible; filter: drop-shadow(0 10px 18px rgba(0,0,0,0.4)); }

  .cow-arm { transform-origin: 120px 245px; transition: transform 0.45s cubic-bezier(0.34, 1.56, 0.64, 1); }
  .cow-wrapper.reach .cow-arm { transform: translate(45px, -78px) rotate(-32deg) scale(1.13); }
  .cow-wrapper.reach .cow-neck { transform: translate(18px, -18px) rotate(6deg); }
  .cow-neck { transform-origin: 180px 250px; transition: transform 0.45s ease; }

  .cow-snout { transform-origin: 190px 205px; transition: transform 0.2s; }
  .cow-wrapper.chew .cow-snout { animation: chewAnim 0.28s infinite alternate; }
  @keyframes chewAnim {
    from { transform: scale(1, 1) translate(0, 0); }
    to   { transform: scale(1.06, 0.88) translate(0, 4px); }
  }

  .cow-wrapper.spicy .cow-svg { animation: spicyShake 0.16s infinite; filter: drop-shadow(0 0 25px #ff1744); }
  @keyframes spicyShake {
    0% { transform: translate(0,0) rotate(0deg); }
    25% { transform: translate(-6px,-4px) rotate(-3deg); }
    50% { transform: translate(6px,2px) rotate(3deg); }
    75% { transform: translate(-4px,3px) rotate(-2deg); }
    100% { transform: translate(0,0) rotate(0deg); }
  }

  .cow-wrapper.happy .cow-svg { animation: happyBounce 0.45s ease; }
  @keyframes happyBounce {
    0% { transform: scale(1); }
    40% { transform: scale(1.06) translateY(-12px); }
    100% { transform: scale(1) translateY(0); }
  }

  .flying-item { position: absolute; font-size: 54px; z-index: 25; opacity: 0; pointer-events: none; transition: all 0.55s cubic-bezier(0.22, 1, 0.36, 1); filter: drop-shadow(0 0 10px rgba(0,255,100,0.7)); }
  .flying-item.show { opacity: 1; }
  .crown-overlay { position: absolute; top: 13%; left: 50%; transform: translateX(-50%) scale(0); font-size: 62px; z-index: 20; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .crown-overlay.on { transform: translateX(-50%) scale(1); }

  .glasses-overlay { position: absolute; top: 29%; left: 50%; transform: translateX(-50%) scale(0); font-size: 50px; z-index: 22; transition: transform 0.4s cubic-bezier(0.34,1.56,0.64,1); }
  .glasses-overlay.on { transform: translateX(-50%) scale(1); }

  .gift-guide { position: absolute; left: 8px; top: 10px; z-index: 28; display: flex; flex-direction: column; gap: 6px; background: rgba(0,0,0,0.48); padding: 7px; border-radius: 14px; max-width: 140px; }
  .gift-row { display: flex; align-items: center; gap: 5px; font-size: 11px; font-weight: bold; color: #fff; text-shadow: 0 1px 3px #000; }
  .gift-row span.ic { font-size: 18px; }

  .toast-float { position: absolute; top: 15%; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.82); border: 2px solid #81c784; color: #fff; padding: 6px 14px; border-radius: 20px; font-weight: bold; font-size: 13px; z-index: 40; animation: popFade 2s forwards; white-space: nowrap; }
  @keyframes popFade {
    0% { opacity: 0; transform: translateX(-50%) scale(0.7); }
    15% { opacity: 1; transform: translateX(-50%) scale(1.08); }
    80% { opacity: 1; }
    100% { opacity: 0; transform: translateX(-50%) translateY(-25px); }
  }

  .particle { position: absolute; font-size: 26px; pointer-events: none; z-index: 35; animation: flyUp 1.1s forwards ease-out; }
  @keyframes flyUp {
    0% { opacity: 1; transform: translate(0, 0) scale(0.8) rotate(0deg); }
    100% { opacity: 0; transform: translate(var(--dx), var(--dy)) scale(1.4) rotate(var(--rot)); }
  }

  .cow-bottom { height: 54px; background: #1e110a; border-top: 1px solid #5d4037; display: flex; align-items: center; justify-content: space-between; padding: 0 8px; z-index: 30; gap: 6px; }
  .conn { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: bold; }
  .dot { width: 10px; height: 10px; border-radius: 50%; background: #f44336; }
  .dot.online { background: #00e676; box-shadow: 0 0 8px #00e676; }
  .btn { background: #4e342e; color: #fff; border: 1px solid #ffb74d; padding: 7px 9px; border-radius: 8px; font-size: 12px; font-weight: bold; cursor: pointer; }
  .btn:active { transform: scale(0.95); }
  .btn.blue { background: #162c4a; border-color: #42a5f5; }
  .btn.red { background: #4a1c1c; border-color: #e53935; }

  .modal { position: fixed; inset: 0; background: rgba(0,0,0,0.82); display: none; align-items: center; justify-content: center; z-index: 100; padding: 16px; }
  .modal.open { display: flex; }
  .modal-box { background: #182218; border: 2px solid #d4af37; border-radius: 14px; width: 100%; max-width: 400px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }
  .modal-box h3 { color: #ffd700; text-align: center; font-size: 18px; }
  .modal-box label { font-size: 12px; color: #b0bec5; margin-bottom: -6px; }
  .modal-box input { background: #0d140d; border: 1px solid #455a64; color: #fff; padding: 10px; border-radius: 8px; font-size: 14px; direction: ltr; }
  .modal-actions { display: flex; gap: 8px; margin-top: 6px; flex-wrap: wrap; }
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
    <div class="meter-label"><span>💖 السعادة</span><span id="happyPct">80%</span></div>
    <div class="bar-bg"><div class="bar-fill" id="happyBar" style="background:linear-gradient(90deg,#ec407a,#f48fb1);"></div></div>
  </div>
</div>

<div class="room-scene" id="room">
  <div class="wall"></div>
  <div class="lamp"></div>
  <div class="frame"><div class="frame-inner">🐄🐂🐄</div></div>
  <div class="sofa"></div>

  <div class="gift-guide">
    <div class="gift-row"><span class="ic">🌿</span> أي هدية = برسيم</div>
    <div class="gift-row"><span class="ic">🍌</span> موزة</div>
    <div class="gift-row"><span class="ic">🌶️</span> فلفل</div>
    <div class="gift-row"><span class="ic">🧻</span> امسح دموعها</div>
    <div class="gift-row"><span class="ic">👑</span> تاج</div>
    <div class="gift-row"><span class="ic">🕶️</span> لحظة الجمال</div>
  </div>

  <div class="cow-wrapper" id="cowWrapper">
    <div class="crown-overlay" id="crownOverlay">👑</div>
    <div class="glasses-overlay" id="glassesOverlay">🕶️</div>
    <div class="flying-item" id="flyingItem">🌿</div>

    <svg class="cow-svg" viewBox="0 0 360 440">
      <g class="cow-neck">
        <ellipse cx="180" cy="320" rx="105" ry="110" fill="#f5f5f5"/>
        <ellipse cx="115" cy="340" rx="40" ry="50" fill="#1a1a1a"/>
        <ellipse cx="245" cy="310" rx="45" ry="55" fill="#1a1a1a"/>
        <ellipse cx="180" cy="260" rx="35" ry="42" fill="#1a1a1a"/>

        <ellipse cx="180" cy="155" rx="76" ry="68" fill="#fafafa"/>
        <path d="M110 135 Q135 90 170 105 Q155 145 130 170 Z" fill="#1a1a1a"/>
        <ellipse cx="95" cy="135" rx="28" ry="14" transform="rotate(-18 95 135)" fill="#222"/>
        <ellipse cx="95" cy="135" rx="17" ry="8" transform="rotate(-18 95 135)" fill="#f48fb1"/>
        <ellipse cx="265" cy="135" rx="28" ry="14" transform="rotate(18 265 135)" fill="#fafafa"/>
        <ellipse cx="265" cy="135" rx="17" ry="8" transform="rotate(18 265 135)" fill="#f48fb1"/>

        <path d="M135 92 Q125 55 150 65 Q148 82 150 95 Z" fill="#d7ccc8" stroke="#8d6e63" stroke-width="2"/>
        <path d="M225 92 Q235 55 210 65 Q212 82 210 95 Z" fill="#d7ccc8" stroke="#8d6e63" stroke-width="2"/>

        <g id="eyesGroup">
          <ellipse cx="145" cy="145" rx="13" ry="15" fill="#fff"/>
          <circle cx="145" cy="146" r="8" fill="#3e2723"/>
          <circle cx="142" cy="143" r="3" fill="#fff"/>

          <ellipse cx="218" cy="145" rx="13" ry="15" fill="#fff"/>
          <circle cx="218" cy="146" r="8" fill="#3e2723"/>
          <circle cx="215" cy="143" r="3" fill="#fff"/>

          <circle id="tear1" cx="135" cy="165" r="5" fill="#4fc3f7" opacity="0.85"/>
          <circle id="tear2" cx="228" cy="165" r="5" fill="#4fc3f7" opacity="0.85"/>
        </g>

        <g class="cow-snout">
          <ellipse cx="182" cy="205" rx="52" ry="36" fill="#f8bbd0"/>
          <ellipse cx="165" cy="200" rx="7" ry="10" fill="#ad1457"/>
          <ellipse cx="200" cy="200" rx="7" ry="10" fill="#ad1457"/>
          <path id="mouthPath" d="M160 220 Q182 236 205 220" stroke="#880e4f" stroke-width="4" fill="none" stroke-linecap="round"/>
        </g>
      </g>

      <g class="cow-arm" id="cowArm">
        <path d="M115 245 Q75 250 60 215" stroke="#f5f5f5" stroke-width="34" stroke-linecap="round" fill="none"/>
        <path d="M115 245 Q75 250 60 215" stroke="#1a1a1a" stroke-width="12" stroke-dasharray="18 26" stroke-linecap="round" fill="none"/>
        <circle cx="58" cy="212" r="19" fill="#f5f5f5" stroke="#ccc" stroke-width="2"/>
        <circle cx="48" cy="205" r="6" fill="#f8bbd0"/>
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

let fullness = 15;
let happiness = 80;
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

function triggerCowAction(action, label, user) {
  if (isPaused) return;
  actionQueue.push({ action, label, user });
  if (!busy) processQueue();
}

function processQueue() {
  if (actionQueue.length === 0) { busy = false; return; }
  busy = true;
  const item = actionQueue.shift();
  const action = item.action;
  const label = item.label;
  const user = item.user;

  showToast((user ? user + ': ' : '') + (label || action));

  if (action === 'clover') {
    cowWrapper.classList.add('reach');
    flyingItem.innerText = '🌿';
    flyingItem.style.left = '10%';
    flyingItem.style.top = '48%';
    flyingItem.classList.add('show');

    setTimeout(() => {
      flyingItem.style.left = '26%';
      flyingItem.style.top = '32%';
      flyingItem.style.transform = 'scale(1.2) rotate(-15deg)';
    }, 350);

    setTimeout(() => {
      flyingItem.style.left = '48%';
      flyingItem.style.top = '40%';
      flyingItem.style.transform = 'scale(1) rotate(10deg)';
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
    flyingItem.style.left = '12%';
    flyingItem.style.top = '42%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '46%';
      flyingItem.style.top = '40%';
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
    flyingItem.style.left = '12%';
    flyingItem.style.top = '44%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '47%';
      flyingItem.style.top = '40%';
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
    flyingItem.style.left = '30%';
    flyingItem.style.top = '36%';
    flyingItem.classList.add('show');
    setTimeout(() => {
      flyingItem.style.left = '45%';
      flyingItem.style.top = '34%';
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
    document.getElementById('connBtn').innerText = c.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
  });
}
function closeSettings() { document.getElementById('settingsModal').classList.remove('open'); }

function saveSettings() {
  const username = document.getElementById('cfgUser').value.trim();
  const apiKey = document.getElementById('cfgKey').value.trim();
  fetch('/api/config', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ username, apiKey })
  }).then(r => r.json()).then(res => {
    document.getElementById('connBtn').innerText = res.connected ? '⏹️ إيقاف الربط' : '▶️ تشغيل الربط';
    alert('تم الحفظ وإعادة الاتصال بـ @' + username);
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
      if (data.type === 'cow') {
        triggerCowAction(data.action, data.label, data.user);
      }
    } catch (e) {}
  };
}

updateBars();
connectWS();
</script>
</body>
</html>`;

// ====================== تحديد حركة البقرة من نص الهدية/التعليق ======================
function detectCowAction(text) {
  if (!text) return null;
  const t = text.toString().toLowerCase();
  if (t.includes('موز') || t.includes('banana')) return 'banana';
  if (t.includes('فلفل') || t.includes('pepper') || t.includes('شطه') || t.includes('شطة')) return 'pepper';
  if (t.includes('امسح') || t.includes('دموع') || t.includes('wipe') || t.includes('tissue')) return 'wipe';
  if (t.includes('تاج') || t.includes('crown')) return 'crown';
  if (t.includes('جمال') || t.includes('beauty') || t.includes('نظارة')) return 'beauty';
  return 'clover'; // أي هدية ثانية تتحول برسيم تلقائياً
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
    res.end(JSON.stringify({ username: config.username, apiKey: config.apiKey, connected: isConnected, paused: config.paused }));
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

      let action = detectCowAction(giftName);
      // إذا ما كان اسم الهدية يحتوي على نوع معين، تتحول لبرسيم تلقائياً
      const labels = {
        clover: 'برسيم 🌿 (' + totalCoins + '🪙)',
        banana: 'موزة 🍌 (' + totalCoins + '🪙)',
        pepper: 'فلفل 🌶️ (' + totalCoins + '🪙)',
        wipe: 'امسح دموعها 🧻 (' + totalCoins + '🪙)',
        crown: 'تاج 👑 (' + totalCoins + '🪙)',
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
  console.log('✅ لعبة البقرة شغالة على البورت ' + PORT);
  connectToTikTok();
});

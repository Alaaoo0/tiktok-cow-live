<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
    <title>🐮 تحدي البقرة التفاعلي</title>
    <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@700;900&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Cairo', sans-serif; user-select: none; -webkit-tap-highlight-color: transparent; }
        html, body {
            width: 100vw; height: 100dvh; overflow: hidden;
            background: #1a0d08; position: relative;
        }
        body.obs-transparent { background: transparent !important; }
        body.clean { cursor: none; }

        /* المشهد الكامل (الـ GIF يغطي الشاشة كلها بدون مستطيلات) */
        .scene-wrap {
            position: absolute; inset: 0; z-index: 1; overflow: hidden;
            background: radial-gradient(circle at 50% 60%, #ff8fab, #4a2216 85%);
        }
        #cowGif {
            width: 100%; height: 100%;
            object-fit: cover;
            object-position: 50% 42%;
            transition: filter .2s ease;
            filter: brightness(.96) contrast(1.05) saturate(1.08);
            display: block;
        }

        /* اهتزاز وتأثيرات على كامل المشهد حسب الهدية */
        .scene-wrap.hit    { animation: shake 0.45s ease; }
        .scene-wrap.is-eating { animation: bounce 0.65s ease; }
        .scene-wrap.pepper { animation: spicy 0.35s 5; }
        .scene-wrap.crown  { animation: crown 0.9s ease; }
        .scene-wrap.hug    { animation: gentle 1.1s ease-in-out; }
        .scene-wrap.offer  { animation: offer 1s ease-in-out; }
        .scene-wrap.cry    { animation: gentle 1.2s ease-in-out; }

        @keyframes shake {
            0%, 100% { transform: translate(0, 0) scale(1); }
            20% { transform: translate(-12px, 6px) scale(1.03) rotate(-.6deg); }
            45% { transform: translate(12px, -8px) scale(1.03) rotate(.6deg); }
            70% { transform: translate(-8px, -4px) scale(1.02); }
        }
        @keyframes bounce {
            0%, 100% { transform: translateY(0) scale(1); }
            45% { transform: translateY(-22px) scale(1.04); }
        }
        @keyframes spicy {
            0%, 100% { filter: brightness(.96) contrast(1.05) saturate(1.08); }
            50% { filter: hue-rotate(-25deg) saturate(2.2) brightness(1.05) drop-shadow(0 0 35px #ff3b00); }
        }
        @keyframes crown {
            0%, 100% { transform: scale(1); filter: brightness(.96) contrast(1.05); }
            50% { transform: scale(1.06); filter: brightness(1.15) drop-shadow(0 0 45px #ffd700); }
        }
        @keyframes gentle {
            0%, 100% { transform: scale(1) rotate(0); }
            50% { transform: scale(1.05) rotate(1.5deg); }
        }
        @keyframes offer {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.07); filter: brightness(1.12) drop-shadow(0 0 40px #7fff7f); }
        }

        /* لمسة تظليل خفيفة عشان الكلام يبين بوضوح فوق الـ GIF */
        .overlay-vignette {
            position: absolute; inset: 0; z-index: 2; pointer-events: none;
            background:
              linear-gradient(180deg, rgba(0,0,0,.55) 0%, transparent 22%, transparent 75%, rgba(0,0,0,.62) 100%),
              radial-gradient(circle at 50% 50%, transparent 55%, rgba(0,0,0,.35) 100%);
        }

        /* اللوحة الذهبية الصغيرة فوق يمين (تزيين) */
        .frame {
            position: absolute; top: 13%; right: 4%; transform: none;
            width: 30%; height: 11%;
            background: linear-gradient(135deg, #fff2b2, #d49b2a 30%, #7d4c07 60%, #ffdf80 90%);
            padding: 4px; border-radius: 5px; z-index: 6;
            box-shadow: 0 10px 25px rgba(0,0,0,.65), inset 0 0 6px #fff8d6;
            pointer-events: none;
        }
        .frame-inner { width: 100%; height: 100%; overflow: hidden; border-radius: 2px; }
        .frame-inner svg { width: 100%; height: 100%; display: block; }

        /* هيدر لايف */
        .top-hud {
            position: absolute; top: 0; left: 0; right: 0; z-index: 25;
            padding: 10px 14px;
            background: linear-gradient(180deg, rgba(0,0,0,.72), transparent);
            display: flex; align-items: center; justify-content: space-between;
            color: #fff;
        }
        .live-badge {
            display: flex; align-items: center; gap: 6px;
            background: linear-gradient(90deg, #ff2a55, #ff6b00);
            padding: 4px 10px; border-radius: 8px; font-weight: 900;
            font-size: clamp(11px, 2.2vw, 16px);
            box-shadow: 0 0 15px rgba(255,42,85,.7);
        }
        .live-dot { width: 8px; height: 8px; background: #fff; border-radius: 50%; animation: blink 1s infinite; }
        @keyframes blink { 50% { opacity: .25; } }
        .viewer-pill {
            background: rgba(0,0,0,.5); backdrop-filter: blur(6px);
            padding: 4px 12px; border-radius: 20px; font-size: clamp(11px, 2.2vw, 15px);
            display: flex; align-items: center; gap: 8px; border: 1px solid rgba(255,255,255,.15);
        }

        /* أشرطة المزاج والحرارة */
        .stats-box {
            position: absolute; top: 52px; right: 10px; z-index: 24;
            display: flex; flex-direction: column; gap: 5px; width: 40%;
        }
        .stat-row {
            background: rgba(15,8,12,.72); backdrop-filter: blur(6px);
            border-radius: 14px; padding: 4px 9px; color: #fff;
            border: 1px solid rgba(255,255,255,.14);
        }
        .stat-label { display: flex; justify-content: space-between; font-size: clamp(9px, 1.8vw, 13px); font-weight: 900; margin-bottom: 2px; }
        .bar-bg { width: 100%; height: 6px; background: rgba(255,255,255,.15); border-radius: 6px; overflow: hidden; }
        .bar-fill { height: 100%; width: 70%; border-radius: 6px; transition: width .35s ease; }
        #moodFill { background: linear-gradient(90deg, #00e676, #ffea00, #ff4081); }
        #spiceFill { background: linear-gradient(90deg, #ffab00, #ff3d00, #ff0055); width: 10%; }

        /* Leaderboard */
        .leaderboard-box {
            position: absolute; top: 132px; right: 10px; z-index: 24; width: 40%;
            background: linear-gradient(160deg, rgba(35,18,26,.88), rgba(15,8,12,.92));
            backdrop-filter: blur(8px); border-radius: 16px; padding: 6px 9px;
            border: 1px solid rgba(255,215,107,.45);
            box-shadow: 0 10px 25px rgba(0,0,0,.5); color: #fff;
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
        .lb-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 13vw; }
        .lb-diamonds { color: #7df9ff; font-weight: 900; font-size: .9em; flex-shrink: 0; }

        /* التنبيهات */
        .alerts-container {
            position: absolute; top: 95px; left: 50%; transform: translateX(-50%);
            width: 82%; max-width: 600px; z-index: 26;
            display: flex; flex-direction: column; align-items: center; gap: 8px;
            pointer-events: none;
        }
        .alert {
            background: linear-gradient(90deg, rgba(255,45,110,.95), rgba(45,15,45,.95));
            color: #fff; padding: 10px 20px; border-radius: 25px;
            font-size: clamp(12px, 2.2vw, 18px); font-weight: 900; text-align: center;
            animation: fadeInOut 6s forwards;
            box-shadow: 0 6px 20px rgba(0,0,0,.55);
            border: 2px solid #ffd86b;
        }
        @keyframes fadeInOut {
            0% { opacity: 0; transform: translateY(-20px); }
            10% { opacity: 1; transform: translateY(0); }
            80% { opacity: 1; transform: translateY(0); }
            100% { opacity: 0; transform: translateY(-20px); }
        }

        /* إيموجي طاير */
        .effect {
            position: absolute; top: 22%; left: 50%;
            transform: translateX(-50%); font-size: clamp(48px, 12vw, 90px);
            animation: floatUp 1.5s forwards; pointer-events: none; z-index: 28;
            filter: drop-shadow(0 6px 12px rgba(0,0,0,.6));
        }
        @keyframes floatUp {
            0% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
            100% { opacity: 0; transform: translateX(-50%) translateY(-130px) scale(1.6); }
        }

        /* التعليقات */
        .comments {
            position: absolute; bottom: 3%; right: 10px; z-index: 26;
            width: 65%; display: flex; flex-direction: column-reverse; gap: 5px;
            pointer-events: none;
        }
        .comment {
            background: rgba(18,10,15,.72); backdrop-filter: blur(4px);
            color: #fff; padding: 5px 13px; border-radius: 22px;
            font-size: clamp(11px, 2vw, 16px); text-align: right;
            border: 1px solid rgba(255,255,255,.12);
        }

        /* أزرار التحكم السريعة */
        .quick-bar {
            position: absolute; bottom: 2%; left: 8px; z-index: 30;
            display: flex; gap: 6px; flex-wrap: wrap;
            transition: opacity .35s ease;
        }
        .quick-bar.hidden { opacity: 0; pointer-events: none; }
        .mini-btn {
            background: rgba(0,0,0,.76); color: #fff; border: 1px solid rgba(255,255,255,.28);
            border-radius: 20px; padding: 6px 10px; font-size: clamp(10px, 1.8vw, 14px);
            font-weight: 900; cursor: pointer; backdrop-filter: blur(6px);
        }
        .mini-btn:active { transform: scale(.92); }
        .mini-btn.off { opacity: .55; }

        .flash {
            position: absolute; inset: 0; z-index: 29; pointer-events: none;
            background: #fff; opacity: 0; transition: opacity .12s ease;
        }
    </style>
</head>
<body>

    <!-- المشهد الحي الكامل (الـ GIF مالي الشاشة بدون مستطيلات) -->
    <div id="sceneWrap" class="scene-wrap">
        <img id="cowGif" src="/assets/cow-cry.gif" alt="Cow">
    </div>
    <div class="overlay-vignette"></div>
    <div class="flash" id="flash"></div>

    <!-- لوحة ذهبية تزيينية فوق يمين -->
    <div class="frame">
        <div class="frame-inner">
            <svg viewBox="0 0 400 150" xmlns="http://www.w3.org/2000/svg">
                <defs>
                    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="#6ec4f7"/><stop offset="100%" stop-color="#c8ecff"/>
                    </linearGradient>
                    <linearGradient id="grass" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="#6cc23f"/><stop offset="100%" stop-color="#3b7e18"/>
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

    <div class="top-hud" id="topHud" ondblclick="toggleQuickBar()">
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

    <div class="leaderboard-box">
        <div class="lb-title"><span>🏆 أقوى الداعمين</span><span>💎</span></div>
        <div id="lbList">
            <div style="font-size:11px; opacity:.65; text-align:center; padding:5px 0;">لسا ما في هدايا...</div>
        </div>
    </div>

    <div class="alerts-container" id="alerts"></div>
    <div id="effects"></div>
    <div class="comments" id="comments"></div>

    <div class="quick-bar" id="quickBar">
        <button class="mini-btn" id="audioBtn" onclick="unlockAudio()">🔊 الصوت</button>
        <button class="mini-btn" id="ttsBtn" onclick="toggleTTS()">🗣️ صوت التعليق</button>
        <button class="mini-btn" onclick="goClean()">⛶ بث نظيف</button>
    </div>

    <script>
        const sceneWrap = document.getElementById("sceneWrap");
        const cowGif = document.getElementById("cowGif");
        const alerts = document.getElementById("alerts");
        const effects = document.getElementById("effects");
        const comments = document.getElementById("comments");
        const flash = document.getElementById("flash");
        const quickBar = document.getElementById("quickBar");
        const moodFill = document.getElementById("moodFill");
        const moodVal = document.getElementById("moodVal");
        const spiceFill = document.getElementById("spiceFill");
        const spiceVal = document.getElementById("spiceVal");
        const diamondsEl = document.getElementById("diamonds");
        const viewersEl = document.getElementById("viewers");
        const lbList = document.getElementById("lbList");

        let eatTimer = null;
        let speechEnabled = true;
        let audioUnlocked = false;
        let state = { mood: 85, spice: 0, diamonds: 0 };

        // إذا في GIF ناقص (متل cow-hit.gif اللي انحذف)، رجّع فوراً لـ cow-cry.gif
        cowGif.onerror = () => {
            if (!cowGif.src.endsWith("/assets/cow-cry.gif")) {
                cowGif.src = "/assets/cow-cry.gif";
            }
        };

        const ACTIONS = {
            hit: { emoji: "💥", text: (u) => `${u} ضرب البقرة!`, speech: "آخ! لماذا ضربتني؟" },
            eat: { emoji: "🍀", text: (u) => `${u} أطعم البقرة برسيم طازج!`, speech: "أمممم! البرسيم لذيذ جداً، شكراً لك!" },
            donut: { emoji: "🍩", text: (u) => `${u} أطعم البقرة دونت لذيذ!`, speech: "أمممم! الدونت طري وحلو، شكراً!" },
            banana: { emoji: "🍌", text: (u) => `${u} أطعم البقرة موزة!`, speech: "أمممم! الموز لذيذ!" },
            pepper: { emoji: "🌶️", text: (u) => `${u} أعطاها فلفلاً حاراً!`, speech: "آآآه! حار جداً! ماء!" },
            cry: { emoji: "😭", text: (u) => `${u} جعل البقرة تبكي!`, speech: "بووو! أنا حزينة!" },
            crown: { emoji: "👑", text: (u) => `${u} ألبسها تاجاً!`, speech: "شكراً! أنا ملكة المزرعة!" },
            hug: { emoji: "💖", text: (u) => `${u} أعطاها حباً!`, speech: "أحبكم كثيراً يا أصدقاء!" },
            offer: { emoji: "🎁", text: (u, g) => `${u} أرسل هدية رائعة! البقرة تهديك برسيم!`, speech: "يا سلام! هدية خرافية! خذ هذا البرسيم هدية منك!" },
            fever: { emoji: "✨", text: (u) => `${u} أرسل هدية رائعة!`, speech: "يا سلام! هدية خرافية!" },
            generic: { emoji: "🎁", text: (u, g) => `${u} أرسل ${g || "هدية"}!`, speech: "شكراً جزيلاً على الهدية!" }
        };

        function unlockAudio() {
            audioUnlocked = true;
            if ("speechSynthesis" in window) {
                window.speechSynthesis.cancel();
                const u = new SpeechSynthesisUtterance("الصوت شغال يا بطل");
                u.lang = "ar-SA";
                u.volume = 0.01;
                window.speechSynthesis.speak(u);
            }
            document.getElementById("audioBtn").textContent = "🔊 الصوت شغال";
        }

        function toggleTTS() {
            speechEnabled = !speechEnabled;
            const btn = document.getElementById("ttsBtn");
            btn.classList.toggle("off", !speechEnabled);
            btn.textContent = speechEnabled ? "🗣️ صوت التعليق" : "🔇 التعليق مسكر";
            if (!speechEnabled && "speechSynthesis" in window) window.speechSynthesis.cancel();
        }

        function goClean() {
            unlockAudio();
            const el = document.documentElement;
            if (el.requestFullscreen) el.requestFullscreen().catch(()=>{});
            else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
            if (screen.orientation && screen.orientation.lock) {
                screen.orientation.lock("portrait").catch(()=>{});
            }
            document.body.classList.add("clean");
            setTimeout(() => quickBar.classList.add("hidden"), 1200);
        }

        function toggleQuickBar() {
            quickBar.classList.toggle("hidden");
        }

        function speakArabic(text) {
            if (!speechEnabled || !("speechSynthesis" in window)) return;
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = "ar-SA";
            utterance.rate = 0.98;
            utterance.pitch = 1.12;
            utterance.volume = 1;
            const voices = window.speechSynthesis.getVoices() || [];
            const arabicVoice = voices.find(v => v.lang && v.lang.toLowerCase().startsWith("ar"));
            if (arabicVoice) utterance.voice = arabicVoice;
            window.speechSynthesis.speak(utterance);
        }

        function showEffect(emoji) {
            const item = document.createElement("div");
            item.className = "effect";
            item.textContent = emoji;
            effects.appendChild(item);
            setTimeout(() => item.remove(), 1500);
        }

        function updateStats(action) {
            if (action === "hit") { state.mood = Math.max(10, state.mood - 12); state.spice = Math.max(0, state.spice - 5); }
            if (action === "banana" || action === "eat" || action === "donut") { state.mood = Math.min(100, state.mood + 15); }
            if (action === "pepper") { state.spice = Math.min(100, state.spice + 28); state.mood = Math.max(5, state.mood - 5); }
            if (action === "crown") { state.mood = Math.min(100, state.mood + 25); }
            if (action === "cry") { state.mood = Math.max(10, state.mood - 8); state.spice = Math.max(0, state.spice - 15); }
            if (action === "hug" || action === "offer" || action === "fever") { state.mood = Math.min(100, state.mood + 20); }
            setTimeout(() => {
                state.spice = Math.max(0, state.spice - 10);
                renderStats();
            }, 2800);
            renderStats();
        }

        function renderStats() {
            moodFill.style.width = state.mood + "%";
            moodVal.textContent = state.mood + "%";
            spiceFill.style.width = state.spice + "%";
            spiceVal.textContent = state.spice + "%";
        }

        function playAction(action) {
            const allowed = ["hit", "eat", "donut", "banana", "pepper", "cry", "crown", "hug", "offer", "fever", "generic"];
            if (!allowed.includes(action)) action = "generic";

            clearTimeout(eatTimer);

            sceneWrap.className = "scene-wrap";
            cowGif.src = "/assets/cow-cry.gif";
            void sceneWrap.offsetWidth;

            let gifName = "cow-cry.gif";
            let duration = 1700;

            if (action === "eat" || action === "banana") { gifName = "cow-eat.gif"; duration = 3500; }
            else if (action === "donut") { gifName = "cow-donut.gif"; duration = 3500; }
            else if (action === "offer") { gifName = "cow-offer.gif"; duration = 4000; }
            else if (action === "hit") { gifName = "cow-hit.gif"; duration = 1500; }
            else if (action === "pepper") { gifName = "cow-pepper.gif"; duration = 2000; }
            else if (action === "crown") { gifName = "cow-crown.gif"; duration = 2500; }
            else if (action === "hug") { gifName = "cow-hug.gif"; duration = 2500; }
            else if (action === "cry") { gifName = "cow-cry.gif"; duration = 2000; }
            else if (action === "fever") { gifName = "cow-offer.gif"; duration = 4000; }

            cowGif.src = `/assets/${gifName}`;
            sceneWrap.classList.add(
                action === "eat" || action === "banana" || action === "donut" ? "is-eating" : action
            );

            flash.style.opacity = action === "crown" || action === "offer" || action === "fever" ? "0.38" : "0.14";
            setTimeout(() => { flash.style.opacity = "0"; }, 110);

            eatTimer = setTimeout(() => {
                sceneWrap.className = "scene-wrap";
                cowGif.src = "/assets/cow-cry.gif";
            }, duration);

            showEffect(ACTIONS[action].emoji);
        }

        function addAlert(text) {
            const div = document.createElement("div");
            div.className = "alert";
            div.textContent = text;
            alerts.appendChild(div);
            while (alerts.children.length > 4) alerts.firstElementChild.remove();
            setTimeout(() => { if (div.parentNode) div.remove(); }, 6500);
        }

        function addComment(user, text) {
            const div = document.createElement("div");
            div.className = "comment";
            div.textContent = `${user}: ${text}`;
            comments.appendChild(div);
            while (comments.children.length > 6) comments.firstElementChild.remove();
        }

        function renderLeaderboard(top) {
            if (!Array.isArray(top) || top.length === 0) {
                lbList.innerHTML = '<div style="font-size:11px; opacity:.65; text-align:center; padding:5px 0;">لسا ما في هدايا...</div>';
                return;
            }
            const medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"];
            lbList.innerHTML = top.map((item, i) => {
                const safeName = (item.user || "مشاهد").replace(/[<>&]/g, "");
                return `<div class="lb-row">
                    <div class="lb-left">
                        <span class="lb-rank">${medals[i] || "•"}</span>
                        <span class="lb-name">${safeName}</span>
                    </div>
                    <span class="lb-diamonds">💎 ${item.diamonds}</span>
                </div>`;
            }).join("");
        }

        function handleGift(data) {
            const action = ACTIONS[data.action] ? data.action : "generic";
            const user = data.user || "مشاهد";
            const gift = data.gift || "هدية";
            const count = Math.max(1, Number(data.count || 1));

            updateStats(action);
            if (data.diamonds) {
                state.diamonds += data.diamonds;
                diamondsEl.textContent = state.diamonds;
            }

            const label = ACTIONS[action].text(user, gift);
            addAlert(`${ACTIONS[action].emoji} ${label}` + (count > 1 ? ` × ${count}` : ""));
            playAction(action);
            speakArabic(`${user} أرسل ${gift}. ${ACTIONS[action].speech}`);
        }

        sceneWrap.addEventListener("click", () => {
            unlockAudio();
            playAction("hug");
            speakArabic("أحبكم كثيراً يا أصدقاء!");
        });

        let viewers = 242;
        setInterval(() => {
            viewers += Math.floor(Math.random() * 5) - 1;
            if (viewers < 180) viewers = 180;
            viewersEl.textContent = viewers;
        }, 4000);

        function connect() {
            const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
            const ws = new WebSocket(`${protocol}//${window.location.host}/ws`);

            ws.onmessage = (event) => {
                let data;
                try { data = JSON.parse(event.data); } catch { return; }
                if (data.type === "gift") handleGift(data);
                else if (data.type === "comment") addComment(data.user || "مشاهد", data.text || "");
                else if (data.type === "leaderboard") renderLeaderboard(data.top);
            };

            ws.onclose = () => setTimeout(connect, 2000);
            ws.onerror = () => ws.close();
        }

        connect();
        renderStats();
        if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
    </script>
</body>
</html>

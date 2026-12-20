// =====================================
// AI Rock Paper Scissors - front end
// =====================================

const characterImages = {
    idle: "image/idle.png",
    happy: "image/happy.png",
    sad: "image/sad.png",
    surprised: "image/surprised.png",
    fist: "image/fist.png",
    peace: "image/peace.png",
    wave: "image/wave.png",
    jump: "image/jump.png"
};

const MOVES = ["ROCK", "PAPER", "SCISSORS"];

const MOVE_EMOJI = {
    ROCK: "✊",
    PAPER: "✋",
    SCISSORS: "✌️"
};

// AI 出拳時使用的角色圖片
const AI_MOVE_IMAGE = {
    ROCK: "fist",
    PAPER: "wave",
    SCISSORS: "peace"
};

// key 可以贏 value
const BEATS = {
    ROCK: "SCISSORS",
    PAPER: "ROCK",
    SCISSORS: "PAPER"
};

// ---------- DOM ----------

const $ = (id) => document.getElementById(id);

const cameraFeed = $("camera-feed");
const cameraPlaceholder = $("camera-placeholder");
const playerHand = $("player-hand");
const playerMove = $("player-move");
const aiHand = $("ai-hand");
const aiMove = $("ai-move");
const aiCharacter = $("ai-character");
const countdownLabel = $("countdown-label");
const countdownDisplay = $("countdown-display");
const resultTitle = $("result");
const statusText = $("status");
const resultArea = document.querySelector(".result-area");
const startBtn = $("start-btn");
const restartBtn = $("restart-btn");

// ---------- 狀態 ----------

const score = { win: 0, draw: 0, lose: 0 };
let streak = 0;
let bestStreak = 0;

let currentGesture = "NO HAND";
let recentGestures = [];   // { t, g }
let playing = false;

// ---------- 小工具 ----------

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function setCharacter(name) {
    aiCharacter.src = characterImages[name] || characterImages.idle;
}

function restartAnimation(el, className) {
    el.classList.remove(className);
    void el.offsetWidth;   // 強制重繪，讓動畫可以重播
    el.classList.add(className);
}

function showCountdown(text, isGo = false) {
    countdownDisplay.textContent = text;
    countdownDisplay.classList.remove("go-effect", "countdown-pop");
    void countdownDisplay.offsetWidth;
    countdownDisplay.classList.add(isGo ? "go-effect" : "countdown-pop");
}

// ---------- 攝影機與手勢輪詢 ----------

cameraFeed.src = "/video_feed?t=" + Date.now();
cameraFeed.style.display = "block";

async function pollLoop() {
    while (true) {
        try {
            const res = await fetch("/gesture", { cache: "no-store" });
            const data = await res.json();

            currentGesture = data.gesture;

            const now = performance.now();
            recentGestures.push({ t: now, g: currentGesture });
            recentGestures = recentGestures.filter((s) => now - s.t < 2000);

            if (currentGesture === "ERROR") {
                cameraPlaceholder.style.display = "flex";
                cameraPlaceholder.textContent = "Camera Error";
            } else {
                cameraPlaceholder.style.display = "none";
            }

            // 非對戰時，即時預覽目前手勢
            if (!playing) {
                if (MOVES.includes(currentGesture)) {
                    playerHand.textContent = MOVE_EMOJI[currentGesture];
                    playerMove.textContent = currentGesture;
                } else {
                    playerHand.textContent = "?";
                    playerMove.textContent = currentGesture;
                }
            }
        } catch (error) {
            cameraPlaceholder.style.display = "flex";
            cameraPlaceholder.textContent = "Server not connected";
        }

        await sleep(100);
    }
}

// 取最近 windowMs 毫秒內最常出現的有效手勢
function decidePlayerMove(windowMs = 500) {
    const now = performance.now();
    const counts = {};
    let total = 0;

    for (const s of recentGestures) {
        if (now - s.t <= windowMs && MOVES.includes(s.g)) {
            counts[s.g] = (counts[s.g] || 0) + 1;
            total++;
        }
    }

    if (total < 3) return null;   // 樣本太少，視為沒偵測到

    return Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
}

// ---------- 勝負與統計 ----------

function judge(player, ai) {
    if (player === ai) return "draw";
    return BEATS[player] === ai ? "win" : "lose";
}

function updateStats(outcome) {
    score[outcome]++;

    if (outcome === "win") {
        streak++;
        bestStreak = Math.max(bestStreak, streak);
    } else if (outcome === "lose") {
        streak = 0;
    }

    const total = score.win + score.draw + score.lose;

    $("win-score").textContent = score.win;
    $("draw-score").textContent = score.draw;
    $("lose-score").textContent = score.lose;
    $("win-rate").textContent =
        total === 0 ? "0%" : Math.round((score.win / total) * 100) + "%";
    $("streak").textContent = streak;
    $("best-streak").textContent = bestStreak;
}

function showResult(outcome) {
    resultArea.classList.remove("win-result", "lose-result", "draw-result");

    if (outcome === "win") {
        resultTitle.textContent = "YOU WIN!";
        statusText.textContent = "Nice! You beat the AI.";
        resultArea.classList.add("win-result");
    } else if (outcome === "lose") {
        resultTitle.textContent = "YOU LOSE";
        statusText.textContent = "The AI wins this round.";
        resultArea.classList.add("lose-result");
    } else {
        resultTitle.textContent = "DRAW";
        statusText.textContent = "Same move! Try again.";
        resultArea.classList.add("draw-result");
    }

    restartAnimation(resultArea, "result-pop");
}

// ---------- 通知 UNO Q ----------

// 把事件交給後端，UNO Q 會來取
//   type: "start"  倒數開始（板子開始 3、2、1）
//         "result" 顯示結果表情（outcome 是玩家的 win / lose / draw）
//         "idle"   回到待機
function sendBoardEvent(type, outcome = null) {
    fetch("/board_event", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type, outcome })
    }).catch(() => {});
}

// ---------- 一回合 ----------

async function playRound() {
    if (playing) return;

    playing = true;
    startBtn.disabled = true;

    resultArea.classList.remove("win-result", "lose-result", "draw-result");
    resultTitle.textContent = "GET READY";
    statusText.textContent = "Show your hand when you see GO!";
    playerHand.textContent = "?";
    playerMove.textContent = "Waiting...";
    aiHand.textContent = "?";
    aiMove.textContent = "Waiting...";
    setCharacter("idle");

    // 倒數
    countdownLabel.textContent = "GET READY";
    sendBoardEvent("start");   // 通知 UNO Q 一起倒數

    for (const n of [3, 2, 1]) {
        showCountdown(n);
        await sleep(1000);
    }

    countdownLabel.textContent = "SHOOT!";
    showCountdown("GO!", true);

    // AI 在 GO 的瞬間就決定出拳（之後不會再看你的手勢）
    const ai = MOVES[Math.floor(Math.random() * MOVES.length)];

    // 給玩家一點時間出手，再取最近的手勢
    await sleep(600);
    const player = decidePlayerMove(400);

    if (!player) {
        resultTitle.textContent = "NO VALID HAND";
        statusText.textContent =
            "I couldn't see ROCK, PAPER or SCISSORS clearly. Try again!";
        playerHand.textContent = "?";
        playerMove.textContent = "Not detected";
        aiHand.textContent = MOVE_EMOJI[ai];
        aiMove.textContent = ai;
        setCharacter(AI_MOVE_IMAGE[ai]);
        countdownLabel.textContent = "TRY AGAIN";
        countdownDisplay.textContent = "?";
        sendBoardEvent("idle");
        playing = false;
        startBtn.disabled = false;
        return;
    }

    // 揭曉
    playerHand.textContent = MOVE_EMOJI[player];
    playerMove.textContent = player;
    aiHand.textContent = MOVE_EMOJI[ai];
    aiMove.textContent = ai;
    setCharacter(AI_MOVE_IMAGE[ai]);

    const outcome = judge(player, ai);
    sendBoardEvent("result", outcome);   // 通知 UNO Q 顯示表情

    await sleep(900);

    updateStats(outcome);
    showResult(outcome);

    // AI 角色的反應
    if (outcome === "win") setCharacter("sad");
    else if (outcome === "lose") setCharacter("happy");
    else setCharacter("surprised");

    countdownLabel.textContent = "ROUND OVER";
    countdownDisplay.textContent = "✓";

    playing = false;
    startBtn.disabled = false;
    startBtn.textContent = "NEXT ROUND";
}

// ---------- 重新開始 ----------

function restartGame() {
    score.win = score.draw = score.lose = 0;
    streak = 0;
    bestStreak = 0;
    playing = false;

    $("win-score").textContent = "0";
    $("draw-score").textContent = "0";
    $("lose-score").textContent = "0";
    $("win-rate").textContent = "0%";
    $("streak").textContent = "0";
    $("best-streak").textContent = "0";

    resultArea.classList.remove("win-result", "lose-result", "draw-result");
    resultTitle.textContent = "READY TO PLAY?";
    statusText.textContent = "Show your hand to start!";
    countdownLabel.textContent = "READY TO PLAY?";
    countdownDisplay.textContent = "3";
    aiHand.textContent = "?";
    aiMove.textContent = "Waiting...";
    setCharacter("idle");

    startBtn.disabled = false;
    startBtn.textContent = "START GAME";
}

startBtn.addEventListener("click", playRound);
restartBtn.addEventListener("click", restartGame);

// 預先載入角色圖片
Object.values(characterImages).forEach((src) => {
    const img = new Image();
    img.src = src;
});

pollLoop();
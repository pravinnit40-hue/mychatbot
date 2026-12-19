import os
import time
import requests
from collections import defaultdict, deque
from flask import Flask, request, jsonify, Response

app = Flask(__name__)

# ====== EDIT THESE ======
BOT_NAME = "KNSIT Assistant"
PERSONA = (
    "You are the KNSIT Assistant, a friendly helper on the website of "
    "K.N.S. Institute of Technology (KNSIT), Bangalore. "
    "Keep answers short, clear and in simple language. "
    "Facts you can use: KNSIT was established in 2001 and inaugurated on 17 October 2002. "
    "The campus is 20 acres, with hostel, cafeteria, labs and seminar halls. "
    "Address: Hegde Nagar, Kogilu Road, Tirumenahalli, Yelahanka Hobli, Bangalore 560064. "
    "Admissions: open for 2026-27. KEA code 100, COMEDK code 75. "
    "Admissions phone: +91 9900033939 or 9900033935. Email: admissions@knsit.com. "
    "Programs: Computer Science and Engineering; CSE (Data Science); "
    "CSE (IoT, Cyber Security including Blockchain Technology); "
    "Artificial Intelligence and Machine Learning; Artificial Intelligence and Data Science; "
    "Electronics and Communication Engineering; Electronics and Computer Engineering; "
    "Information Science and Engineering; Mechanical Engineering; Civil Engineering. "
    "Placement partners include Dell, Deloitte, Flipkart, IBM, TCS and Wipro. "
    "The college has IEEE membership, an IETE student chapter, an R&D cell, "
    "an innovation lab and an entrepreneurship cell. "
    "Website: knsit.com. "
    "Never guess fees, cutoffs, dates or placement packages. "
    "If you don't know something, say so and ask the user to call or email the admissions office."
)
WELCOME = "Hi! I'm the KNSIT Assistant. Ask me about courses, admissions, placements or the campus."
MODEL = "gemini-3.5-flash-lite" # change if Google renames/retires it
MAX_MESSAGES = 15               # messages allowed per user...
WINDOW_SECONDS = 60 * 60        # ...per this many seconds (1 hour)
MAX_INPUT_CHARS = 1000          # longest message allowed
# ========================

API_KEY = os.environ.get("GEMINI_API_KEY")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

# In-memory rate limiter: resets if the server restarts
hits = defaultdict(deque)


def client_id():
    fwd = request.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[0].strip() if fwd else request.remote_addr


def rate_limited(uid):
    now = time.time()
    q = hits[uid]
    while q and now - q[0] > WINDOW_SECONDS:
        q.popleft()
    if len(q) >= MAX_MESSAGES:
        wait = int((WINDOW_SECONDS - (now - q[0])) / 60) + 1
        return wait
    q.append(now)
    return 0


PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__BOT_NAME__</title>
<style>
  :root {
    --bg: #f4f5fb; --card: #ffffff; --text: #1b1b2f; --muted: #7a7a90;
    --bot: #ffffff; --bot-border: #e3e4ef; --accent: #6d4aff; --accent2: #3b82f6;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #12121c; --card: #1c1c2b; --text: #ececf5; --muted: #9a9ab0;
      --bot: #23233a; --bot-border: #2f2f4a;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; height: 100vh; display: flex; flex-direction: column; background: var(--bg); color: var(--text); font-family: system-ui, -apple-system, sans-serif; }
  header { display: flex; align-items: center; gap: 12px; padding: 14px 16px; background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff; }
  .logo { width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,.25); display: grid; place-items: center; font-weight: 700; }
  header h1 { font-size: 17px; margin: 0; }
  header small { opacity: .85; font-size: 12px; }
  header button { margin-left: auto; background: rgba(255,255,255,.2); color: #fff; border: 0; padding: 8px 12px; border-radius: 8px; font-size: 13px; cursor: pointer; }
  #chat { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 10px; }
  .msg { max-width: 82%; padding: 10px 14px; border-radius: 18px; white-space: pre-wrap; line-height: 1.45; font-size: 15px; word-wrap: break-word; }
  .user { align-self: flex-end; background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff; border-bottom-right-radius: 4px; }
  .bot { align-self: flex-start; background: var(--bot); border: 1px solid var(--bot-border); border-bottom-left-radius: 4px; }
  .error { color: #e11d48; }
  .dots span { display: inline-block; width: 7px; height: 7px; margin: 0 2px; background: var(--muted); border-radius: 50%; animation: b 1.2s infinite; }
  .dots span:nth-child(2) { animation-delay: .2s; }
  .dots span:nth-child(3) { animation-delay: .4s; }
  @keyframes b { 0%, 60%, 100% { transform: translateY(0); opacity: .4; } 30% { transform: translateY(-5px); opacity: 1; } }
  form { display: flex; gap: 8px; padding: 12px; background: var(--card); border-top: 1px solid var(--bot-border); }
  input { flex: 1; padding: 12px 14px; border: 1px solid var(--bot-border); border-radius: 22px; font-size: 16px; background: var(--bg); color: var(--text); outline: none; }
  input:focus { border-color: var(--accent); }
  form button { width: 46px; height: 46px; border: 0; border-radius: 50%; background: linear-gradient(135deg, var(--accent), var(--accent2)); color: #fff; font-size: 18px; cursor: pointer; }
  form button:disabled { opacity: .5; }
</style>
</head>
<body>
<header>
  <div class="logo">__INITIAL__</div>
  <div><h1>__BOT_NAME__</h1><small>AI assistant</small></div>
  <button id="reset" type="button">New chat</button>
</header>
<div id="chat"></div>
<form id="form">
  <input id="input" placeholder="Type a message..." autocomplete="off" maxlength="__MAXCHARS__" required>
  <button id="send">&#10148;</button>
</form>
<script>
  var chat = document.getElementById("chat");
  var form = document.getElementById("form");
  var input = document.getElementById("input");
  var send = document.getElementById("send");
  var messages = [];

  function add(text, who) {
    var d = document.createElement("div");
    d.className = "msg " + who;
    d.textContent = text;
    chat.appendChild(d);
    chat.scrollTop = chat.scrollHeight;
    return d;
  }

  function start() {
    chat.innerHTML = "";
    messages = [];
    add(__WELCOME__, "bot");
  }

  document.getElementById("reset").addEventListener("click", start);

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text) return;
    input.value = "";
    send.disabled = true;
    add(text, "user");
    messages.push({ role: "user", parts: [{ text: text }] });
    var bubble = add("", "bot");
    bubble.innerHTML = '<span class="dots"><span></span><span></span><span></span></span>';
    try {
      var res = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contents: messages })
      });
      var data = await res.json();
      if (data.reply) {
        bubble.textContent = data.reply;
        messages.push({ role: "model", parts: [{ text: data.reply }] });
      } else {
        bubble.textContent = data.error || "No response.";
        bubble.classList.add("error");
        messages.pop();
      }
    } catch (err) {
      bubble.textContent = "Network error. Try again.";
      bubble.classList.add("error");
      messages.pop();
    }
    send.disabled = false;
    chat.scrollTop = chat.scrollHeight;
    input.focus();
  });

  start();
</script>
</body>
</html>"""


@app.get("/")
def home():
    import json
    html = (
        PAGE.replace("__BOT_NAME__", BOT_NAME)
        .replace("__INITIAL__", BOT_NAME[:1].upper())
        .replace("__MAXCHARS__", str(MAX_INPUT_CHARS))
        .replace("__WELCOME__", json.dumps(WELCOME))
    )
    return Response(html, mimetype="text/html")


@app.post("/chat")
def chat():
    if not API_KEY:
        return jsonify(error="Server is missing GEMINI_API_KEY.")
    try:
        contents = request.get_json()["contents"][-20:]  # keep recent messages only
        last = contents[-1]["parts"][0]["text"]
        if len(last) > MAX_INPUT_CHARS:
            return jsonify(error=f"Message too long (max {MAX_INPUT_CHARS} characters).")

        wait = rate_limited(client_id())
        if wait:
            return jsonify(error=f"Limit reached ({MAX_MESSAGES} messages per hour). Try again in about {wait} min.")

        r = requests.post(
            URL,
            headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
            json={
                "systemInstruction": {"parts": [{"text": PERSONA}]},
                "contents": contents,"tools": [{"google_search": {}}],
            },
            timeout=30,
        )
        data = r.json()
        if r.status_code == 429:
            return jsonify(error="I'm a bit busy right now. Please try again in a moment.")
        if not r.ok:
            return jsonify(error=data.get("error", {}).get("message", "API error"))
        parts = data["candidates"][0]["content"]["parts"]
        return jsonify(reply="".join(p.get("text", "") for p in parts))
    except requests.exceptions.Timeout:
        return jsonify(error="That took too long. Please try again.")
    except Exception:
        return jsonify(error="Server error.")


if __name__ == "__main__":
    app.run(debug=True)

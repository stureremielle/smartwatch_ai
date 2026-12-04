# Band 9 AI bridge — full bot.
# Watch quick replies -> Telegram bot -> LLM -> answer back to wrist.
#
# Design:
#   * every message is a "chunk" appended to a draft question
#   * digits 1-9 / 0 pick from a menu (suggestions, profiles, follow-ups)
#   * GO sends the draft to the LLM
#   * NEW clears the draft
#   * answers are kept short so they fit on a notification screen
import json
import os
import re
import time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
    cfg = json.load(f)

TOKEN = cfg["telegram_token"]
API = "https://api.telegram.org/bot" + TOKEN
LLM_URL = cfg["api_base_url"].rstrip("/") + "/chat/completions"
LLM_KEY = cfg["api_key"]
MODEL = cfg.get("model", "gpt-4o-mini")
DELAY = cfg.get("reply_delay_seconds", 2)     # pause before sending, keeps band forwarding reliable
ALLOWED = set(cfg.get("allowed_chat_ids") or [])
OFFSET_FILE = os.path.join(HERE, "offset.txt")

PROFILES = {
    "general": "You are a helpful assistant answering on a smartwatch screen. "
               "Be extremely concise: max 2 short sentences, no markdown.",
    "coding": "You are a senior software engineer. Answer in max 3 short lines, "
              "plain text, no markdown. Give the direct fix first.",
    "fitness": "You are a fitness coach. Give practical numbers and short advice, "
               "max 2 short sentences.",
    "food": "You are a nutrition and cooking assistant. Give concise, practical "
            "answers, max 2 short sentences.",
}

DEFAULT_MENU = [
    {"t": "new question", "kind": "new"},
    {"t": "profile", "kind": "profiles"},
    {"t": "what can you do", "kind": "ask", "extra": "What can you do?"},
]

sessions = {}   # chat_id -> state


# ---------------- plumbing ----------------

def send(chat_id, text):
    time.sleep(DELAY)
    text = text[:900]
    try:
        requests.post(API + "/sendMessage",
                      data={"chat_id": chat_id, "text": text,
                            "disable_web_page_preview": "true"}, timeout=30)
    except Exception as e:
        print("send error:", e)


def load_offset():
    try:
        return int(open(OFFSET_FILE).read().strip())
    except Exception:
        return 0


def save_offset(n):
    try:
        open(OFFSET_FILE, "w").write(str(n))
    except Exception:
        pass


def llm(system, user, max_tokens=160):
    try:
        r = requests.post(LLM_URL, timeout=90, headers={
            "Authorization": "Bearer " + LLM_KEY,
            "Content-Type": "application/json",
        }, json={
            "model": MODEL,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0.7,
            "max_tokens": max_tokens,
        })
        data = r.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return "LLM error: " + str(e)[:120]


# ---------------- views ----------------

def sess(chat_id):
    s = sessions.get(chat_id)
    if not s:
        s = {"mode": "ask", "draft": "", "options": [], "profile": "general",
             "last": "", "last_draft": ""}
        sessions[chat_id] = s
    return s


def render_options(s):
    if not s["options"]:
        return ""
    lines = [str(i + 1) + ". " + o["t"] for i, o in enumerate(s["options"][:9])]
    return "\n".join(lines)


def show_compose(chat_id, s):
    s["mode"] = "compose"
    s["options"] = [
        {"t": "suggest words", "kind": "suggest"},
        {"t": "SEND (GO)", "kind": "ask_draft"},
        {"t": "clear", "kind": "new"},
    ]
    draft = s["draft"] or "(empty)"
    send(chat_id, "Draft: " + draft + "\n" + render_options(s))


def show_profiles(chat_id, s):
    s["mode"] = "profiles"
    s["options"] = [{"t": name, "kind": "setprofile", "name": name}
                    for name in list(PROFILES)[:9]]
    send(chat_id, "Profile now: " + s["profile"] + "\n" + render_options(s))


def show_menu(chat_id, s):
    s["mode"] = "menu"
    s["options"] = list(DEFAULT_MENU)
    send(chat_id, "What next?\n" + render_options(s))


# ---------------- actions ----------------

def do_suggest(chat_id, s):
    base = s["draft"] or ""
    system = (
        "You help someone compose a question on a smartwatch by offering continuations. "
        "The user has typed a partial message. Reply with exactly 9 short continuations, "
        "one per line, no numbering, no quotes, each at most 6 words, each a natural way "
        "to finish or extend the message. Domain: " + s["profile"] + "."
    )
    raw = llm(system, "Partial message: " + (base or "(empty, start a question)"), 220)
    opts = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()][:9]
    if not opts:
        send(chat_id, "No suggestions. Send a chunk, GO to send.")
        s["mode"] = "compose"
        return
    s["mode"] = "suggest"
    s["options"] = [{"t": o, "kind": "append", "text": o} for o in opts]
    send(chat_id, "Pick to add:\n" + render_options(s))


def do_ask(chat_id, s, override=None):
    q = (override or s["draft"]).strip()
    if not q:
        send(chat_id, "Draft empty. Send a chunk first.")
        s["mode"] = "compose"
        return
    s["last_draft"] = q
    answer = llm(PROFILES.get(s["profile"], PROFILES["general"]), q)
    s["last"] = answer
    s["mode"] = "answer"
    s["options"] = [
        {"t": "more detail", "kind": "ask", "extra": q + " — explain in more detail."},
        {"t": "simpler", "kind": "ask", "extra": q + " — answer more simply."},
        {"t": "new question", "kind": "new"},
        {"t": "profile", "kind": "profiles"},
    ]
    send(chat_id, answer + "\n—\n" + render_options(s))


def do_action(chat_id, s, action):
    k = action["kind"]
    if k == "new":
        s["draft"] = ""
        do_suggest(chat_id, s)      # straight to starter suggestions, fewer taps
    elif k == "profiles":
        show_profiles(chat_id, s)
    elif k == "setprofile":
        s["profile"] = action["name"]
        s["draft"] = ""
        send(chat_id, "Profile: " + s["profile"])
        show_compose(chat_id, s)
    elif k == "append":
        s["draft"] = (s["draft"] + " " + action["text"]).strip()
        show_compose(chat_id, s)
    elif k == "suggest":
        do_suggest(chat_id, s)
    elif k == "ask":
        do_ask(chat_id, s, action.get("extra"))
    elif k == "ask_draft":
        do_ask(chat_id, s)


# ---------------- input handling ----------------

def handle(chat_id, text):
    s = sess(chat_id)
    t = text.strip()
    low = t.lower()

    if low in ("/start", "hi", "hello"):
        send(chat_id, "Band AI ready. Send a chunk, or:\n" + render_options(
            {**s, "options": DEFAULT_MENU}))
        s["options"] = list(DEFAULT_MENU)
        s["mode"] = "menu"
        return

    if low in ("new", "clear"):
        s["draft"] = ""
        show_compose(chat_id, s)
        return

    if low in ("go", "send", "/ask"):
        do_ask(chat_id, s)
        return

    if low in ("profiles", "profile"):
        show_profiles(chat_id, s)
        return

    if low in ("more", "suggest", "?"):
        do_suggest(chat_id, s)
        return

    # 0 = SEND (GO). Digits 1-9 pick menu options; a 10-slot reply set is enough.
    if t == "0":
        do_ask(chat_id, s)
        return

    # option label typed as text (e.g. a canned reply "more detail")
    for o in s["options"]:
        if low == o["t"].lower():
            do_action(chat_id, s, o)
            return

    # digit -> pick option
    if re.fullmatch(r"\d", t):
        n = int(t)
        if 1 <= n <= len(s["options"]):
            do_action(chat_id, s, s["options"][n - 1])
        else:
            send(chat_id, "No option " + t + ". Send text or NEW.")
        return

    # anything else is a chunk appended to the draft
    s["draft"] = (s["draft"] + " " + t).strip()
    if len(t.split()) > 4 or t.endswith("?"):
        do_ask(chat_id, s)          # long chunk / real question -> just answer it
    else:
        show_compose(chat_id, s)


def main():
    offset = load_offset()
    print("Band AI bot running. Profile:", "general")
    while True:
        try:
            r = requests.get(API + "/getUpdates",
                             params={"timeout": 30, "offset": offset}, timeout=45)
            for u in r.json().get("result", []):
                offset = u["update_id"] + 1
                save_offset(offset)
                msg = u.get("message") or {}
                txt = msg.get("text")
                chat_id = (msg.get("chat") or {}).get("id")
                if not txt or chat_id is None:
                    continue
                if ALLOWED and chat_id not in ALLOWED:
                    print("ignoring chat", chat_id)
                    continue
                print("in:", txt)
                handle(chat_id, txt)
        except Exception as e:
            print("poll error:", e, "- retrying in 5s")
            time.sleep(5)


if __name__ == "__main__":
    main()

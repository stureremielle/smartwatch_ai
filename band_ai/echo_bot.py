# Band 9 AI bridge — step 1: echo test (Termux)
# Every message you/band send -> bot echoes it back to your wrist.
import json
import time
import requests  # pkg install python && pip install requests

with open("config.json") as f:
    cfg = json.load(f)

ECHO_DELAY = 3  # seconds to wait before replying — gives band/Gadgetbridge time to catch up

API = "https://api.telegram.org/bot" + cfg["telegram_token"]
offset = 0
print("Echo bot running. Send your bot a message from Telegram.")

while True:
    try:
        r = requests.get(API + "/getUpdates", params={"timeout": 30, "offset": offset}, timeout=40)
        for u in r.json().get("result", []):
            offset = u["update_id"] + 1
            msg = u.get("message") or {}
            if msg.get("text"):
                time.sleep(ECHO_DELAY)
                requests.post(API + "/sendMessage", data={
                    "chat_id": msg["chat"]["id"],
                    "text": "echo: " + msg["text"],
                })
                print("echoed:", msg["text"])
    except Exception as e:
        print("error:", e, "- retrying in 5s")
        time.sleep(5)

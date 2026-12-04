# smartwatch_ai

Bridge a Huawei Band 9 to an AI model through a Telegram bot.

The Band 9 can't run custom apps, so the input path is: phone notification
reaches the wrist -> reply with a canned Gadgetbridge reply -> Gadgetbridge
sends it as a Telegram message -> bot answers -> answer comes back to the wrist
as a notification.

Requires a Gadgetbridge build from January 2025 or later (canned-reply sending
was added then).

## Files

- `band_ai/echo_bot.py` — step 1 smoke test. Long-polls Telegram `getUpdates`
  and echoes every text message back to the sender after a short delay.
- `band_ai/config.example.json` — copy to `band_ai/config.json` and fill in.

## Setup (phone, Termux)

```sh
pkg install python
pip install requests
git clone <this repo>
cd smartwatch_ai/band_ai
cp config.example.json config.json   # then edit it
python echo_bot.py
```

Create the bot with [@BotFather](https://t.me/BotFather) and put its token in
`config.json`. `config.json` is gitignored — it holds live credentials, don't
commit it.

Run the echo test: send the bot any message from the phone, and the reply should
appear on the watch. Then move on to the real bot (menu, chunked answers,
predictive answers, knowledge profiles).

## Roadmap

- [x] Echo test
- [ ] Command menu via Telegram inline keyboards
- [ ] Chunk replies to fit watch notification limits
- [ ] Predictive/follow-up suggestions
- [ ] Personal knowledge profiles

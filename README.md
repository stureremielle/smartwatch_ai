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
appear on the watch. Then run the real bot:

```sh
python bot.py
```

## Using the bot from the wrist

Set these canned replies in Gadgetbridge (Device → Calls and notifications →
Replies → Update on device). Ten slots is enough — just the digits:

`0` `1` `2` `3` `4` `5` `6` `7` `8` `9`

`1`–`9` pick a numbered menu option, `0` sends the draft (SEND/GO).

Flow:

- `1` in the empty-draft menu asks the model for 9 word-continuations; pick one
  with a digit to add it. Repeat until the question is complete.
- `0` sends the draft to the model; the answer comes back to the wrist.
- After an answer: `1` more detail, `2` simpler, `3` new question, `4` profile.
- Menu option `3` (clear) empties the draft.

Typing from the phone still works: `GO`/`send`, `NEW`/`clear`, `profile`, any
text. Text with 5+ words or ending in `?` is answered immediately.

## Important

Gadgetbridge by default does not forward notifications while the phone screen
is on. When testing from the phone, lock it right after sending, or enable the
per-app "send when screen is on" override for Telegram.

## Roadmap

- [x] Echo test
- [x] Menu-driven bot: digits navigate dynamic menus
- [x] Chunked drafting with `GO` to send
- [x] Predictive continuations (9 options, model-generated)
- [x] Knowledge profiles (general / coding / fitness / food)

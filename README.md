# Naija Ads Market Bot (Render Deployment)

This bot handles buyer/seller menu, collects referral and payment proof, sends to admin with Approve/Reject buttons, and on approval generates a one‑time, short‑expiry invite link to the seller group.

## Files
- `bot.py` — the bot code (uses long polling; no web server needed)
- `requirements.txt` — Python dependencies

## Environment variables (set in Render)
- `BOT_TOKEN` — your Telegram bot token from BotFather
- `ADMIN_ID` — your numeric Telegram user ID (e.g., 1344029514)
- `GROUP_USERNAME` — the public username of your group **without** `https://t.me/`, e.g. `NaijaAdsSubmission`

## Start command
```
python bot.py
```

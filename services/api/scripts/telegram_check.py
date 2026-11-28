"""Check your Telegram setup, and find the chat ids you need.

  python scripts/telegram_check.py          # who is the bot, and which chats have messaged it
  python scripts/telegram_check.py --send   # also send a test message to the configured chats

Steps first (once):
  1. In Telegram, talk to @BotFather: /newbot, then copy the token into .env as TELEGRAM_BOT_TOKEN.
  2. Each family member opens the bot and sends /start. For the demo "112 dispatcher", use a second
     chat (another phone, or a group with the bot added) and send /start or any message there.
  3. Run this script: it lists the chat ids. Put them in .env as TELEGRAM_FAMILY_CHAT_IDS (comma
     separated) and TELEGRAM_DISPATCH_CHAT_ID, and set ALERTS_MODE=telegram.

The token is read from the environment or the repo's .env and is never printed. This script has NOT been
run against the real Telegram by the person who wrote it: run it once yourself before the demo.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.telegram_alerts import TelegramClient, TelegramError, chats_seen  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
NAMES = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_FAMILY_CHAT_IDS", "TELEGRAM_DISPATCH_CHAT_ID", "ALERTS_MODE")


def load_env() -> None:
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name in NAMES and not os.getenv(name):
            os.environ[name] = value.strip().strip("\"'")


def get(token: str, method: str) -> dict:
    response = httpx.get(f"https://api.telegram.org/bot{token}/{method}", timeout=15)
    body = response.json()
    if not body.get("ok"):
        raise SystemExit(f"{method} failed: {str(body.get('description', 'error')).replace(token, '***')}")
    return body["result"]


async def send_tests(token: str) -> None:
    client = TelegramClient(token)
    family = [c.strip() for c in os.getenv("TELEGRAM_FAMILY_CHAT_IDS", "").split(",") if c.strip()]
    dispatch = os.getenv("TELEGRAM_DISPATCH_CHAT_ID", "").strip()
    targets = [(c, "Hera test: this is how a family alert will arrive.") for c in family]
    if dispatch:
        targets.append((dispatch, "Hera test: SIMULATED 112 dispatch chat. No real emergency call is ever made."))
    if not targets:
        print("No chat ids are set yet, so nothing was sent.")
    for chat, text in targets:
        try:
            await client.send_message(chat, text)
            print(f"  sent to {chat}: ok")
        except TelegramError as exc:
            print(f"  sent to {chat}: FAILED ({exc})")
    await client.aclose()


def main() -> None:
    load_env()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set (environment or the repo's .env). See the steps at the top of this file.")
    bot = get(token, "getMe")
    print(f"Bot: @{bot.get('username')} ({bot.get('first_name')})")
    chats = chats_seen(get(token, "getUpdates"))
    if chats:
        print("Chats that have messaged the bot (chat id: name):")
        for chat_id, name in chats.items():
            print(f"  {chat_id}: {name}")
    else:
        print("No chats yet. Open the bot in Telegram and send /start, then run this again.")
    print(f"ALERTS_MODE={os.getenv('ALERTS_MODE', 'mock')}  (set it to telegram to use Telegram)")
    if "--send" in sys.argv:
        print("Sending test messages:")
        asyncio.run(send_tests(token))


if __name__ == "__main__":
    main()

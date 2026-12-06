"""Faz 6: Telegram notifications. Never raises: a failed notification must not break publishing."""
import requests

from . import config


def send(text: str) -> None:
    token = config.env("TELEGRAM_BOT_TOKEN", required=False)
    chat_id = config.env("TELEGRAM_CHAT_ID", required=False)
    if not token or not chat_id:
        print("[notify] Telegram not configured:", text)
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": False},
            timeout=30,
        )
        if not r.ok:
            print(f"[notify] Telegram HTTP {r.status_code}: {r.text[:200]}")
    except Exception as e:  # noqa: BLE001
        print("[notify] Telegram failed:", e)

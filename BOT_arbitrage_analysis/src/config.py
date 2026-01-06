import os
from dataclasses import dataclass
from dotenv import load_dotenv

# підвантажуємо .env з кореня проекту
load_dotenv()

for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(k, None)

@dataclass
class Settings:
    bot_token: str
    default_interval: str
    admin_id: int | None

    # --------- налаштування для ШІ ----------
    openai_api_key: str | None
    openai_model: str


def _load_settings() -> Settings:
    bot_token = os.environ.get("BOT_TOKEN", "").strip()
    if not bot_token:
        raise RuntimeError("Не знайдено BOT_TOKEN у .env або змінних середовища")

    default_interval = os.environ.get("DEFAULT_INTERVAL", "1h").strip() or "1h"

    admin_raw = os.environ.get("ADMIN_ID")
    admin_id: int | None
    if admin_raw and admin_raw.strip():
        try:
            admin_id = int(admin_raw.strip())
        except ValueError:
            admin_id = None
    else:
        admin_id = None

        # десь у settings
    admin_ids: list[int] = [605086291]  # заміни на свій Telegram user id


    # --------- зчитуємо OpenAI -----------
    openai_api_key = os.environ.get("OPENAI_API_KEY")
    if openai_api_key:
        openai_api_key = openai_api_key.strip() or None

    openai_model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini").strip() or "gpt-4.1-mini"

    return Settings(
        bot_token=bot_token,
        default_interval=default_interval,
        admin_id=admin_id,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
    )


settings = _load_settings()

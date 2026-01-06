# src/main.py
import os
# гарантія: жодних кривих проксі з оточення
for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(k, None)

import asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from src.config import settings
from src.services.scheduler import live_loop_15s
from src.services.db import init_db
from src.services.x_store import init_x_store
from src.services.ingest_x import ingest_loop

# роутери
from src.handlers import start, menu, coin, admin, radar, pro_analyze, news, billing
from src.handlers import coins_trending, coins_events  # екрани аналізу з X/події

async def main():
    init_db()
    init_x_store()  # БД для X/медіа

    bot = Bot(
        settings.bot_token,
        default=DefaultBotProperties(),
    )
    dp = Dispatcher()

    # спочатку всі функціональні роутери
    dp.include_router(menu.router)
    dp.include_router(coin.router)
    dp.include_router(admin.router)
    dp.include_router(radar.router)
    dp.include_router(pro_analyze.router)
    dp.include_router(news.router)
    dp.include_router(billing.router)
    dp.include_router(coins_trending.router)
    dp.include_router(coins_events.router)

    # ✅ фолбек /start — останнім
    dp.include_router(start.router)

    # фони
    asyncio.create_task(live_loop_15s(bot))      # тригери по цінах
    asyncio.create_task(ingest_loop(120))        # індексація X/медіа кожні ~2 хв

    await bot.delete_webhook(drop_pending_updates=True)
    print("Бот запущено!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

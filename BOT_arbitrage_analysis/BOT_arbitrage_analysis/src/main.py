# src/main.py
import os
import asyncio

# гарантія: жодних кривих проксі з оточення
for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(k, None)

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from src.config import settings
from src.services.scheduler import live_loop_15s
from src.services.db import init_db
from src.services.x_store import init_x_store
from src.services.ingest_x import ingest_loop

# роутери
from src.handlers import start, menu, coin, admin, radar, pro_analyze, news, billing
from src.handlers import coins_trending, coins_events


def build_bot_and_dispatcher() -> tuple[Bot, Dispatcher]:
    """
    Єдина точка збірки бота/диспетчера — і для polling, і для webhook.
    """
    init_db()
    init_x_store()

    bot = Bot(
        settings.bot_token,  # settings має брати BOT_TOKEN з env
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

    # фолбек /start — останнім
    dp.include_router(start.router)

    return bot, dp


def start_background_tasks(bot: Bot) -> None:
    """
    Запуск фонів: трекінг/скедулер/індексація новин.
    """
    asyncio.create_task(live_loop_15s(bot))
    asyncio.create_task(ingest_loop(120))


async def run_polling() -> None:
    bot, dp = build_bot_and_dispatcher()

    # фони
    start_background_tasks(bot)

    # для polling важливо вимкнути webhook
    await bot.delete_webhook(drop_pending_updates=True)

    print("Бот запущено (polling)!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(run_polling())

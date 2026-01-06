# src/webhook_main.py
import os
import asyncio
import logging
from aiohttp import web

from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from src.main import build_bot_and_dispatcher, start_background_tasks

logging.basicConfig(level=logging.INFO)


async def on_startup(app: web.Application):
    bot = app["bot"]

    # Render Web Service дає публічний URL. Якщо раптом нема — задай вручну WEBHOOK_BASE_URL.
    base_url = os.getenv("RENDER_EXTERNAL_URL") or os.getenv("WEBHOOK_BASE_URL")
    if not base_url:
        raise RuntimeError("Set WEBHOOK_BASE_URL (or use Render Web Service with RENDER_EXTERNAL_URL).")

    secret = os.getenv("WEBHOOK_SECRET")
    if not secret:
        raise RuntimeError("Set WEBHOOK_SECRET (any random long string).")

    path = os.getenv("WEBHOOK_PATH", f"/tg/{secret}")

    await bot.set_webhook(url=base_url.rstrip("/") + path, secret_token=secret)
    logging.info("Webhook set: %s", base_url.rstrip("/") + path)

    # фони
    start_background_tasks(bot)


async def on_shutdown(app: web.Application):
    bot = app["bot"]
    await bot.delete_webhook(drop_pending_updates=False)
    logging.info("Webhook deleted")


async def main():
    bot, dp = build_bot_and_dispatcher()

    app = web.Application()
    app["bot"] = bot
    app["dp"] = dp

    # healthcheck
    app.router.add_get("/", lambda r: web.Response(text="ok"))

    secret = os.getenv("WEBHOOK_SECRET")
    path = os.getenv("WEBHOOK_PATH", f"/tg/{secret or 'secret'}")

    # webhook handler
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=secret,
    ).register(app, path=path)

    setup_application(app, dp, bot=bot)

    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    port = int(os.getenv("PORT", "10000"))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

    logging.info("HTTP server started on 0.0.0.0:%s", port)

    # не виходимо
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())

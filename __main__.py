"""
NutriAgent — Entry point
Run with: python __main__.py (from project root)
Starts FastAPI + Telegram bot + scheduler concurrently.
"""
import asyncio
import logging

import uvicorn

from config.settings import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("nutri_agent")


async def run_api() -> None:
    config = uvicorn.Config(
        "api.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


async def run_bot() -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        log.warning("TELEGRAM_BOT_TOKEN not set — skipping bot startup.")
        return
    from bot.telegram_bot import build_application

    app = build_application()
    async with app:
        await app.updater.start_polling()
        await app.start()
        log.info("Telegram bot polling started.")
        stop_event = asyncio.Event()
        try:
            await stop_event.wait()
        finally:
            await app.updater.stop()
            await app.stop()


async def run_scheduler() -> None:
    from scheduler.jobs import build_scheduler

    scheduler = build_scheduler()
    scheduler.start()
    log.info("APScheduler started with jobs: %s", [j.name for j in scheduler.get_jobs()])
    try:
        while True:
            await asyncio.sleep(60)
    finally:
        scheduler.shutdown(wait=False)
        log.info("APScheduler stopped.")


async def main() -> None:
    log.info("NutriAgent starting...")
    log.info("  API   -> http://%s:%s", settings.API_HOST, settings.API_PORT)
    log.info("  Model -> %s (local) + %s (cloud)", settings.OLLAMA_MODEL, settings.OPENAI_MODEL)
    log.info("  Tickers -> %s", settings.TICKERS)

    await asyncio.gather(
        run_api(),
        run_bot(),
        run_scheduler(),
        return_exceptions=True,
    )


if __name__ == "__main__":
    asyncio.run(main())

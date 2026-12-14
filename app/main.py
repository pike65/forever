import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from loguru import logger

from app.core.config import settings
from app.core.logging import setup_logger
from app.database.db import async_session_factory, engine, init_db
from app.middlewares.db_session import DbSessionMiddleware

# Routers
from app.modules.users.routers import router as users_router
from app.modules.workouts.routers import router as workouts_router

bot = Bot(
    token=settings.BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


async def on_startup() -> None:
    await init_db()
    bot_info = await bot.get_me()
    logger.success(
        f"Bot started successfully: @{bot_info.username} [ID: {bot_info.id}]"
    )


async def on_shutdown() -> None:
    logger.warning("Stopping bot...")
    await engine.dispose()
    logger.info("Database engine disposed.")


async def main() -> None:
    setup_logger()

    dp.update.middleware(DbSessionMiddleware(session_pool=async_session_factory))
    dp.include_router(users_router)
    dp.include_router(workouts_router)

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    except Exception:  # noqa ble001
        logger.exception("Error occurred during bot runtime.")
    finally:
        await bot.session.close()
        logger.info("Bot session closed. Bot is fully stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt, SystemExit:
        logger.info("Bot was terminated by user (Ctrl+C).")

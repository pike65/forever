import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import MenuButtonWebApp, WebAppInfo
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app.api.router import api_router
from app.core.config import settings
from app.database.db import async_session_factory, engine, init_db
from app.middlewares.db_session import DbSessionMiddleware

# Bot routers
from app.modules.users.routers import router as users_router
from app.modules.workouts.routers import router as workouts_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    # 1. Initialize db
    await init_db()

    # 2. Configure Bot & Dispatcher
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(DbSessionMiddleware(async_session_factory))
    dp.include_router(users_router)
    dp.include_router(workouts_router)

    # 3. Set persistent Telegram Menu Button if MINI_APP_URL is configured
    if settings.MINI_APP_URL:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Dashboard",
                web_app=WebAppInfo(url=settings.MINI_APP_URL),
            )
        )

    me = await bot.get_me()
    logger.success(f"Bot started successfully: @{me.username} [ID: {me.id}]")

    # 4. Run Telegram polling in the background alongside FastAPI
    polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))

    yield

    # 5. Graceful shutdown
    logger.warning("Stopping bot and API...")
    await dp.stop_polling()
    polling_task.cancel()
    with suppress(asyncio.CancelledError):
        await polling_task
    await bot.session.close()
    await engine.dispose()
    logger.info("Shutdown complete.")


app = FastAPI(title="4ever Workout Tracker API", lifespan=lifespan)
app.include_router(api_router)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
async def serve_mini_app() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)

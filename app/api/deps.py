from collections.abc import AsyncGenerator
from typing import Annotated

from aiogram.utils.web_app import WebAppInitData, safe_parse_webapp_init_data
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.db import async_session_factory
from app.database.models import BotUser

api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Provides a scoped async SQLAlchemy session for each HTTP request."""
    async with async_session_factory() as session:
        yield session


DbSession = Annotated[AsyncSession, Depends(get_db)]


def verify_telegram_init_data(authorization: str | None) -> int:
    """
    Validates the 'Authorization: tma <initData>' header using HMAC-SHA256
    via Aiogram's safe_parse_webapp_init_data. Returns the verified Telegram user_id.
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header.",
        )

    scheme, _, credentials = authorization.partition(" ")
    scheme = scheme.lower()

    # Optional dev shortcut for testing
    if scheme == "dev" and getattr(settings, "DEBUG", False):
        if credentials.isdigit():
            return int(credentials)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid dev user ID.",
        )

    if scheme != "tma" or not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must use 'tma <initData>' scheme.",
        )

    try:
        parsed: WebAppInitData = safe_parse_webapp_init_data(
            token=settings.BOT_TOKEN,
            init_data=credentials,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Telegram initData signature.",
        ) from exc

    if not parsed.user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram user payload missing from initData.",
        )

    return parsed.user.id


async def get_current_user(
    session: DbSession,
    authorization: Annotated[str | None, Security(api_key_header)] = None,
) -> BotUser:
    """FastAPI dependency that authenticates the Telegram user and loads their DB record."""
    user_id = verify_telegram_init_data(authorization)
    user = await session.get(BotUser, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not registered. Send /start to the bot first.",
        )
    return user


CurrentUser = Annotated[BotUser, Depends(get_current_user)]

from datetime import UTC, datetime
from html import escape

from aiogram.types import User
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import BotUser


async def add_user_to_db(user_data: User, db: AsyncSession) -> str:
    user_db = await db.get(BotUser, user_data.id)

    if user_db:
        name = escape(user_db.first_name or "there")
        return (
            f"Welcome back, <b>{name}</b>.\n\n"
            f"Hit <b>Start Workout</b> below and send your workout session log "
            f"in plain text - <b>4ever</b> will structure and save it automatically.\n\n"
            f"<blockquote><i>Reminder: one workout session for every user per day  "
            f"due to AI request limitations.</i></blockquote>"
        )

    user = BotUser(
        user_id=user_data.id,
        username=user_data.username,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        is_admin=False,
        created_at=datetime.now(UTC),
    )

    db.add(user)

    try:
        await db.commit()
        name = escape(user.first_name or "there")
        return (
            f"Welcome to <b>4ever</b>, <b>{name}</b>.\n\n"
            f"No spreadsheets, no forms. Just type your workout as a plain text "
            f"and let AI parse, organize, and track your progress.\n\n"
            f"<blockquote><i>Note: each user gets one logged session per day "
            f"due to AI request limits - thus use it wisely.</i></blockquote>\n\n"
            f"Tap <b>Start Workout</b> whenever you are ready."
        )
    except IntegrityError:
        await db.rollback()
        return "Unexpected error happened. Try again later or use /help."

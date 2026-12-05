from datetime import UTC, datetime

from aiogram.types import User
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import BotUser


async def add_user_to_db(user_data: User, db: AsyncSession) -> str:
    user_db = await db.get(BotUser, user_data.id)

    if user_db:
        return f"Welcome {user_db.first_name}!"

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
        return f"Welcome new {user.first_name}!"
    except IntegrityError:
        await db.rollback()
        return "Unexpected error happened. Try later or use /help."

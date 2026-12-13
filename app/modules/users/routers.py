from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users import service
from app.shared.keyboards import get_start_workout_kb

router = Router(name="users")


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    await message.answer(
        await service.add_user_to_db(message.from_user, session),
        reply_markup=get_start_workout_kb(),
    )

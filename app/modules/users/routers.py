from aiogram import Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users import service
from app.shared.keyboards import get_mini_app_inline_kb, get_start_workout_kb

router = Router(name="users")


@router.message(StateFilter(None), CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    welcome_text = await service.add_user_to_db(message.from_user, session)
    await message.answer(
        welcome_text,
        reply_markup=get_start_workout_kb(),
    )
    mini_app_kb = get_mini_app_inline_kb()
    if mini_app_kb:
        await message.answer(
            "Track your progress, edit sets, or export your history:",
            reply_markup=mini_app_kb,
        )

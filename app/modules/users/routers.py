from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users import service

router = Router(name="users")


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    if not message.from_user:
        return
    await message.answer(await service.add_user_to_db(message.from_user, session))


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer("🪬 Regarding any errors contact: @wishmaster4")

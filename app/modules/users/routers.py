from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router(name="users")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not message.from_user:
        return
    await message.answer(f"Привет, {message.from_user.full_name}!")


@router.message(F.text)
async def echo_text(message: Message) -> None:
    await message.answer(f"Вы написали: {message.text}")

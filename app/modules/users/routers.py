from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router(name="users")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        f"Yo, {message.from_user.first_name}! Welcome to jim bro welcome to jim!"
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer("Help needs bro.")

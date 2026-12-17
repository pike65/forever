from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.core.config import settings

BTN_START_WORKOUT = "🧊 START WORKOUT"
BTN_FINISH_WORKOUT = "✅ FINISH WORKOUT"
BTN_CANCEL_WORKOUT = "❌ CANCEL WORKOUT"


def get_start_workout_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_START_WORKOUT)]],
        resize_keyboard=True,
    )


def get_recording_workout_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=BTN_FINISH_WORKOUT),
                KeyboardButton(text=BTN_CANCEL_WORKOUT),
            ]
        ],
        resize_keyboard=True,
    )


def get_mini_app_inline_kb() -> InlineKeyboardMarkup | None:
    if not settings.MINI_APP_URL:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📊 Open Workout Dashboard",
                    web_app=WebAppInfo(url=settings.MINI_APP_URL),
                )
            ]
        ]
    )

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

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

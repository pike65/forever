from aiogram.utils.keyboard import ReplyKeyboardBuilder


def get_start_workout_kb():
    builder = ReplyKeyboardBuilder()

    builder.button(text="START WORKOUT")

    return builder.as_markup(resize_keyboard=True)


def get_control_workout_kb():
    builder = ReplyKeyboardBuilder()

    builder.button(text="CANCEL WORKOUT")
    builder.button(text="FINISH WORKOUT")

    return builder.as_markup(resize_keyboard=True)

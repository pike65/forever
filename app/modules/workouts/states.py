from aiogram.fsm.state import State, StatesGroup


class WorkoutStates(StatesGroup):
    recording = State()

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, ReactionTypeEmoji
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.workouts import service
from app.modules.workouts.ai_parser import parse_workout_notes
from app.modules.workouts.states import WorkoutStates
from app.shared.keyboards import (
    BTN_CANCEL_WORKOUT,
    BTN_FINISH_WORKOUT,
    BTN_START_WORKOUT,
    get_recording_workout_kb,
    get_start_workout_kb,
)

router = Router(name="workouts")


def _format_workout_receipt(sets: list, display_map: dict[str, str]) -> str:
    exercise_blocks: list[tuple[str, list]] = []
    for s in sets:
        if exercise_blocks and exercise_blocks[-1][0] == s.exercise_name:
            exercise_blocks[-1][1].append(s)
        else:
            exercise_blocks.append((s.exercise_name, [s]))

    lines = ["✅ <b>Workout Saved!</b>\n"]
    for slug, ex_sets in exercise_blocks:
        name = display_map.get(slug, slug)
        weight_groups: dict[float, list[str]] = {}
        for s in ex_sets:
            weight_groups.setdefault(s.weight, []).append(str(s.reps))

        parts = []
        for weight, reps_list in weight_groups.items():
            w_str = "Bodyweight" if weight == 0 else f"{weight:g} kg"
            parts.append(f"{w_str}: {' / '.join(reps_list)}")

        lines.append(f"• <b>{name}</b> — {' | '.join(parts)}")

    return "\n".join(lines)


@router.message(StateFilter(None), F.text == BTN_START_WORKOUT)
async def start_workout(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.from_user:
        return

    allowed, error_msg = await service.can_start_workout(message.from_user.id, session)
    if not allowed:
        await message.answer(
            error_msg or "Cannot start workout right now.",
            reply_markup=get_start_workout_kb(),
        )
        return

    await state.set_state(WorkoutStates.recording)
    await state.update_data(notes=[])

    await message.answer(
        "<b>Workout started!</b>\n\n"
        "Send your sets as normal messages (one or many), e.g.:\n"
        "<code>bench 80kg 3x8, pullups 12 10 9</code>\n\n"
        "Press <b>FINISH WORKOUT</b> when done or <b>CANCEL WORKOUT</b> to discard.",
        reply_markup=get_recording_workout_kb(),
    )


@router.message(StateFilter(WorkoutStates.recording), F.text == BTN_CANCEL_WORKOUT)
async def cancel_workout(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Workout cancelled and discarded.",
        reply_markup=get_start_workout_kb(),
    )


@router.message(StateFilter(WorkoutStates.recording), F.text == BTN_FINISH_WORKOUT)
async def finish_workout(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.from_user:
        return

    data = await state.get_data()
    notes: list[str] = data.get("notes", [])

    if not notes:
        await message.answer(
            "You haven't sent any workout notes yet! Type your sets or press <b>CANCEL WORKOUT</b>.",
            reply_markup=get_recording_workout_kb(),
        )
        return

    await state.clear()

    raw_notes = "\n".join(notes)
    status_msg = await message.answer("⏳ Parsing and saving your workout...")

    try:
        existing_exercises = await service.get_all_exercises(session)
        parsed = await parse_workout_notes(raw_notes, existing_exercises)
    except RuntimeError:
        await state.set_state(WorkoutStates.recording)
        await state.update_data(notes=notes)
        await status_msg.edit_text(
            "❌ AI service is temporarily busy. Your notes are still kept: try pressing <b>✅ FINISH WORKOUT</b> again in a moment."
        )
        return

    if not parsed.is_valid_workout:
        try:
            await service.save_failed_workout(message.from_user.id, session)
        except SQLAlchemyError:
            await session.rollback()
            logger.exception("Failed to record failed workout attempt.")

        await status_msg.delete()
        await message.answer(
            f"❌ <b>Workout not recorded:</b> {parsed.rejection_reason}\n\n"
            "Your daily workout session has ended.",
            reply_markup=get_start_workout_kb(),
        )
        return

    try:
        _, display_map = await service.save_parsed_workout(
            user_id=message.from_user.id,
            parsed=parsed,
            session=session,
        )
    except SQLAlchemyError:
        await session.rollback()
        logger.exception("Failed to save parsed workout to DB.")
        await status_msg.delete()
        await message.answer(
            "⚠️ Database error while saving workout.",
            reply_markup=get_start_workout_kb(),
        )
        return

    receipt_text = _format_workout_receipt(parsed.sets, display_map)
    await status_msg.delete()
    await message.answer(
        receipt_text,
        reply_markup=get_start_workout_kb(),
    )


@router.message(
    StateFilter(WorkoutStates.recording),
    F.text,
    ~F.text.startswith("/"),
)
async def collect_workout_note(message: Message, state: FSMContext) -> None:
    if not message.text:
        return

    data = await state.get_data()
    notes: list[str] = data.get("notes", [])
    notes.append(message.text)
    await state.update_data(notes=notes)

    try:
        await message.react([ReactionTypeEmoji(emoji="✍️")])
    except TelegramBadRequest as exc:
        logger.debug(f"Could not add reaction to message {message.message_id}: {exc}")

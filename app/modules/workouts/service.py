from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import BotUser, Exercise, Workout, WorkoutSet
from app.modules.workouts.schemas import (
    ExistingExerciseInfo,
    ParsedWorkoutResponse,
)


async def can_start_workout(
    user_id: int, session: AsyncSession
) -> tuple[bool, str | None]:
    """
    Lazy daily check: allows unlimited workouts for admins,
    or at most 1 workout per UTC calendar day for regular users.
    """
    user = await session.get(BotUser, user_id)
    if not user:
        return False, "Please send /start first to register your profile."

    if user.is_admin:
        return True, None

    today_utc = datetime.now(UTC).date()
    stmt = (
        select(Workout.workout_id)
        .where(
            Workout.user_id == user_id,
            func.date(Workout.started_at) == today_utc,
        )
        .limit(1)
    )
    existing_id = await session.scalar(stmt)

    if existing_id is not None:
        return (
            False,
            "You have already logged a workout today! Come back tomorrow.",
        )

    return True, None


async def get_all_exercises(
    session: AsyncSession,
) -> list[ExistingExerciseInfo]:
    """Fetches the current exercise catalog from DB to feed into Gemini."""
    result = await session.scalars(select(Exercise))
    exercises = result.all()
    return [
        ExistingExerciseInfo(
            exercise_name=ex.exercise_name,
            display_name=ex.display_name,
            can_be_weightless=ex.can_be_weightless,
            category=ex.category,  # type: ignore[arg-type]
        )
        for ex in exercises
    ]


async def save_parsed_workout(
    user_id: int,
    parsed: ParsedWorkoutResponse,
    session: AsyncSession,
) -> tuple[Workout, dict[str, str]]:
    """
    Atomically inserts any newly discovered exercises, creates the Workout,
    and inserts all WorkoutSet records in chronological order.
    Returns (saved_workout, {exercise_name: display_name}).
    """
    # 1. Insert any newly discovered exercises (ignore if created concurrently)
    if parsed.new_exercises:
        new_rows = [
            {
                "exercise_name": ex.exercise_name,
                "display_name": ex.display_name,
                "can_be_weightless": ex.can_be_weightless,
                "category": ex.category,
            }
            for ex in parsed.new_exercises
        ]
        stmt = (
            pg_insert(Exercise)
            .values(new_rows)
            .on_conflict_do_nothing(index_elements=[Exercise.exercise_name])
        )
        await session.execute(stmt)
        await session.flush()

    # 2. Fetch display names for all exercises used in this workout
    used_slugs = {s.exercise_name for s in parsed.sets}
    ex_rows = await session.scalars(
        select(Exercise).where(Exercise.exercise_name.in_(used_slugs))
    )
    display_map = {ex.exercise_name: ex.display_name for ex in ex_rows.all()}

    # 3. Create Workout parent row
    workout = Workout(
        user_id=user_id,
        started_at=datetime.now(UTC),
        is_succeeded=True,
    )
    session.add(workout)
    await session.flush()  # Populates workout.workout_id before inserting sets

    # 4. Create WorkoutSet child rows
    for idx, s in enumerate(parsed.sets, start=1):
        session.add(
            WorkoutSet(
                workout_id=workout.workout_id,
                exercise_name=s.exercise_name,
                set_order=idx,
                weight=s.weight,
                reps=s.reps,
            )
        )

    await session.commit()
    return workout, display_map


async def save_failed_workout(user_id: int, session: AsyncSession) -> Workout:
    """Records a failed workout attempt so daily quota is consumed for non-admins."""
    workout = Workout(
        user_id=user_id,
        started_at=datetime.now(UTC),
        is_succeeded=False,
    )
    session.add(workout)
    await session.commit()
    return workout

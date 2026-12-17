from fastapi import APIRouter
from sqlalchemy import asc, func, select

from app.api.deps import CurrentUser, DbSession
from app.api.schemas import (
    ExerciseListItemOut,
    ExerciseProgressPointOut,
    GeneralStatsOut,
)
from app.database.models import Exercise, Workout, WorkoutSet

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/summary", response_model=GeneralStatsOut)
async def get_general_stats(
    user: CurrentUser,
    session: DbSession,
) -> GeneralStatsOut:
    total_workouts = (
        await session.scalar(
            select(func.count(Workout.workout_id)).where(
                Workout.user_id == user.user_id,
                Workout.is_succeeded.is_(True),
            )
        )
        or 0
    )

    set_stats = (
        await session.execute(
            select(
                func.count(WorkoutSet.set_id).label("total_sets"),
                func.coalesce(func.sum(WorkoutSet.reps), 0).label("total_reps"),
                func.coalesce(func.sum(WorkoutSet.weight * WorkoutSet.reps), 0.0).label(
                    "total_volume"
                ),
            )
            .join(Workout, Workout.workout_id == WorkoutSet.workout_id)
            .where(
                Workout.user_id == user.user_id,
                Workout.is_succeeded.is_(True),
            )
        )
    ).one()

    return GeneralStatsOut(
        total_workouts=total_workouts,
        total_sets=set_stats.total_sets,
        total_reps=int(set_stats.total_reps),
        total_volume_kg=round(float(set_stats.total_volume), 2),
    )


@router.get("/exercises", response_model=list[ExerciseListItemOut])
async def list_user_exercises(
    user: CurrentUser,
    session: DbSession,
) -> list[ExerciseListItemOut]:
    stmt = (
        select(
            Exercise.exercise_name,
            Exercise.display_name,
            Exercise.category,
            Exercise.can_be_weightless,
            func.count(WorkoutSet.set_id).label("total_sets"),
        )
        .join(WorkoutSet, WorkoutSet.exercise_name == Exercise.exercise_name)
        .join(Workout, Workout.workout_id == WorkoutSet.workout_id)
        .where(
            Workout.user_id == user.user_id,
            Workout.is_succeeded.is_(True),
        )
        .group_by(Exercise.exercise_name)
        .order_by(Exercise.display_name)
    )
    rows = (await session.execute(stmt)).all()
    return [
        ExerciseListItemOut(
            exercise_name=r.exercise_name,
            display_name=r.display_name,
            category=r.category,
            can_be_weightless=r.can_be_weightless,
            total_sets=r.total_sets,
        )
        for r in rows
    ]


@router.get(
    "/exercises/{exercise_name}",
    response_model=list[ExerciseProgressPointOut],
)
async def get_exercise_progress(
    exercise_name: str,
    user: CurrentUser,
    session: DbSession,
) -> list[ExerciseProgressPointOut]:
    stmt = (
        select(
            Workout.workout_id,
            Workout.started_at,
            func.max(WorkoutSet.weight).label("max_weight"),
            func.max(WorkoutSet.reps).label("best_reps"),
            func.coalesce(func.sum(WorkoutSet.weight * WorkoutSet.reps), 0.0).label(
                "total_volume"
            ),
            func.coalesce(func.sum(WorkoutSet.reps), 0).label("total_reps"),
        )
        .join(WorkoutSet, WorkoutSet.workout_id == Workout.workout_id)
        .where(
            Workout.user_id == user.user_id,
            Workout.is_succeeded.is_(True),
            WorkoutSet.exercise_name == exercise_name,
        )
        .group_by(Workout.workout_id)
        .order_by(asc(Workout.started_at))
    )
    rows = (await session.execute(stmt)).all()
    return [
        ExerciseProgressPointOut(
            workout_id=r.workout_id,
            date=r.started_at,
            max_weight=round(float(r.max_weight), 2),
            best_reps=int(r.best_reps),
            total_volume=round(float(r.total_volume), 2),
            total_reps=int(r.total_reps),
        )
        for r in rows
    ]

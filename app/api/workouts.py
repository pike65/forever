from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.api.schemas import (
    WorkoutDetailOut,
    WorkoutSetOut,
    WorkoutSummaryOut,
    WorkoutUpdateIn,
)
from app.database.models import Exercise, Workout, WorkoutSet

router = APIRouter(prefix="/workouts", tags=["workouts"])

_PERIOD_DELTAS = {
    "2w": timedelta(weeks=2),
    "1m": timedelta(days=30),
    "6m": timedelta(days=180),
    "1y": timedelta(days=365),
}


@router.get("", response_model=list[WorkoutSummaryOut])
async def list_workouts(
    user: CurrentUser,
    session: DbSession,
    period: Literal["2w", "1m", "6m", "1y", "all"] = "2w",
    sort: Literal["desc", "asc"] = "desc",
) -> list[WorkoutSummaryOut]:
    stmt = (
        select(
            Workout.workout_id,
            Workout.started_at,
            func.count(WorkoutSet.set_id).label("set_count"),
            func.count(func.distinct(WorkoutSet.exercise_name)).label("exercise_count"),
            func.coalesce(func.sum(WorkoutSet.weight * WorkoutSet.reps), 0.0).label(
                "total_volume"
            ),
        )
        .outerjoin(WorkoutSet, WorkoutSet.workout_id == Workout.workout_id)
        .where(
            Workout.user_id == user.user_id,
            Workout.is_succeeded.is_(True),
        )
        .group_by(Workout.workout_id)
    )

    if period in _PERIOD_DELTAS:
        cutoff = datetime.now(UTC) - _PERIOD_DELTAS[period]
        stmt = stmt.where(Workout.started_at >= cutoff)

    order_col = desc(Workout.started_at) if sort == "desc" else asc(Workout.started_at)
    stmt = stmt.order_by(order_col)

    rows = (await session.execute(stmt)).all()
    workout_ids = [r.workout_id for r in rows]

    exercises_by_workout: dict[int, list[str]] = defaultdict(list)
    categories_by_workout: dict[int, list[str]] = defaultdict(list)

    if workout_ids:
        meta_stmt = (
            select(
                WorkoutSet.workout_id,
                Exercise.display_name,
                Exercise.category,
            )
            .join(Exercise, Exercise.exercise_name == WorkoutSet.exercise_name)
            .where(WorkoutSet.workout_id.in_(workout_ids))
            .order_by(WorkoutSet.workout_id, asc(WorkoutSet.set_order))
        )
        for wid, display_name, category in (await session.execute(meta_stmt)).all():
            if display_name not in exercises_by_workout[wid]:
                exercises_by_workout[wid].append(display_name)
            if category and category not in categories_by_workout[wid]:
                categories_by_workout[wid].append(category)

    return [
        WorkoutSummaryOut(
            workout_id=r.workout_id,
            started_at=r.started_at,
            set_count=r.set_count,
            exercise_count=r.exercise_count,
            total_volume=round(float(r.total_volume), 2),
            exercises=exercises_by_workout[r.workout_id],
            categories=categories_by_workout[r.workout_id],
        )
        for r in rows
    ]


@router.get("/{workout_id}", response_model=WorkoutDetailOut)
async def get_workout_detail(
    workout_id: int,
    user: CurrentUser,
    session: DbSession,
) -> WorkoutDetailOut:
    stmt = (
        select(Workout)
        .options(selectinload(Workout.workout_sets).selectinload(WorkoutSet.exercise))
        .where(
            Workout.workout_id == workout_id,
            Workout.user_id == user.user_id,
            Workout.is_succeeded.is_(True),
        )
    )
    workout = await session.scalar(stmt)
    if not workout:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workout not found.",
        )

    return WorkoutDetailOut(
        workout_id=workout.workout_id,
        started_at=workout.started_at,
        sets=[
            WorkoutSetOut(
                set_id=s.set_id,
                exercise_name=s.exercise_name,
                display_name=s.exercise.display_name,
                category=s.exercise.category,
                set_order=s.set_order,
                weight=s.weight,
                reps=s.reps,
            )
            for s in workout.workout_sets
        ],
    )


@router.patch("/{workout_id}", response_model=WorkoutDetailOut)
async def update_workout(
    workout_id: int,
    payload: WorkoutUpdateIn,
    user: CurrentUser,
    session: DbSession,
) -> WorkoutDetailOut:
    stmt = (
        select(Workout)
        .options(selectinload(Workout.workout_sets))
        .where(
            Workout.workout_id == workout_id,
            Workout.user_id == user.user_id,
            Workout.is_succeeded.is_(True),
        )
    )
    workout = await session.scalar(stmt)
    if not workout:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workout not found.",
        )

    if not payload.sets:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A workout must have at least one set. Delete the workout instead.",
        )

    # Verify all referenced exercise slugs exist
    slugs = {s.exercise_name for s in payload.sets}
    existing = await session.scalars(
        select(Exercise).where(Exercise.exercise_name.in_(slugs))
    )
    ex_map = {ex.exercise_name: ex for ex in existing.all()}
    missing = slugs - ex_map.keys()
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown exercises: {', '.join(sorted(missing))}",
        )

    # Replace sets cleanly in one transaction
    workout.workout_sets.clear()
    await session.flush()

    for idx, s in enumerate(payload.sets, start=1):
        workout.workout_sets.append(
            WorkoutSet(
                workout_id=workout.workout_id,
                exercise_name=s.exercise_name,
                set_order=idx,
                weight=round(s.weight, 2),
                reps=s.reps,
            )
        )

    await session.commit()
    return await get_workout_detail(workout_id, user, session)


@router.delete("/{workout_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workout(
    workout_id: int,
    user: CurrentUser,
    session: DbSession,
) -> None:
    stmt = select(Workout).where(
        Workout.workout_id == workout_id,
        Workout.user_id == user.user_id,
    )
    workout = await session.scalar(stmt)
    if not workout:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workout not found.",
        )

    await session.delete(workout)
    await session.commit()

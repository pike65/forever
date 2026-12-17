import csv
import io

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from fpdf import FPDF
from sqlalchemy import asc, select

from app.api.deps import CurrentUser, DbSession
from app.database.models import Exercise, Workout, WorkoutSet

router = APIRouter(prefix="/export", tags=["export"])


async def _fetch_user_history(user_id: int, session: DbSession):
    stmt = (
        select(
            Workout.workout_id,
            Workout.started_at,
            Exercise.display_name,
            Exercise.category,
            WorkoutSet.set_order,
            WorkoutSet.weight,
            WorkoutSet.reps,
        )
        .join(WorkoutSet, WorkoutSet.workout_id == Workout.workout_id)
        .join(Exercise, Exercise.exercise_name == WorkoutSet.exercise_name)
        .where(
            Workout.user_id == user_id,
            Workout.is_succeeded.is_(True),
        )
        .order_by(asc(Workout.started_at), asc(WorkoutSet.set_order))
    )
    return (await session.execute(stmt)).all()


@router.get("/csv")
async def export_csv(user: CurrentUser, session: DbSession) -> StreamingResponse:
    rows = await _fetch_user_history(user.user_id, session)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "workout_id",
            "date_utc",
            "exercise",
            "category",
            "set_order",
            "weight_kg",
            "reps",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.workout_id,
                r.started_at.strftime("%Y-%m-%d %H:%M"),
                r.display_name,
                r.category,
                r.set_order,
                f"{r.weight:g}",
                r.reps,
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="4ever_workouts.csv"'},
    )


@router.get("/pdf")
async def export_pdf(user: CurrentUser, session: DbSession) -> StreamingResponse:
    rows = await _fetch_user_history(user.user_id, session)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "4ever Workout History", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    current_workout_id: int | None = None
    for r in rows:
        if r.workout_id != current_workout_id:
            current_workout_id = r.workout_id
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 12)
            date_str = r.started_at.strftime("%Y-%m-%d %H:%M UTC")
            pdf.cell(
                0,
                8,
                f"Workout #{r.workout_id} - {date_str}",
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_font("Helvetica", "", 10)

        w_str = "Bodyweight" if r.weight == 0 else f"{r.weight:g} kg"
        pdf.cell(
            0,
            6,
            f"  {r.set_order}. {r.display_name} ({r.category}): {w_str} x {r.reps}",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="4ever_workouts.pdf"'},
    )

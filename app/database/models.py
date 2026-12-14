from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ---------- base class ---------- #
class Base(DeclarativeBase):
    pass


# ---------- tables ---------- #
class BotUser(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    username: Mapped[str | None] = mapped_column(String(32), index=True)
    first_name: Mapped[str] = mapped_column(String(64))
    last_name: Mapped[str | None] = mapped_column(String(64))

    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @property
    def full_name(self) -> str:
        if self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name

    # Relationships
    workouts: Mapped[list[Workout]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Workout(Base):
    __tablename__ = "workouts"

    workout_id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    is_succeeded: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Relationships
    user: Mapped[BotUser] = relationship(back_populates="workouts")
    workout_sets: Mapped[list[WorkoutSet]] = relationship(
        back_populates="workout",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WorkoutSet.set_order",
    )


class WorkoutSet(Base):
    __tablename__ = "sets"

    set_id: Mapped[int] = mapped_column(primary_key=True)
    workout_id: Mapped[int] = mapped_column(
        ForeignKey("workouts.workout_id", ondelete="CASCADE"), index=True
    )
    exercise_name: Mapped[str] = mapped_column(
        ForeignKey("exercises.exercise_name", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    set_order: Mapped[int] = mapped_column(Integer)
    weight: Mapped[float] = mapped_column(Float)
    reps: Mapped[int] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint("weight >= 0", name="check_weight_non_negative"),
        CheckConstraint("reps > 0", name="check_rep_positive"),
        CheckConstraint("set_order > 0", name="check_set_order_positive"),
    )

    # Relationships
    workout: Mapped[Workout] = relationship(back_populates="workout_sets")
    exercise: Mapped[Exercise] = relationship(back_populates="workout_sets")


class Exercise(Base):
    __tablename__ = "exercises"

    exercise_name: Mapped[str] = mapped_column(String(200), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(300), unique=True)
    can_be_weightless: Mapped[bool] = mapped_column(Boolean, default=False)
    category: Mapped[str] = mapped_column(String(100))

    __table_args__ = (
        CheckConstraint(
            "category IN ('chest', 'back', 'shoulders', 'biceps', 'triceps', 'front_legs', 'back_legs', 'core')",
            name="check_exercise_category",
        ),
    )

    # Relationships
    workout_sets: Mapped[list[WorkoutSet]] = relationship(back_populates="exercise")

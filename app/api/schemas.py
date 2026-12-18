from datetime import datetime

from pydantic import BaseModel, Field


class WorkoutSummaryOut(BaseModel):
    workout_id: int
    started_at: datetime
    set_count: int
    exercise_count: int
    total_volume: float
    exercises: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)


class WorkoutSetOut(BaseModel):
    set_id: int
    exercise_name: str
    display_name: str
    category: str
    set_order: int
    weight: float
    reps: int


class WorkoutDetailOut(BaseModel):
    workout_id: int
    started_at: datetime
    sets: list[WorkoutSetOut]


class WorkoutSetUpdateIn(BaseModel):
    exercise_name: str
    weight: float = Field(ge=0)
    reps: int = Field(gt=0)


class WorkoutUpdateIn(BaseModel):
    sets: list[WorkoutSetUpdateIn]


class GeneralStatsOut(BaseModel):
    total_workouts: int
    total_sets: int
    total_reps: int
    total_volume_kg: float


class ExerciseListItemOut(BaseModel):
    exercise_name: str
    display_name: str
    category: str
    can_be_weightless: bool
    total_sets: int


class ExerciseProgressPointOut(BaseModel):
    workout_id: int
    date: datetime
    max_weight: float
    best_reps: int
    total_volume: float
    total_reps: int

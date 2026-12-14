from typing import Literal

from pydantic import BaseModel, Field

ExerciseCategory = Literal[
    "chest",
    "back",
    "shoulders",
    "biceps",
    "triceps",
    "front_legs",
    "back_legs",
    "core",
]


class ExistingExerciseInfo(BaseModel):
    """Lightweight representation of an exercise already in the DB, passed to the AI."""

    exercise_name: str
    display_name: str
    can_be_weightless: bool
    category: ExerciseCategory


class NewExerciseSchema(BaseModel):
    """Schema for a brand-new exercise discovered by the AI that isn't in the DB yet."""

    exercise_name: str = Field(
        description="Canonical snake_case slug using only lowercase letters, numbers, and underscores, e.g. 'incline_dumbbell_press'."
    )
    display_name: str = Field(
        description="Clean human-readable title in Title Case, e.g. 'Incline Dumbbell Press'."
    )
    can_be_weightless: bool = Field(
        description="True if the exercise can be performed with bodyweight alone (weight = 0), False if external weight is required."
    )
    category: ExerciseCategory = Field(
        description="Primary muscle group targeted by this exercise."
    )


class ParsedSetSchema(BaseModel):
    """A single set extracted from the user's raw gym notes."""

    exercise_name: str = Field(
        description="Canonical snake_case exercise_name matching either the provided catalog or an entry in new_exercises."
    )
    weight: float = Field(
        description="Weight in kg (>= 0). Use 0 for bodyweight/weightless sets. Convert lbs to kg (1 lb = 0.4536 kg) if user wrote lbs."
    )
    reps: int = Field(
        description="Number of repetitions completed (positive integer > 0)."
    )


class ParsedWorkoutResponse(BaseModel):
    """Top-level structured output returned by Gemini."""

    is_valid_workout: bool = Field(
        description="True if the notes contain at least one valid exercise set; False if gibberish, casual chat, or no workout data."
    )
    rejection_reason: str | None = Field(
        default=None,
        description="Short, helpful explanation for the user if is_valid_workout is False. Null if valid.",
    )
    new_exercises: list[NewExerciseSchema] = Field(
        default_factory=list,
        description="Only exercises referenced in 'sets' that do NOT already exist in the provided catalog.",
    )
    sets: list[ParsedSetSchema] = Field(
        default_factory=list,
        description="Chronological list of every valid set performed.",
    )

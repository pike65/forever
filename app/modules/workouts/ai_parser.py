import json
import re

from google import genai
from google.genai import types
from loguru import logger

from app.core.config import settings
from app.modules.workouts.schemas import (
    ExistingExerciseInfo,
    NewExerciseSchema,
    ParsedWorkoutResponse,
)

# Single reusable async client
_client = genai.Client(
    api_key=settings.GEMINI_API_KEY,
    http_options=types.HttpOptions(api_version="v1beta"),
)

SYSTEM_PROMPT = """
You are an expert strength-training data parser for a gym tracking app.
Your job is to convert raw, messy gym notes (in any language, including English or Russian) into structured JSON workout sets.

### RULES:
1. **Valid vs. Invalid Input:**
   - If the notes contain at least one recognizable exercise with repetitions (and weight if applicable), set `is_valid_workout = true`.
   - If the notes are pure gibberish, casual conversation, questions, or contain NO exercise/rep data, set `is_valid_workout = false`, leave `sets` and `new_exercises` empty, and provide a brief `rejection_reason`.
   - Ignore non-workout remarks mixed into valid notes (e.g., "felt tired today", "rested 2 mins").

2. **Expanding Sets:**
   - Expand shorthand notation into individual chronological set objects.
   - Example: "bench 80kg 3x10" -> 3 separate items with exercise_name="barbell_bench_press", weight=80, reps=10.
   - Example: "squat 100x8, 110x6, 110x5" -> 3 items: (100, 8), (110, 6), (110, 5).
   - If weight is not mentioned for a bodyweight exercise (e.g., "pullups 12, 10, 8"), set `weight = 0`.
   - If the user specifies pounds (lbs), convert to kilograms (`lbs * 0.453592`, rounded to 1 decimal place). Assume kilograms by default.

3. **Exercise Catalog Matching (CRITICAL):**
   - You will be given `EXISTING_EXERCISES` currently stored in the database.
   - ALWAYS prefer matching to an existing `exercise_name` if the user's note refers to the same movement (accounting for typos, abbreviations, or translations like "жим лежа" -> "barbell_bench_press").
   - ONLY if an exercise is genuinely NOT in `EXISTING_EXERCISES`, invent a clean canonical `snake_case` `exercise_name` (e.g., `cable_woodchopper`), add its metadata to `new_exercises`, and use that exact `exercise_name` in `sets`.
   - Never put an exercise in `new_exercises` if its `exercise_name` already exists in `EXISTING_EXERCISES`.
   - Every `exercise_name` used in `sets` MUST exist in either `EXISTING_EXERCISES` or `new_exercises`.
"""


def _sanitize_slug(slug: str) -> str:
    """Enforces lowercase snake_case with only [a-z0-9_]."""
    cleaned = re.sub(r"[^a-z0-9_]+", "_", slug.strip().lower())
    return cleaned.strip("_")


async def parse_workout_notes(
    raw_notes: str,
    existing_exercises: list[ExistingExerciseInfo],
) -> ParsedWorkoutResponse:
    """
    Sends raw workout notes + current DB exercise catalog to Gemini
    and returns a validated ParsedWorkoutResponse.
    """
    if not raw_notes or not raw_notes.strip():
        return ParsedWorkoutResponse(
            is_valid_workout=False,
            rejection_reason="No workout notes were provided.",
        )

    catalog_payload = [ex.model_dump() for ex in existing_exercises]
    user_prompt = (
        f"EXISTING_EXERCISES:\n{json.dumps(catalog_payload, ensure_ascii=False)}\n\n"
        f"USER_WORKOUT_NOTES:\n{raw_notes.strip()}"
    )

    try:
        response = await _client.aio.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=ParsedWorkoutResponse,
                temperature=0.1,
            ),
        )
    except Exception as exc:
        logger.exception("Gemini API call failed during workout parsing.")
        raise RuntimeError("Failed to contact AI parser service.") from exc

    if not response.text:
        logger.warning("AI returned an empty response.")
        return ParsedWorkoutResponse(
            is_valid_workout=False,
            rejection_reason="AI could not interpret the workout notes. Please try again.",
        )

    parsed = ParsedWorkoutResponse.model_validate_json(response.text)

    if not parsed.is_valid_workout:
        return parsed

    # Constraint guard
    existing_map = {ex.exercise_name: ex for ex in existing_exercises}
    valid_new_exercises: dict[str, NewExerciseSchema] = {}

    for new_ex in parsed.new_exercises:
        slug = _sanitize_slug(new_ex.exercise_name)
        if not slug or slug in existing_map:
            continue
        new_ex.exercise_name = slug
        valid_new_exercises[slug] = new_ex

    clean_sets = []
    for s in parsed.sets:
        slug = _sanitize_slug(s.exercise_name)
        if s.reps <= 0 or s.weight < 0:
            continue
        if slug not in existing_map and slug not in valid_new_exercises:
            logger.warning(f"Dropping set with unknown exercise slug: {slug}")
            continue
        s.exercise_name = slug
        s.weight = round(s.weight, 2)
        clean_sets.append(s)

    if not clean_sets:
        return ParsedWorkoutResponse(
            is_valid_workout=False,
            rejection_reason="No valid sets with reps were found in your notes.",
        )

    return ParsedWorkoutResponse(
        is_valid_workout=True,
        rejection_reason=None,
        new_exercises=list(valid_new_exercises.values()),
        sets=clean_sets,
    )

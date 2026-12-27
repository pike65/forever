import json
import re

from google import genai
from google.genai import types
from google.genai.errors import APIError
from loguru import logger

from app.core.config import settings
from app.modules.workouts.schemas import (
    ExistingExerciseInfo,
    NewExerciseSchema,
    ParsedWorkoutResponse,
)

_client = genai.Client(
    api_key=settings.GEMINI_API_KEY,
    http_options=types.HttpOptions(api_version="v1beta"),
)

SYSTEM_PROMPT = """
You are an expert strength-training data parser for a gym tracking app.
Convert raw, messy gym notes (in any language, e.g., English or Russian) into structured JSON workout sets.

### RULES:
1. **Partial Extraction & Valid vs. Invalid Input:**
   - Extract EVERY valid set that specifies an exercise and repetition count.
   - If the notes contain a mix of valid sets and incomplete/invalid fragments (e.g., "pull ups 10 20 10" followed by "bench press 20kg" with no reps), KEEP all valid sets ("pull ups") and SILENTLY IGNORE the incomplete fragment ("bench press 20kg").
   - Set `is_valid_workout = true` as long as at least ONE valid set can be extracted.
   - Set `is_valid_workout = false` ONLY if ZERO valid sets exist in the entire input (e.g., pure gibberish, chat, or no reps mentioned anywhere).

2. **Weightless / Bodyweight Exercises (CRITICAL):**
   - Bodyweight exercises (such as pull-ups, push-ups, dips, chin-ups, crunches, planks/leg raises, or any exercise in EXISTING_EXERCISES with `can_be_weightless: true`) DO NOT require a weight.
   - When numbers follow a bodyweight exercise without units (e.g., "pull ups 10 20 10" or "pushups 15, 12, 10"), treat those numbers as REPS with `weight = 0`. Never reject bodyweight exercises for missing weight.

3. **Expanding Sets & Units:**
   - Expand shorthand into individual chronological set objects.
   - "bench 80kg 3x8" -> 3 sets of weight=80, reps=8.
   - "bench 20kg 10, 30kg 10" -> 2 sets: (20, 10) and (30, 10).
   - Convert lbs to kg (`lbs * 0.453592`, rounded to 1 decimal place). Default unit is kg.

4. **Canonical Exercise Naming & Catalog Matching (CRITICAL):**
   - First, check `EXISTING_EXERCISES`. ALWAYS reuse an existing `exercise_name` if the user's note refers to the same movement (accounting for typos, abbreviations, descriptions, or translations).
   - If the exercise is NOT in `EXISTING_EXERCISES`, translate/normalize the user's description, slang, or foreign term into the **standard, official English fitness/gym terminology** (e.g., standard names used in apps like Hevy/Strong/ExRx), NEVER a literal word-for-word translation.
     - Examples of canonical mapping:
       - "тяга верхнего блока" / "верхний блок" / "block pulldown" -> `lat_pulldown` ("Lat Pulldown")
       - "тяга нижнего блока" / "горизонтальная тяга" -> `seated_cable_row` ("Seated Cable Row")
       - "французский жим" -> `skull_crushers` ("Skull Crushers")
       - "армейский жим" -> `overhead_press` ("Barbell Overhead Press")
       - "разгибания на блоке на трицепс" -> `tricep_cable_pushdown` ("Tricep Cable Pushdown")
   - Use clean `snake_case` for `exercise_name` and Title Case for `display_name`.
   
5. LANGUAGE & NAMING RULES (MANDATORY):
- Accept user workout notes written in ANY language (English, Russian, Kazakh, slang, abbreviations, typos).
- ALWAYS translate and return ALL text fields strictly in English (ASCII only):
  - `exercise_name`: lowercase English snake_case slug (e.g., "barbell_bench_press", "pull_ups", "push_ups"). Never use Cyrillic or non-ASCII characters.
  - `display_name`: standard English Title Case name (e.g., "Barbell Bench Press", "Pull Ups", "Push Ups").
  - `category`: one standard English muscle group (e.g., "Chest", "Back", "Legs", "Shoulders", "Arms", "Core", "Full Body", "Cardio").
"""


def _sanitize_slug(slug: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]+", "_", slug.strip().lower())
    return cleaned.strip("_")


async def parse_workout_notes(
    raw_notes: str,
    existing_exercises: list[ExistingExerciseInfo],
) -> ParsedWorkoutResponse:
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
            model=settings.GEMINI_AI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=ParsedWorkoutResponse,
                temperature=0.1,
            ),
        )
    except APIError as exc:
        logger.warning(f"Gemini API error ({exc.code}): {exc.message}")
        raise RuntimeError("AI service temporarily unavailable.") from exc

    if not response.text:
        logger.warning("Gemini returned an empty response.")
        return ParsedWorkoutResponse(
            is_valid_workout=False,
            rejection_reason="Could not interpret the workout notes.",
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

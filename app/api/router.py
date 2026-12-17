from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.api.export import router as export_router
from app.api.stats import router as stats_router
from app.api.workouts import router as workouts_router

api_router = APIRouter(prefix="/api")
api_router.include_router(workouts_router)
api_router.include_router(stats_router)
api_router.include_router(export_router)


@api_router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/me")
async def get_me(user: CurrentUser) -> dict:
    return {
        "user_id": user.user_id,
        "username": user.username,
        "first_name": user.first_name,
        "is_admin": user.is_admin,
    }

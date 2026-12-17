from fastapi import APIRouter

from app.api.deps import CurrentUser

api_router = APIRouter(prefix="/api")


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

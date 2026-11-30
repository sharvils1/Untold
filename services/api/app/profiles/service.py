from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.profiles import repository
from app.profiles.interests import INTERESTS
from app.profiles.schemas import InterestOut, ProfileOut, ProfileUpdate


def get_my_profile(database: Database, user: AuthUser) -> ProfileOut:
    """The caller's own profile; the id comes only from the verified token."""
    with database.session(user) as conn:
        profile = repository.get_profile(conn, user.user_id)
    if profile is None:
        raise ApiError("not_found", "Profile not found", 404)
    return profile


def save_my_profile(database: Database, user: AuthUser, update: ProfileUpdate) -> ProfileOut:
    with database.session(user) as conn:
        profile = repository.update_profile(conn, user.user_id, update)
    if profile is None:
        raise ApiError("not_found", "Profile not found", 404)
    return profile


def interest_catalog() -> list[InterestOut]:
    return [InterestOut(id=i, label=label) for i, label in INTERESTS]

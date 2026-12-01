"""Account deletion (not identity erase).

Order matters and every step is safe to repeat:
1. delete the user's private storage objects (stop here if storage fails: nothing is deleted),
2. erase the identity rows (so nothing is left half-deleted if step 3 fails),
3. delete the Supabase Auth user. Every table references `auth.users` with `on delete cascade`,
   so the profile, source submissions, reconciliation, identity, cards, avatars, public profile,
   handle and every social row (connections, blocks, notices, Circles the user owns and their
   memberships) go with it.
4. clear the storage tombstones. Anything that remains is removed by `app.imagegen.maintenance`.

Retained after deletion: nothing that identifies the user. The `media_tombstones` rows (a storage
path that begins with the old user id, no content) stay only until the object is confirmed gone.
"""

import logging

from app.account.admin import AuthAdmin, AuthAdminError
from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.identity import service as identity
from app.imagegen import service as imagegen
from app.imagegen.dependency import AIContext
from app.imagegen.maintenance import MAINTENANCE_USER

log = logging.getLogger("app.account")
PHRASE = "DELETE MY ACCOUNT"


def delete_account(
    database: Database,
    user: AuthUser,
    ai: AIContext,
    admin: AuthAdmin | None,
    confirm: bool,
    phrase: str,
) -> None:
    if not confirm or phrase.strip() != PHRASE:
        raise ApiError(
            "confirmation_required",
            f"Type {PHRASE} and confirm to delete your account.",
            422,
        )
    if admin is None:
        raise ApiError(
            "account_deletion_unavailable",
            "Account deletion is not available right now. Nothing was deleted.",
            503,
        )
    paths = imagegen.purge_storage(user, ai)  # may stop here with 502; nothing deleted yet
    identity.erase(database, user, True)
    try:
        admin.delete_user(user.user_id)  # already gone is fine
    except AuthAdminError:
        log.error("account deletion failed at auth step")
        raise ApiError(
            "account_deletion_failed",
            "Your account could not be deleted. Your data was erased; try again.",
            502,
        ) from None
    imagegen.confirm_deleted(database, MAINTENANCE_USER, paths)
    log.info("account deleted")

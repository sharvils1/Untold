import uuid
from datetime import UTC, datetime

from app.auth.verifier import AuthUser
from app.db.pool import Database
from app.errors import ApiError
from app.extraction import repository
from app.extraction.prompt import PROMPT_VERSION, PromptContext, build_prompt
from app.extraction.providers import ADAPTERS, ProviderId, get_adapter
from app.extraction.schemas import PromptIncludes, PromptOut, ProviderOut
from app.identity.schema import schema_version
from app.profiles import service as profiles
from app.profiles.interests import INTEREST_LABELS


def list_providers() -> list[ProviderOut]:
    return [ProviderOut(id=a.id.value, label=a.label, summary=a.summary) for a in ADAPTERS]


def issue_prompt(database: Database, user: AuthUser, provider: ProviderId) -> PromptOut:
    """Personalised prompt for the caller. Requires a completed onboarding so that the prompt is
    built from the user's own saved profile and nothing else."""
    profile = profiles.get_my_profile(database, user)
    if profile.onboarded_at is None or not profile.display_name:
        raise ApiError("onboarding_required", "Finish onboarding before summoning.", 409)
    adapter = get_adapter(provider)
    labels = [INTEREST_LABELS[i] for i in profile.interests if i in INTEREST_LABELS]
    extraction_id = str(uuid.uuid4())
    issued_at = datetime.now(UTC).replace(microsecond=0)
    with database.session(user) as conn:
        repository.record_issued(
            conn, user.user_id, uuid.UUID(extraction_id), adapter.id.value, PROMPT_VERSION
        )
    text = build_prompt(
        adapter,
        PromptContext(profile.display_name, profile.introduction, labels),
        extraction_id,
        issued_at,
    )
    return PromptOut(
        provider=adapter.id.value,
        provider_label=adapter.label,
        extraction_id=extraction_id,
        schema_version=schema_version(),
        prompt_version=PROMPT_VERSION,
        issued_at=issued_at,
        prompt=text,
        includes=PromptIncludes(
            display_name=True,
            introduction=profile.introduction is not None,
            interests=labels,
        ),
    )

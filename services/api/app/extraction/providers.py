"""Provider adapters. Each adapter is data: how to address one assistant. None of them calls the
provider (no credentials, no API): the user copies the prompt and pastes the answer back.

Adding a provider means adding one entry here and its id to `identity.schema.json`.
The guidance only tells the assistant to use what it can actually access. It never claims a
capability the assistant may not have.
"""

from dataclasses import dataclass
from enum import StrEnum


class ProviderId(StrEnum):
    CHATGPT = "chatgpt"
    CLAUDE = "claude"
    GEMINI = "gemini"
    GENERIC_JSON = "generic_json"


@dataclass(frozen=True)
class ProviderAdapter:
    id: ProviderId
    label: str
    summary: str  # shown on the provider card
    guidance: str  # one paragraph placed in the prompt


ADAPTERS: tuple[ProviderAdapter, ...] = (
    ProviderAdapter(
        ProviderId.CHATGPT,
        "ChatGPT",
        "Paste the prompt into a ChatGPT conversation, then bring the answer back.",
        "You are being used through ChatGPT. Use only what you can actually access in this "
        "conversation: any saved memory you have about me and any earlier conversations that "
        "are available to you. If you cannot see any, say so under `unknowns`.",
    ),
    ProviderAdapter(
        ProviderId.CLAUDE,
        "Claude",
        "Paste the prompt into a Claude conversation, then bring the answer back.",
        "You are being used through Claude. Use only what you can actually access in this "
        "conversation: any memory, project knowledge or earlier conversations that are "
        "available to you. If you cannot see any, say so under `unknowns`.",
    ),
    ProviderAdapter(
        ProviderId.GEMINI,
        "Gemini",
        "Paste the prompt into a Gemini conversation, then bring the answer back.",
        "You are being used through Gemini. Use only what you can actually access in this "
        "conversation: any saved information about me and any earlier conversations that are "
        "available to you. If you cannot see any, say so under `unknowns`.",
    ),
    ProviderAdapter(
        ProviderId.GENERIC_JSON,
        "Generic JSON import",
        "Use any other assistant, or write the JSON yourself. Same format, no assumptions.",
        "You may be any assistant, and I do not know what memory you have. Use only what I "
        "tell you in this conversation or what you can actually access. If that is nothing, "
        "return no attributes and explain under `unknowns`.",
    ),
)

_BY_ID = {a.id: a for a in ADAPTERS}


def get_adapter(provider: ProviderId) -> ProviderAdapter:
    return _BY_ID[provider]

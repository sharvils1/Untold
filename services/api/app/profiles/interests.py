"""Catalog of initial interests offered at onboarding.

Deliberately neutral: nothing here may point at a sensitive category (health, sexuality, religion,
politics, ethnicity, immigration status, precise location; see privacy rule 7).
The database stores only the ids and checks their shape; this module is the allowlist.
"""

INTERESTS: tuple[tuple[str, str], ...] = (
    ("music", "Music"),
    ("film", "Film and TV"),
    ("books", "Books"),
    ("writing", "Writing"),
    ("art", "Art"),
    ("photography", "Photography"),
    ("design", "Design"),
    ("fashion", "Fashion"),
    ("games", "Games"),
    ("technology", "Technology"),
    ("science", "Science"),
    ("history", "History"),
    ("travel", "Travel"),
    ("food", "Food and cooking"),
    ("fitness", "Fitness"),
    ("outdoors", "The outdoors"),
    ("nature", "Nature"),
    ("animals", "Animals"),
    ("crafts", "Making and crafts"),
    ("podcasts", "Podcasts"),
    ("learning", "Learning new things"),
    ("entrepreneurship", "Building things"),
    ("humour", "Humour"),
    ("mythology", "Myth and folklore"),
)

INTEREST_IDS = frozenset(i for i, _ in INTERESTS)
INTEREST_LABELS = dict(INTERESTS)
MAX_INTERESTS = 12

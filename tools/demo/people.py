"""The fictional UNTOLD demo world, as data. Every person, statement, Circle and relationship here
is FICTIONAL, written for the demo. No real person, no real conversation, no AI output.

`seed.py` turns this into real accounts through the public API. The web app's `DEMO_HANDLES`
(apps/web/src/lib/demo.ts) must equal the handles below; a test checks it.

Statement tuple: (category, label, value, public). Each person has at least one private statement
that must never reach a public page.
Avatar: the choices used if the seed is run with --avatar (featured people) or --avatar-all.
`presentation` is how the generated figure looks, chosen by us for variety. It says nothing about a
real person. Without an avatar a person shows the app's monogram, which does not claim to be AI art.
Art: palette and motif of the person's first card, applied through the normal card edit API.
"""

DEMO_DOMAIN = "demo.untold.example"
NOTE = "Demo account. A fictional person written for the UNTOLD demo."


def _p(key, name, handle, intro, interests, statements, avatar, art, featured=False):
    return {
        "key": key,
        "email": f"{key}@{DEMO_DOMAIN}",
        "name": name,
        "handle": handle,
        "intro": f"{NOTE} {intro}",
        "interests": interests,
        "statements": statements,
        "avatar": avatar,
        "art": art,
        "featured": featured,
    }


def _av(archetype, palette, motif, mood, presentation, age="no_preference"):
    return {
        "archetype": archetype,
        "palette": palette,
        "motif": motif,
        "mood": mood,
        "gender_presentation": presentation,
        "apparent_age": age,
    }


# ---- the three original demo people (unchanged content) --------------------------------------
ORIGINAL = [
    _p(
        "mira",
        "Mira Vale",
        "mira_vale",
        "Keeps a lantern by the window and a list of unfinished maps.",
        ["mythology", "writing", "books"],
        [
            (
                "interest",
                "Folklore",
                "Collects local ghost stories and the reasons people told them.",
                True,
            ),
            (
                "interest",
                "Hand-drawn maps",
                "Draws maps of places that only exist in stories.",
                True,
            ),
            (
                "goal",
                "Finish a novel",
                "Wants to finish a first novel about a lighthouse keeper.",
                True,
            ),
            ("personality_trait", "Night thinker", "Thinks best on long walks after dark.", True),
            (
                "custom",
                "Private worry",
                "A note that stays private and never reaches the public page.",
                False,
            ),
        ],
        {"archetype": "keeper", "palette": "ink", "motif": "lantern", "mood": "calm"},
        None,
        featured=True,
    ),
    _p(
        "oren",
        "Oren Hale",
        "oren_hale",
        "Builds small instruments and listens to rooms.",
        ["music", "crafts", "art"],
        [
            ("interest", "Field recording", "Records the sound of empty buildings at dawn.", True),
            ("interest", "Hand-drawn maps", "Sketches sound maps of the places he records.", True),
            ("goal", "Build a tiny organ", "Wants to build a pocket-sized pipe organ.", True),
            (
                "personality_trait",
                "Patient listener",
                "Waits for the quiet part before speaking.",
                True,
            ),
        ],
        None,
        None,
    ),
    _p(
        "juniper",
        "Juniper Ash",
        "juniper_ash",
        "Gardens at night and reads old almanacs.",
        ["nature", "mythology", "books"],
        [
            (
                "interest",
                "Folklore",
                "Reads almanacs for the weather lore and the superstitions.",
                True,
            ),
            (
                "interest",
                "Moon gardening",
                "Plants by the phases of the moon, mostly for the ritual.",
                True,
            ),
            (
                "personality_trait",
                "Collector of small rituals",
                "Keeps a notebook of daily rituals from strangers.",
                True,
            ),
        ],
        None,
        None,
    ),
]

# ---- the judge account -----------------------------------------------------------------------
JUDGE = _p(
    "judge",
    "Mirror Guest",
    "mirror_guest",
    "Stepped in front of the mirror to see what it keeps. Everything here can be edited.",
    ["technology", "design", "learning"],
    # The journey (tools/demo/judge_replies.py) adds the rest through the real import, review and
    # reconcile flow. Only this one authored statement is written directly.
    [
        (
            "custom",
            "Why I am here",
            "Curious how much of me an assistant can describe, and how much I would change.",
            True,
        ),
    ],
    _av("seer", "violet", "mirror", "luminous", "androgynous", "30s"),
    ("violet", "mirror"),
    featured=True,
)

# ---- new community ---------------------------------------------------------------------------
COMMUNITY = [
    _p(
        "thea",
        "Thea Marlowe",
        "thea_marlowe",
        "Restores old signal lamps and reads tide tables for pleasure.",
        ["history", "outdoors", "writing"],
        [
            ("interest", "Lighthouses", "Visits lighthouses and reads their keepers' logs.", True),
            ("interest", "Folklore", "Likes the sea stories sailors told each other.", True),
            (
                "goal",
                "Finish a novel",
                "Is writing a novel about a lamp that never goes out.",
                True,
            ),
            (
                "creative_expression",
                "Tide tables",
                "Copies tide tables out by hand as a calming habit.",
                True,
            ),
            ("custom", "Private draft", "Early chapters she is not ready to show.", False),
        ],
        _av("keeper", "tide", "lantern", "wistful", "feminine", "40s"),
        ("tide", "lantern"),
        featured=True,
    ),
    _p(
        "ezra",
        "Ezra Quill",
        "ezra_quill",
        "Sets type by hand and prints small books nobody asked for.",
        ["crafts", "design", "books"],
        [
            ("interest", "Letterpress", "Prints small pamphlets on an old tabletop press.", True),
            ("interest", "Hand-drawn maps", "Prints maps of imaginary towns as broadsides.", True),
            ("strength", "Careful hands", "Notices when a margin is a hair too narrow.", True),
            (
                "value",
                "Slow craft",
                "Would rather make ten good things than a hundred fast ones.",
                True,
            ),
            ("custom", "Private ledger", "What the press actually costs him.", False),
        ],
        _av("maker", "bone", "keyhole", "solemn", "masculine", "30s"),
        ("bone", "keyhole"),
        featured=True,
    ),
    _p(
        "sable",
        "Sable Ito",
        "sable_ito",
        "Makes ambient music from recordings of stairwells and radiators.",
        ["music", "technology", "art"],
        [
            (
                "interest",
                "Field recording",
                "Records the hum of buildings after closing time.",
                True,
            ),
            ("interest", "Modular synthesis", "Patches slow, drifting sounds with cables.", True),
            (
                "goal",
                "Build a tiny organ",
                "Dreams of a pocket instrument made from found pipes.",
                True,
            ),
            (
                "communication_style",
                "Few words",
                "Answers with a short sentence and a long pause.",
                True,
            ),
            ("custom", "Private demo", "A track she has never played for anyone.", False),
        ],
        _av("alchemist", "ember", "candle", "calm", "androgynous", "20s"),
        ("ember", "candle"),
        featured=True,
    ),
    _p(
        "cassius",
        "Cassius Reed",
        "cassius_reed",
        "Designs tabletop games about small, strange places.",
        ["games", "design", "humour"],
        [
            ("interest", "Tabletop games", "Prototypes games with index cards and dice.", True),
            ("interest", "Hand-drawn maps", "Draws the board before the rules exist.", True),
            (
                "personality_trait",
                "Playful skeptic",
                "Tests every rule by trying to break it.",
                True,
            ),
            ("goal", "Publish a game", "Wants one game with his name on the box.", True),
            ("custom", "Private rulebook", "A rule set he keeps rewriting.", False),
        ],
        _av("trickster", "rust", "door", "playful", "masculine", "20s"),
        ("rust", "door"),
    ),
    _p(
        "lena",
        "Lena Okoro",
        "lena_okoro",
        "Draws plants at night, when the studio is quiet.",
        ["nature", "art", "science"],
        [
            ("interest", "Botanical drawing", "Draws leaves and seed heads in ink.", True),
            ("interest", "Moon gardening", "Notes how plants behave across the lunar month.", True),
            ("strength", "Patient observation", "Will watch one stem for an hour.", True),
            (
                "goal",
                "Illustrate a field guide",
                "Wants to illustrate a guide to night-blooming plants.",
                True,
            ),
            ("custom", "Private sketchbook", "Drawings she keeps to herself.", False),
        ],
        _av("seer", "verdigris", "moon", "luminous", "feminine", "30s"),
        ("verdigris", "moon"),
    ),
    _p(
        "wren",
        "Wren Alder",
        "wren_alder",
        "Counts birds before work and stars after it.",
        ["animals", "science", "outdoors"],
        [
            ("interest", "Night sky", "Logs what is overhead on clear evenings.", True),
            (
                "interest",
                "Birdwatching",
                "Keeps a list of every bird seen from the same bench.",
                True,
            ),
            ("personality_trait", "Night thinker", "Thinks best outside, after dark.", True),
            (
                "goal",
                "Map the constellations",
                "Wants to learn the sky well enough to teach it.",
                True,
            ),
            ("custom", "Private list", "A running list of what they have not yet seen.", False),
        ],
        _av("wanderer", "moonlit", "compass", "calm", "androgynous", "30s"),
        ("moonlit", "compass"),
    ),
    _p(
        "dario",
        "Dario Vance",
        "dario_vance",
        "Bakes at three in the morning and talks to the dough.",
        ["food", "crafts", "podcasts"],
        [
            (
                "interest",
                "Night baking",
                "Bakes bread in the small hours when the street is empty.",
                True,
            ),
            ("interest", "Folklore", "Collects the rituals around bread and salt.", True),
            ("personality_trait", "Night thinker", "Has his best ideas while kneading.", True),
            ("value", "Feeding people", "Believes a loaf is a good way to say hello.", True),
            ("custom", "Private recipe", "A starter he has never shared.", False),
        ],
        _av("alchemist", "rust", "candle", "playful", "masculine", "40s"),
        ("rust", "candle"),
    ),
    _p(
        "imogen",
        "Imogen Frost",
        "imogen_frost",
        "Restores old film reels and watches them in silence.",
        ["film", "history", "photography"],
        [
            ("interest", "Silent film", "Watches silent films without music first.", True),
            ("interest", "Folklore", "Looks for old stories hidden in early cinema.", True),
            ("strength", "Close looking", "Notices what is at the edge of the frame.", True),
            (
                "goal",
                "Restore a lost reel",
                "Hopes to bring one lost short back to a screen.",
                True,
            ),
            ("custom", "Private cut", "A film she edited and never showed.", False),
        ],
        _av("seer", "bone", "mirror", "solemn", "feminine", "50plus"),
        ("bone", "mirror"),
    ),
    _p(
        "kit",
        "Kit Navarro",
        "kit_navarro",
        "Sketches cities from rooftops and keeps the maps in a tube.",
        ["travel", "art", "design"],
        [
            (
                "interest",
                "Hand-drawn maps",
                "Draws neighbourhoods from memory, then checks them.",
                True,
            ),
            (
                "interest",
                "Urban sketching",
                "Sketches buildings on location, fast and imperfect.",
                True,
            ),
            ("personality_trait", "Night thinker", "Walks the city late to see it empty.", True),
            ("goal", "Draw a city atlas", "Wants a whole atlas drawn by hand.", True),
            ("custom", "Private route", "A walk they do not share.", False),
        ],
        _av("cartographer", "ink", "compass", "playful", "no_preference", "30s"),
        ("ink", "compass"),
    ),
    _p(
        "rowan",
        "Rowan Pike",
        "rowan_pike",
        "Builds fiddles from reclaimed wood and plays them badly, happily.",
        ["music", "crafts", "mythology"],
        [
            ("interest", "Luthiery", "Builds string instruments from reclaimed wood.", True),
            ("interest", "Folklore", "Learns old tunes and the stories behind them.", True),
            (
                "interest",
                "Field recording",
                "Records each instrument in the room it was built in.",
                True,
            ),
            ("communication_style", "Warm and rambling", "Tells a story the long way round.", True),
            ("custom", "Private tune", "A tune written for one person.", False),
        ],
        _av("storyteller", "ember", "thread", "wistful", "androgynous", "40s"),
        ("ember", "thread"),
    ),
    _p(
        "ines",
        "Ines Calloway",
        "ines_calloway",
        "Produces a small late-night radio show about ordinary rituals.",
        ["podcasts", "writing", "learning"],
        [
            (
                "interest",
                "Radio",
                "Produces a late-night show with five listeners and a loyal one.",
                True,
            ),
            ("interest", "Folklore", "Records people describing small family rituals.", True),
            ("strength", "Asking questions", "Gets strangers to tell the real version.", True),
            ("goal", "Finish a novel", "Is slowly turning interviews into a novel.", True),
            ("custom", "Private tapes", "Interviews she promised not to air.", False),
        ],
        _av("storyteller", "violet", "door", "calm", "feminine", "30s"),
        ("violet", "door"),
    ),
    _p(
        "tobias",
        "Tobias Hart",
        "tobias_hart",
        "Repairs clocks and tells you why they were built wrong.",
        ["technology", "crafts", "entrepreneurship"],
        [
            ("interest", "Clockwork", "Repairs mechanical clocks and music boxes.", True),
            ("interest", "Hand-drawn maps", "Draws exploded diagrams of what he repairs.", True),
            ("strength", "Patience with small parts", "Will spend an evening on one spring.", True),
            ("goal", "Open a workshop", "Wants a bench in a window and a bell on the door.", True),
            ("custom", "Private ledger", "What he is owed by customers.", False),
        ],
        _av("maker", "rust", "keyhole", "solemn", "masculine", "50plus"),
        ("rust", "keyhole"),
    ),
    _p(
        "margot",
        "Margot Sun",
        "margot_sun",
        "Turns thrifted coats into costumes for local plays.",
        ["fashion", "crafts", "humour"],
        [
            ("interest", "Costume making", "Rebuilds thrifted clothes into stage costumes.", True),
            ("interest", "Folklore", "Dresses characters from old village stories.", True),
            (
                "personality_trait",
                "Playful perfectionist",
                "Jokes constantly and hems perfectly.",
                True,
            ),
            (
                "creative_expression",
                "Found fabric",
                "Starts every design from one odd scrap.",
                True,
            ),
            ("custom", "Private sketch", "A costume she designed for herself.", False),
        ],
        _av("trickster", "violet", "thread", "playful", "feminine", "20s"),
        ("violet", "thread"),
    ),
    _p(
        "nico",
        "Nico Sandoval",
        "nico_sandoval",
        "Photographs the sky from hilltops and tells nobody where.",
        ["photography", "outdoors", "travel"],
        [
            ("interest", "Night sky", "Photographs star trails from quiet hilltops.", True),
            ("interest", "Hand-drawn maps", "Marks viewpoints on a paper map, never an app.", True),
            (
                "personality_trait",
                "Quiet explorer",
                "Prefers a long walk to a long conversation.",
                True,
            ),
            ("goal", "Photograph a comet", "Wants one clear photograph of a comet.", True),
            ("custom", "Private spots", "The places he keeps to himself.", False),
        ],
        _av("wanderer", "moonlit", "moon", "calm", "no_preference", "30s"),
        ("moonlit", "moon"),
    ),
]

PEOPLE = [*ORIGINAL, *COMMUNITY]  # the judge is handled separately
ALL_PEOPLE = [*PEOPLE, JUDGE]
KEYS = {p["key"]: p for p in ALL_PEOPLE}

# ---- Circles: (owner key, name, description, visibility, members, pending, ...) ----------------
# `members` join (a private Circle needs the owner to approve, which the seed does for them).
# `pending` ask to join and are left waiting, so a few requests exist to answer.
CIRCLES = [
    {
        "owner": "mira",
        "name": "Lantern Readers",
        "description": "A demo Circle for people who read and tell stories after dark.",
        "visibility": "public",
        "members": ["oren", "juniper", "thea", "ines", "imogen", "rowan", "judge"],
        "pending": [],
    },
    {
        "owner": "kit",
        "name": "Night Cartographers",
        "description": "Demo Circle. People who draw maps of real and imaginary places.",
        "visibility": "public",
        "members": ["mira", "nico", "wren", "thea", "oren", "tobias"],
        "pending": [],
    },
    {
        "owner": "ezra",
        "name": "The Quiet Workshop",
        "description": "Demo Circle. Makers who prefer slow, careful work.",
        "visibility": "public",
        "members": ["tobias", "margot", "rowan", "dario", "cassius"],
        "pending": [],
    },
    {
        "owner": "dario",
        "name": "Late Table",
        "description": "Demo Circle. A table for people who are awake when others sleep.",
        "visibility": "public",
        "members": ["lena", "margot", "imogen", "cassius", "juniper", "wren"],
        "pending": [],
    },
    {
        "owner": "sable",
        "name": "Sound After Dark",
        "description": "Demo Circle, invitation by request. Listening, recording, quiet rooms.",
        "visibility": "private",
        "members": ["oren", "rowan", "ines"],
        "pending": ["cassius", "judge"],
    },
    {
        "owner": "judge",
        "name": "The Lamplit Study",
        "description": "Demo Circle, by request. The guest's own corner of the mirror.",
        "visibility": "private",
        "members": ["mira", "juniper", "kit"],
        "pending": ["wren", "nico"],
    },
]

# ---- follows: (follower, followee) -------------------------------------------------------------
FOLLOWS = [
    ("oren", "mira"),
    ("juniper", "mira"),
    ("mira", "oren"),
    ("thea", "mira"),
    ("thea", "kit"),
    ("ezra", "tobias"),
    ("ezra", "rowan"),
    ("tobias", "ezra"),
    ("sable", "oren"),
    ("sable", "rowan"),
    ("oren", "sable"),
    ("rowan", "sable"),
    ("cassius", "ezra"),
    ("lena", "juniper"),
    ("lena", "wren"),
    ("wren", "nico"),
    ("nico", "wren"),
    ("nico", "kit"),
    ("kit", "nico"),
    ("dario", "margot"),
    ("margot", "dario"),
    ("imogen", "ines"),
    ("ines", "imogen"),
    ("ines", "mira"),
    ("juniper", "lena"),
    ("margot", "ezra"),
    # the judge follows and is followed (these create the judge's notifications)
    ("judge", "mira"),
    ("judge", "kit"),
    ("judge", "sable"),
    ("judge", "rowan"),
    ("judge", "ezra"),
    ("mira", "judge"),
    ("oren", "judge"),
    ("thea", "judge"),
    ("kit", "judge"),
    ("sable", "judge"),
    ("ines", "judge"),
]

# ---- connections: (requester, target, outcome) ------------------------------------------------
# outcome "accepted": the target accepts. "pending": left waiting for the target to answer.
CONNECTIONS = [
    ("oren", "mira", "accepted"),
    ("juniper", "mira", "pending"),
    ("thea", "mira", "accepted"),
    ("kit", "nico", "accepted"),
    ("ezra", "tobias", "accepted"),
    ("sable", "rowan", "accepted"),
    ("dario", "margot", "accepted"),
    ("lena", "wren", "accepted"),
    ("imogen", "ines", "accepted"),
    ("cassius", "sable", "pending"),
    ("lena", "mira", "pending"),
    # the judge's own
    ("judge", "mira", "accepted"),
    ("thea", "judge", "accepted"),
    ("kit", "judge", "pending"),
    ("wren", "judge", "pending"),
]

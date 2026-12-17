"""Structured domain knowledge, document catalog, and official WA WWC contacts."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from config import settings

WWC_UNIT_CONTACTS = {
    "unit_name": "Working with Children (WWC) Screening Unit, Department of Communities (WA)",
    "phone": "1800 883 979",
    "email": "checkquery@communities.wa.gov.au",
    "postal_address": "PO Box 8553, Perth BC, WA 6849",
    "hours": "9:30 am to 3:30 pm AWST, Monday to Friday",
    "tis_national": "131 450 (Translating and Interpreting Service)",
    "national_relay_service": {
        "tty_voice": "133 677",
        "speak_and_listen": "1300 555 727",
        "sms_relay": "0423 677 767",
    },
    "resources_url": settings.source_url,
    "disclaimer": (
        "This assistant provides general information based on Western Australia's "
        "Working with Children Check resources under the Working with Children (Screening) Act 2004. "
        "It is not legal advice. For specific individual circumstances, contact the WWC Screening Unit "
        "on 1800 883 979 or seek independent legal advice."
    ),
}

# The 18 statutory categories of child-related work in WA (Working with Children (Screening) Act 2004)
CHILD_RELATED_WORK_CATEGORIES = [
    {
        "number": 1,
        "code": "CAT01",
        "name": "A childcare service",
        "keywords": ["childcare", "daycare", "early learning", "creche", "osHC", "after school care", "before school care", "family day care"],
    },
    {
        "number": 2,
        "code": "CAT02",
        "name": "A community kindergarten",
        "keywords": ["kindergarten", "kindy", "preschool", "community kindergarten"],
    },
    {
        "number": 3,
        "code": "CAT03",
        "name": "An educational institution for children",
        "keywords": ["school", "teacher", "education", "primary school", "high school", "college", "tafe", "canteen", "library", "p&c", "classroom"],
    },
    {
        "number": 4,
        "code": "CAT04",
        "name": "A coaching or private tuition service",
        "keywords": ["coach", "coaching", "tutor", "tuition", "music lesson", "swimming lesson", "martial arts", "dance teacher", "private lessons", "driving instructor"],
    },
    {
        "number": 5,
        "code": "CAT05",
        "name": "An arrangement for the accommodation or care of children",
        "keywords": ["accommodation", "homestay", "boarding", "host family", "exchange student", "residential care"],
    },
    {
        "number": 6,
        "code": "CAT06",
        "name": "A placement arrangement or secure care arrangement",
        "keywords": ["foster", "placement", "secure care", "out of home care", "adoption"],
    },
    {
        "number": 7,
        "code": "CAT07",
        "name": "The performance by an officer of a function given under the Children and Community Services Act 2004",
        "keywords": ["officer", "department of communities", "child protection", "statutory officer"],
    },
    {
        "number": 8,
        "code": "CAT08",
        "name": "A detention centre",
        "keywords": ["detention", "youth justice", "juvenile", "banksia hill"],
    },
    {
        "number": 9,
        "code": "CAT09",
        "name": "A community child health service",
        "keywords": ["child health", "community health", "nurse", "paediatric", "immunisation", "maternal"],
    },
    {
        "number": 10,
        "code": "CAT10",
        "name": "A counselling or other support service",
        "keywords": ["counselling", "counselor", "psychologist", "therapist", "youth worker", "support service", "mentoring", "social worker"],
    },
    {
        "number": 11,
        "code": "CAT11",
        "name": "A religious organisation",
        "keywords": ["church", "mosque", "temple", "synagogue", "religious", "sunday school", "pastor", "youth group", "ministry", "faith"],
    },
    {
        "number": 12,
        "code": "CAT12",
        "name": "A club, association, or movement",
        "keywords": ["club", "sport", "football", "soccer", "netball", "cricket", "basketball", "scouts", "guides", "association", "surf lifesaving", "athletics", "swimming club"],
    },
    {
        "number": 13,
        "code": "CAT13",
        "name": "A ward of a public or private hospital",
        "keywords": ["hospital", "ward", "paediatric ward", "maternity", "clinic", "medical"],
    },
    {
        "number": 14,
        "code": "CAT14",
        "name": "A babysitting or child-minding service",
        "keywords": ["babysitting", "babysitter", "nanny", "au pair", "child minding", "gym creche"],
    },
    {
        "number": 15,
        "code": "CAT15",
        "name": "An overnight camp",
        "keywords": ["overnight camp", "school camp", "camp", "sleepover", "retreat", "excursion overnight"],
    },
    {
        "number": 16,
        "code": "CAT16",
        "name": "A transport service specifically for children",
        "keywords": ["school bus", "transport", "bus driver", "shuttle", "children transport", "walking school bus"],
    },
    {
        "number": 17,
        "code": "CAT17",
        "name": "A school crossing service",
        "keywords": ["school crossing", "traffic warden", "crosswalk", "lollipop person"],
    },
    {
        "number": 18,
        "code": "CAT18",
        "name": "A children's entertainment or party service",
        "keywords": ["party", "entertainment", "face painting", "clown", "magician", "bouncy castle", "kids party", "balloon"],
    },
]


@lru_cache(maxsize=1)
def load_catalog() -> list[dict]:
    path = Path(settings.catalog_path)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def find_catalog_entries(query: str, limit: int = 5) -> list[dict]:
    """Search the full 62-document WA WWC catalog by code, title, or section."""
    catalog = load_catalog()
    if not catalog:
        return []

    q = query.strip().lower()
    if not q:
        return catalog[:limit]

    compact_q = re.sub(r"\s+", "", q)
    tokens = [t for t in re.split(r"[^a-z0-9]+", q) if len(t) > 1]

    scored: list[tuple[int, dict]] = []
    for entry in catalog:
        code = (entry.get("code") or "").lower()
        title = entry.get("title", "").lower()
        section = entry.get("section", "").lower()
        score = 0

        if code and (code == compact_q or code in compact_q or compact_q in code):
            score += 100
        if q in title:
            score += 50
        if q in section:
            score += 20
        for tok in tokens:
            if tok == code:
                score += 60
            elif tok in title:
                score += 12
            elif tok in section:
                score += 5

        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["title"]))
    return [entry for _, entry in scored[:limit]]


def match_categories(role_description: str) -> list[dict]:
    """Return matching WA child-related work categories for a role description."""
    text = role_description.lower()
    matches: list[tuple[int, dict]] = []
    for cat in CHILD_RELATED_WORK_CATEGORIES:
        hits = sum(1 for kw in cat["keywords"] if kw.lower() in text)
        if hits > 0:
            matches.append((hits, cat))
    matches.sort(key=lambda pair: (-pair[0], pair[1]["number"]))
    return [cat for _, cat in matches[:3]]

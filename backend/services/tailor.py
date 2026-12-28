import asyncio
import json
import unicodedata
from typing import Any, Optional

from schemas.ai_schemas.tailor import (
    RawRequirement,
    RawRequirements,
    RawSuggestion,
    RawTailorOutput,
    RequirementSchema,
    SuggestionSchema,
    TailorOutputSchema,
)
from schemas.profile_schemas import ProfileSchema
from services.llm import LLMError, complete_json
from utils.logger import get_logger

logger = get_logger()

REQUIREMENTS_PROMPT = """
You list what a job ad asks for and check it against a resume.
You get RESUME (JSON) and JOB (text).

Return strict JSON: {"requirements": [ { "term", "covered", "evidence" } ]}
- The job's 5 to 10 most important asks, most important first.
- term: only the name of the skill, tool, practice or degree, 1 to 3 words, no verbs or filler.
  Good: "C/C++", "ESP32", "RTOS", "Git", "mentoring", "RAG", "Electronics degree".
  Bad: "Experience with C/C++", "Familiarity with Git", "Strong communication skills".
- covered: true only if RESUME clearly shows it.
- evidence: the RESUME words that show it, copied exactly. "" when not covered.
"""

SYSTEM_PROMPT = """
You tailor a resume to a job description.
You get RESUME (JSON with ids) and JOB (text). Suggest rewrites that make the resume a better match.

Return strict JSON: {"suggestions": [ { "section", "item_id", "field", "index", "original", "suggested", "reason" } ]}
- section "summary": item_id null, field "summary_text", index null.
- section "experience": item_id from RESUME, field "description" (index null) or "achievements" (index = position of ONE bullet).
- section "project": item_id from RESUME, field "description" (index null) or "highlights" (index = position of ONE bullet).
- original: the exact current text you are rewriting, copied word for word from RESUME.
- suggested is always one string. One bullet per suggestion.
- reason: one short sentence naming the job requirement it targets.

Hard rules:
- Never add a skill, tool, practice, number or result the RESUME does not already state. Only reword and reorder.
- Use the job's wording only for things the resume already shows.
- At most 8 suggestions, best first. Skip text that already matches well.
"""


def _resume_for_prompt(profile: ProfileSchema) -> dict[str, Any]:
    return {
        "summary": profile.summary.summary_text if profile.summary else None,
        "experiences": [
            {
                "id": str(e.id),
                "job_title": e.job_title,
                "company_name": e.company_name,
                "description": e.description,
                "achievements": e.achievements or [],
                "technologies_used": e.technologies_used or [],
            }
            for e in profile.experiences
        ],
        "projects": [
            {
                "id": str(p.id),
                "project_name": p.project_name,
                "description": p.description,
                "highlights": p.highlights or [],
            }
            for p in profile.projects
        ],
        "skills": [s for group in profile.technical_skills for s in group.skills],
    }


def _resume_json(profile: ProfileSchema) -> str:
    # ensure_ascii off, or "Zürich" in the resume reads as "Z\u00fcrich"
    return json.dumps(_resume_for_prompt(profile), ensure_ascii=False)


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()).lower() == " ".join(b.split()).lower()


def _bullet_index(bullets: list[str], s: RawSuggestion) -> Optional[int]:
    """Which bullet the rewrite is for, judged by the text it quotes.

    The model's index is often off by one, and trusting it overwrote the wrong bullet.
    """
    hits = [i for i, b in enumerate(bullets) if _same(b, s.original)]
    if s.index in hits:
        return s.index
    return hits[0] if len(hits) == 1 else None


def _locate(
    profile: ProfileSchema, s: RawSuggestion
) -> Optional[tuple[Optional[int], str, str]]:
    """(bullet index, current text, text the claim must already be backed by).

    A bullet may only use what its own job or project says, so RAG on one job
    cannot be pinned onto another without a warning.
    """
    if s.section == "summary":
        if s.field != "summary_text" or s.item_id or not profile.summary:
            return None
        return None, profile.summary.summary_text, _resume_json(profile)
    items: list[Any] = (
        profile.experiences if s.section == "experience" else profile.projects
    )
    list_field = "achievements" if s.section == "experience" else "highlights"
    if s.field not in ("description", list_field):
        return None
    item = next((i for i in items if str(i.id) == s.item_id), None)
    if item is None:
        return None
    own = item.model_dump_json()
    if s.field == "description":
        if s.index is not None or item.description is None:
            return None
        return None, item.description, own
    bullets = getattr(item, s.field) or []
    index = _bullet_index(bullets, s)
    if index is None:
        return None
    return index, bullets[index], own


# the model writes U+2011 and friends, which would split "retrieval-augmented";
# compact json has no space between items, so a quote ends a word
_DASHES = str.maketrans(
    {**dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2212", "-"), '"': " "}
)
# punctuation around a word, never inside it: keeps "C++", "Node.js", "CI/CD", "40%"
_EDGES = ".,;:!?()[]{}\"'‘’“”"
# claims shorter than 3 letters that still name a tool
_SHORT = {"Go", "C#"}


def _is_claim(word: str) -> bool:
    if any(c.isdigit() for c in word):
        return True  # numbers and names like EC2, S3, p95
    if word in _SHORT or (word.isupper() and len(word) >= 2):
        return True  # AI, ML, QA
    return len(word) >= 3 and word[0].isalpha()


def _split(token: str) -> list[str]:
    """The token, plus acronyms inside compounds: CI/CD gives CI and CD."""
    word = token.strip(_EDGES).removesuffix("'s").removesuffix("’s")
    parts = word.replace("/", " ").replace("-", " ").split()
    if len(parts) < 2:
        return [word]
    return [word] + [p for p in parts if p.isupper() or p in _SHORT]


def _words(text: str) -> list[str]:
    # NFKC turns PDF ligatures back into letters: "ﬁrst" reads as "first"
    text = unicodedata.normalize("NFKC", text).translate(_DASHES)
    return [w for token in text.split() for w in _split(token) if _is_claim(w)]


def _norm(word: str) -> str:
    # "APIs" and "API" are the same claim
    w = word.lower()
    return w[:-1] if w.endswith("s") and len(w) > 3 else w


def _terms(text: str) -> set[str]:
    return {_norm(w) for w in _words(text)}


def _names(text: str) -> set[str]:
    """Words capitalised mid-sentence, the job's tools: Kafka, LangGraph, JTAG."""
    names: set[str] = set()
    start = True
    for token in unicodedata.normalize("NFKC", text).translate(_DASHES).split():
        if not start and any(c.isupper() for c in token):
            names.update(_norm(w) for w in _split(token))
        start = token.endswith((".", "!", "?", ":"))
    return names


def added_terms(
    suggested: str,
    resume_text: str,
    job_description: str,
    asks: set[str] | None = None,
) -> list[str]:
    """Job skills and numbers the rewrite adds that the resume never states.

    asks: words of the job's listed requirements. Plain ad words like "passionate"
    are not in it, so they never count. None means the list failed: count every
    job word, noisy but nothing fake slips through.
    """
    new = _terms(suggested) - _terms(resume_text)
    numbers = {t for t in new if any(c.isdigit() for c in t)}
    claims = _terms(job_description)
    if asks is not None:
        claims &= asks | _names(job_description)
    flagged = (new & claims) | numbers
    # show the word as the user will read it, not its normalized form
    shown: dict[str, str] = {}
    for w in _words(suggested):
        shown.setdefault(_norm(w), w.lower())
    return sorted(shown[t] for t in flagged)


def requirements(
    raw: list[RawRequirement], resume_text: str
) -> list[RequirementSchema]:
    """Covered when the resume has the term's own words, or the model's evidence.

    The model's yes alone is not trusted: its evidence must really be in the resume.
    """
    resume = _terms(resume_text)
    out = []
    for r in raw:
        named = _terms(r.term) <= resume
        shown = _terms(r.evidence)
        covered = named or (r.covered and bool(shown) and shown <= resume)
        out.append(RequirementSchema(term=r.term, covered=covered))
    return out


async def tailor(profile: ProfileSchema, job_description: str) -> TailorOutputSchema:
    resume_text = _resume_json(profile)
    user_content = f"RESUME:\n{resume_text}\n\nJOB:\n{job_description}"
    # low effort: listing asks is easy, and keeps this call to ~2s and ~25% extra cost
    raw, listed = await asyncio.gather(
        complete_json("tailor", SYSTEM_PROMPT, user_content, RawTailorOutput),
        complete_json(
            "requirements",
            REQUIREMENTS_PROMPT,
            user_content,
            RawRequirements,
            reasoning_effort="low",
        ),
        return_exceptions=True,
    )
    if isinstance(raw, BaseException):
        raise raw
    reqs: list[RequirementSchema] = []
    asks: set[str] | None = None
    if isinstance(listed, RawRequirements):
        reqs = requirements(listed.requirements, resume_text)
        asks = _terms(" ".join(r.term for r in reqs))
    elif isinstance(listed, LLMError):
        logger.warning("Requirements failed", extra={"error": str(listed)})
    else:
        raise listed
    out: list[SuggestionSchema] = []
    for s in raw.suggestions:
        found = _locate(profile, s)
        if found is None or s.suggested.strip() == found[1].strip():
            continue
        index, original, backing = found
        out.append(
            SuggestionSchema(
                section=s.section,
                item_id=s.item_id,  # type: ignore[arg-type]
                field=s.field,
                index=index,
                original=original,
                suggested=s.suggested,
                reason=s.reason,
                added_terms=added_terms(s.suggested, backing, job_description, asks),
            )
        )
    return TailorOutputSchema(requirements=reqs, suggestions=out)

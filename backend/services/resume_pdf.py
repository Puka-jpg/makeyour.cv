import asyncio
import json
import re
import sys
import tempfile
from collections.abc import Awaitable, Callable
from datetime import date
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import phonenumbers
from pydantic import EmailStr, HttpUrl, TypeAdapter, ValidationError

from schemas.profile_schemas import ProfileSchema
from utils.logger import get_logger

logger = get_logger()

THEMES = ["classic", "engineeringresumes", "sb2nov", "moderncv", "engineeringclassic"]
RENDER_TIMEOUT_SECONDS = 20
# typst is cpu heavy, cap parallel renders per worker
_render_slots = asyncio.Semaphore(2)
# the rendercv cli calls pypi on every run to check for updates, switch that off
_RENDERCV_CMD = [
    sys.executable,
    "-c",
    "import sys, rendercv.cli.app as a;"
    " a.warn_if_new_version_is_available = lambda: None;"
    " a.app(sys.argv[1:])",
]
_WORD_JOINER = "\u2060"
_email = TypeAdapter(EmailStr)
_url = TypeAdapter(HttpUrl)


class RenderError(Exception):
    """RenderCV rejected the resume or timed out."""


def _neutral(value: Any) -> Any:
    """RenderCV passes `#cmd(...)` and `$$math$$` to Typst raw, which can run code
    like #read(). A word joiner breaks both patterns and prints as nothing.
    It also keeps `List<String>` from being dropped as html and `[x](url)`
    from becoming a live link the user never typed as one."""
    if isinstance(value, str):
        value = re.sub(r"#(?=[A-Za-z])", "#" + _WORD_JOINER, value)
        value = value.replace("<", "<" + _WORD_JOINER)
        # "](" is an inline link, "][" and "]:" are reference links
        value = re.sub(r"\](?=[(\[:])", "]" + _WORD_JOINER, value)
        return value.replace("$$", "$" + _WORD_JOINER + "$")
    if isinstance(value, list):
        return [_neutral(v) for v in value]
    if isinstance(value, dict):
        # keys too: custom section titles become section headings
        return {_neutral(k): _neutral(v) for k, v in value.items()}
    return value


def _month(d: Optional[date]) -> Optional[str]:
    return d.strftime("%Y-%m") if d else None


def _dates(start: Optional[date], end: Optional[date], current: bool) -> dict[str, str]:
    # rendercv refuses the whole resume on an end before the start or a
    # future start that runs to present, so those print as one date
    if not start:
        return {"date": f"{end:%Y-%m}"} if end else {}
    if end and not current and end >= start:
        return {"start_date": f"{start:%Y-%m}", "end_date": f"{end:%Y-%m}"}
    if (current or not end) and start <= date.today():
        return {"start_date": f"{start:%Y-%m}", "end_date": "present"}
    return {"date": f"{start:%Y-%m}"}


def _username(url: Optional[str], host: str) -> Optional[str]:
    if not url:
        return None
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if host not in parsed.netloc:
        return None
    parts = [p for p in parsed.path.split("/") if p and p != "in"]
    return parts[0] if parts else None


def _valid_phone(phone: Optional[str]) -> Optional[str]:
    # rendercv refuses the whole resume on an invalid phone, drop it instead
    if not phone:
        return None
    try:
        parsed = phonenumbers.parse(phone, None)
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def _valid_email(email: Optional[str]) -> Optional[str]:
    if not email:
        return None
    try:
        return str(_email.validate_python(email))
    except ValidationError:
        return None


def _valid_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    candidate = url if "://" in url else f"https://{url}"
    try:
        return str(_url.validate_python(candidate))
    except ValidationError:
        return None


def _compact(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v not in (None, "", [])}


def build_document(
    profile: ProfileSchema, full_name: str, theme: str
) -> dict[str, Any]:
    p = profile.personal_info
    social = []
    if p:
        for network, url, host in (
            ("LinkedIn", p.linkedin_url, "linkedin.com"),
            ("GitHub", p.github_url, "github.com"),
        ):
            if name := _username(url, host):
                social.append({"network": network, "username": name})

    sections: dict[str, list[Any]] = {}
    if profile.summary and profile.summary.summary_text:
        sections["summary"] = [profile.summary.summary_text]
    sections["experience"] = [
        _compact(
            {
                "company": e.company_name,
                "position": e.job_title,
                "location": e.location,
                "summary": e.description,
                "highlights": e.achievements or [],
                **_dates(e.start_date, e.end_date, bool(e.is_current)),
            }
        )
        for e in profile.experiences
        if e.is_active
    ]
    sections["education"] = [
        _compact(
            {
                "institution": ed.institution_name,
                "area": ed.field_of_study or ed.degree,
                "degree": ed.degree if ed.field_of_study else None,
                "location": ed.location,
                "highlights": [f"Grade: {ed.grade}"] if ed.grade else [],
                **_dates(ed.start_date, ed.end_date, bool(ed.is_current)),
            }
        )
        for ed in profile.education
        if ed.is_active
    ]
    sections["projects"] = [
        _compact(
            {
                "name": pr.project_name,
                "summary": pr.description,
                "highlights": pr.highlights or [],
                **_dates(pr.start_date, pr.end_date, False),
            }
        )
        for pr in profile.projects
        if pr.is_active
    ]
    sections["skills"] = [
        {"label": s.category, "details": ", ".join(s.skills)}
        for s in profile.technical_skills
        if s.is_active and s.skills
    ]
    sections["certifications"] = [
        _compact(
            {
                "name": c.certification_name,
                "summary": c.issuing_organization,
                "date": _month(c.issue_date),
            }
        )
        for c in profile.certifications
        if c.is_active
    ]
    sections["publications"] = [
        _compact(
            {
                "name": pub.title,
                "summary": ", ".join(
                    x for x in (pub.authors, pub.publication_venue) if x
                ),
                "date": _month(pub.publication_date),
            }
        )
        for pub in profile.publications
        if pub.is_active
    ]
    for cs in profile.custom_sections:
        if not (cs.is_active and cs.content):
            continue
        # a custom "Experience" must not replace the real one, and two
        # sections with one title must both print; word joiners print as nothing
        key = cs.section_title
        taken = {k.lower() for k in sections}
        while key.lower() in taken:
            key += _WORD_JOINER
        sections[key] = [cs.content]

    cv = _compact(
        {
            "name": (p.full_name if p else None) or full_name,
            "headline": p.professional_title if p else None,
            "location": p.location if p else None,
            "email": _valid_email(p.email) if p else None,
            "phone": _valid_phone(p.phone) if p else None,
            "website": _valid_url(p.website_url) if p else None,
            "social_networks": social,
            "sections": {k: v for k, v in sections.items() if v},
        }
    )
    # rendercv defaults to national format, which drops the country code
    design = {
        "theme": theme,
        "header": {"connections": {"phone_number_format": "international"}},
        # the "last updated" note dates the resume to the day it was downloaded
        "page": {"show_top_note": False},
    }
    return {"cv": _neutral(cv), "design": design}


class ClientGoneError(Exception):
    pass


async def render_pdf(
    document: dict[str, Any],
    client_gone: Callable[[], Awaitable[bool]] | None = None,
) -> bytes:
    # fresh dir per render: typst can only read files under it, and there are none to leak
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "cv.yaml"
        pdf = Path(tmp) / "cv.pdf"
        # json is valid yaml; escaped emoji come back as surrogates typst cannot write
        src.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
        async with _render_slots:
            # a render costs seconds of cpu; skip ones whose page already moved on
            if client_gone and await client_gone():
                raise ClientGoneError
            proc = await asyncio.create_subprocess_exec(
                *_RENDERCV_CMD,
                "render",
                str(src),
                "-nomd",
                "-nohtml",
                "-nopng",
                "--typst-path",
                str(Path(tmp) / "cv.typ"),
                "--pdf-path",
                str(pdf),
                cwd=tmp,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            try:
                out, _ = await asyncio.wait_for(
                    proc.communicate(), RENDER_TIMEOUT_SECONDS
                )
            except TimeoutError:
                proc.kill()
                raise RenderError("render timed out")
        if not pdf.exists():
            tail = out.decode(errors="replace")[-800:]
            logger.error("RenderCV failed", extra={"output": tail})
            raise RenderError("render failed")
        return pdf.read_bytes()

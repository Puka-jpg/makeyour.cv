from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfWriter

import routes.cv_parser_routes.cv_parser as cv_route
from schemas.ai_schemas.parsed_cv import ParsedCV, ParsedExperience
from services.llm import LLMError


def _pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(100, 100)
    buf = BytesIO()
    w.write(buf)
    return buf.getvalue()


def _upload(client: TestClient, auth, content: bytes):
    files = {"file": ("cv.pdf", content, "application/pdf")}
    return client.post("/api/cv_parser/upload_cv/", headers=auth, files=files)


def test_rejects_non_pdf_bytes_even_with_pdf_type(client: TestClient, auth):
    assert _upload(client, auth, b"hello").status_code == 400
    assert client.get("/api/ai/usage", headers=auth).json()["used"] == 0


def test_rejects_oversize(client: TestClient, auth):
    res = _upload(client, auth, b"%PDF-" + b"0" * (6 * 1024 * 1024))
    assert res.status_code == 413
    assert "5MB" in res.json()["detail"]


def test_reupload_replaces_instead_of_duplicating(
    client: TestClient, auth, monkeypatch
):
    async def fake_parse(_: bytes) -> ParsedCV:
        return ParsedCV(
            experiences=[
                ParsedExperience(
                    job_title="Dev", company_name="A", start_date="2024-02"
                )
            ],
            skills=["Python"],
        )

    monkeypatch.setattr(cv_route, "parse_cv", fake_parse)
    assert _upload(client, auth, _pdf()).status_code == 200
    assert _upload(client, auth, _pdf()).status_code == 200
    profile = client.get("/api/profile", headers=auth).json()
    assert len(profile["experiences"]) == 1
    assert profile["experiences"][0]["start_date"] == "2024-02-01"
    assert len(profile["technical_skills"]) == 1
    assert client.get("/api/ai/usage", headers=auth).json()["used"] == 2


def test_ai_failure_refunds_quota_and_hides_details(
    client: TestClient, auth, monkeypatch
):
    async def broken(_: bytes) -> ParsedCV:
        raise LLMError("provider error: secret internals")

    monkeypatch.setattr(cv_route, "parse_cv", broken)
    res = _upload(client, auth, _pdf())
    assert res.status_code == 502
    assert "secret" not in res.text
    assert client.get("/api/ai/usage", headers=auth).json()["used"] == 0


class _FakeAI:
    """Stands in for the OpenAI client, answers every call with `content`."""

    def __init__(self, content: str):
        msg = type("M", (), {"content": content})
        choice = type("C", (), {"message": msg})
        response = type("R", (), {"choices": [choice]})

        async def create(**_):
            return response

        completions = type("X", (), {"create": staticmethod(create)})
        self.chat = type("Chat", (), {"completions": completions})

    def __call__(self, **_):
        return self


def test_empty_ai_answer_keeps_the_resume_and_refunds(
    client: TestClient, auth, monkeypatch
):
    import services.llm as llm

    job = {"job_title": "Dev", "company_name": "Keep", "start_date": "2023-01-01"}
    assert client.post("/api/experiences/", headers=auth, json=job).status_code == 201
    monkeypatch.setattr(llm, "AsyncOpenAI", _FakeAI('{"resume": {}}'))
    import services.cv_parser as parser

    monkeypatch.setattr(parser, "extract_pdf", lambda _: "some cv text")
    res = _upload(client, auth, _pdf())
    assert res.status_code == 502
    profile = client.get("/api/profile", headers=auth).json()
    assert [e["company_name"] for e in profile["experiences"]] == ["Keep"]
    assert client.get("/api/ai/usage", headers=auth).json()["used"] == 0


def test_overlong_parsed_fields_are_cut_to_fit(client: TestClient, auth, monkeypatch):
    async def long_parse(_: bytes) -> ParsedCV:
        return ParsedCV.model_validate(
            {
                "personal_info": {
                    "full_name": "A B",
                    "phone": "+1 (415) 555-0100 ext. 1234",
                },
                "skills": ["Python"],
            }
        )

    monkeypatch.setattr(cv_route, "parse_cv", long_parse)
    assert _upload(client, auth, _pdf()).status_code == 200
    phone = client.get("/api/profile", headers=auth).json()["personal_info"]["phone"]
    assert phone and len(phone) <= 20


def test_overlong_typed_field_is_422_not_500(client: TestClient, auth):
    info = {"full_name": "A B", "email": "a@example.com", "phone": "1" * 40}
    res = client.post("/api/personal-info/", headers=auth, json=info)
    assert res.status_code == 422


def test_site_wide_ai_cap(client: TestClient, auth, monkeypatch):
    from settings import settings

    monkeypatch.setattr(settings, "AI_GLOBAL_DAILY_LIMIT", 0)
    res = _upload(client, auth, _pdf())
    assert res.status_code == 429
    assert "everyone" in res.json()["detail"]


def test_null_lists_from_the_model_parse_as_empty():
    raw = {
        "summary": "Dev",
        "experiences": [{"job_title": "Dev", "technologies_used": None}],
        "projects": [{"project_name": "X", "highlights": None}],
        "skills": None,
    }
    cv = ParsedCV.model_validate(raw)
    assert cv.experiences[0].technologies_used == []
    assert cv.projects[0].highlights == []
    assert cv.skills == []

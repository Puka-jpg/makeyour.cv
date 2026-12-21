import asyncio
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from services.resume_pdf import ClientGoneError, render_pdf


def _text(pdf: bytes) -> str:
    return "".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)


def test_pdf_for_empty_profile(client: TestClient, auth):
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "classic"})
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF-")


def test_typst_code_in_user_text_prints_as_text(client: TestClient, auth):
    # rendercv passes #cmd() raw to typst, #read() would put files into the pdf
    text = 'C# dev. #read("cv.yaml") and $$#read("cv.yaml")$$'
    assert (
        client.post(
            "/api/summary/", headers=auth, json={"summary_text": text}
        ).status_code
        == 201
    )
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "classic"})
    assert res.status_code == 200
    body = _text(res.content).replace("\u2060", "")
    assert '#read("cv.yaml")' in body
    assert '"sections"' not in body


def test_invalid_phone_and_bare_url_do_not_break_render(client: TestClient, auth):
    info = {
        "full_name": "Edge Case",
        "email": "e@example.com",
        "phone": "12345",
        "portfolio_url": "example.com",
        "linkedin_url": "garbage",
    }
    assert (
        client.post("/api/personal-info/", headers=auth, json=info).status_code == 201
    )
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "moderncv"})
    assert res.status_code == 200


def test_unknown_theme_rejected(client: TestClient, auth):
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "../../x"})
    assert res.status_code == 422


def test_phone_keeps_country_code_in_every_theme(client: TestClient, auth):
    info = {
        "full_name": "Np Phone",
        "email": "np@example.com",
        "phone": "+977 9841234567",
    }
    assert (
        client.post("/api/personal-info/", headers=auth, json=info).status_code == 201
    )
    themes = client.get("/api/resume/themes", headers=auth).json()["themes"]
    for theme in themes:
        res = client.post("/api/resume/pdf", headers=auth, json={"theme": theme})
        assert res.status_code == 200, theme
        assert "+977" in _text(res.content), theme
        assert "Last updated" not in _text(res.content), theme


def test_emoji_angle_brackets_and_fake_links_print_as_typed(client: TestClient, auth):
    text = "Ships 🚀 fast with List<String> and [x](javascript:alert(1))"
    assert (
        client.post(
            "/api/summary/", headers=auth, json={"summary_text": text}
        ).status_code
        == 201
    )
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "classic"})
    assert res.status_code == 200
    reader = PdfReader(BytesIO(res.content))
    body = _text(res.content).replace("\u2060", "")
    assert "List<String>" in body
    assert "[x](javascript:alert(1))" in body
    assert not any(p.get("/Annots") for p in reader.pages)


def test_typst_in_section_title_and_reference_links_print_as_text(
    client: TestClient, auth
):
    for title, content in (
        ("#lorem(8)", "x"),
        ("Math $$1+1$$ T", "[clickme][1]\n\n[1]: https://example.com/evil"),
    ):
        res = client.post(
            "/api/custom-sections/",
            headers=auth,
            json={"section_title": title, "content": content},
        )
        assert res.status_code == 201
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "classic"})
    assert res.status_code == 200
    body = _text(res.content).replace("\u2060", "")
    assert "Lorem ipsum" not in body
    assert "#lorem(8)" in body
    assert "$$1+1$$" in body
    reader = PdfReader(BytesIO(res.content))
    assert not any(p.get("/Annots") for p in reader.pages)


def test_imported_end_before_start_prints_one_date():
    from datetime import date

    from services.resume_pdf import _dates

    assert _dates(date(2024, 5, 1), date(2023, 1, 1), False) == {"date": "2024-05"}


def test_render_skipped_when_client_left():
    async def gone() -> bool:
        return True

    with pytest.raises(ClientGoneError):
        asyncio.run(render_pdf({}, gone))

from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfReader


def _pdf_text(client: TestClient, auth) -> str:
    res = client.post("/api/resume/pdf", headers=auth, json={"theme": "classic"})
    assert res.status_code == 200
    pages = PdfReader(BytesIO(res.content)).pages
    return "".join(p.extract_text() for p in pages).replace("\u2060", "")


def test_add_project(client: TestClient, auth):
    res = client.post(
        "/api/projects/",
        headers=auth,
        json={"project_name": "Side thing", "description": "A thing"},
    )
    assert res.status_code == 201, res.text


def test_clearing_a_field_saves(client: TestClient, auth):
    job = {
        "job_title": "Dev",
        "company_name": "Acme",
        "location": "Pune",
        "start_date": "2023-01-01",
        "end_date": "2024-01-01",
    }
    created = client.post("/api/experiences/", headers=auth, json=job).json()
    res = client.put(
        f"/api/experiences/{created['id']}",
        headers=auth,
        json={**job, "location": None, "end_date": None, "is_current": True},
    )
    assert res.status_code == 200
    assert res.json()["location"] is None
    assert res.json()["end_date"] is None
    # null on a required column is ignored, not a 500
    res = client.put(
        f"/api/experiences/{created['id']}", headers=auth, json={"job_title": None}
    )
    assert res.status_code == 200
    assert res.json()["job_title"] == "Dev"


def test_custom_section_titles_never_replace_others(client: TestClient, auth):
    client.post(
        "/api/experiences/",
        headers=auth,
        json={"job_title": "Dev", "company_name": "RealCo", "start_date": "2023-01-01"},
    )
    for title, content in (
        ("experience", "Custom one"),
        ("Volunteering", "First"),
        ("Volunteering", "Second"),
    ):
        res = client.post(
            "/api/custom-sections/",
            headers=auth,
            json={"section_title": title, "content": content},
        )
        assert res.status_code == 201, res.text
    text = _pdf_text(client, auth)
    for expected in ("RealCo", "Custom one", "First", "Second"):
        assert expected in text


def test_end_before_start_rejected_on_save(client: TestClient, auth):
    job = {
        "job_title": "Dev",
        "company_name": "Acme",
        "start_date": "2024-05-01",
        "end_date": "2023-01-01",
    }
    res = client.post("/api/experiences/", headers=auth, json=job)
    assert res.status_code == 422


def test_future_start_still_renders(client: TestClient, auth):
    ok = {"job_title": "Dev", "company_name": "Acme", "start_date": "2024-05-01"}
    assert client.post("/api/experiences/", headers=auth, json=ok).status_code == 201
    future = {**ok, "company_name": "Future", "start_date": "2099-01-01"}
    assert (
        client.post(
            "/api/experiences/", headers=auth, json={**future, "is_current": True}
        ).status_code
        == 201
    )
    text = _pdf_text(client, auth)
    assert "Acme" in text and "Future" in text


def test_huge_body_rejected(client: TestClient, auth):
    res = client.post(
        "/api/summary/", headers=auth, json={"summary_text": "x" * 300_000}
    )
    assert res.status_code == 413


def test_huge_chunked_body_rejected(client: TestClient, auth):
    body = ('{"summary_text": "' + "x" * 300_000 + '"}').encode()

    def chunks():
        for i in range(0, len(body), 16_384):
            yield body[i : i + 16_384]

    res = client.post(
        "/api/summary/",
        headers={**auth, "content-type": "application/json"},
        content=chunks(),
    )
    assert res.status_code == 413


def test_huge_upload_rejected_before_parsing(client: TestClient, auth):
    files = {"file": ("cv.pdf", b"%PDF-" + b"0" * (7 * 1024 * 1024), "application/pdf")}
    res = client.post("/api/cv_parser/upload_cv/", headers=auth, files=files)
    assert res.status_code == 413


def test_partial_update_cannot_put_end_before_start(client: TestClient, auth):
    job = {"job_title": "Dev", "company_name": "Acme", "start_date": "2022-01-01"}
    created = client.post("/api/experiences/", headers=auth, json=job).json()
    res = client.put(
        f"/api/experiences/{created['id']}",
        headers=auth,
        json={"end_date": "2019-01-01"},
    )
    assert res.status_code == 422
    profile = client.get("/api/profile", headers=auth).json()
    assert profile["experiences"][0]["end_date"] is None

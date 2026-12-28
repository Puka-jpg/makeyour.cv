import uuid
from datetime import UTC, datetime

from schemas.ai_schemas.tailor import RawSuggestion
from schemas.profile_schemas import ProfileSchema
from schemas.user_input_schemas.experience_schemas import ExperienceResponseSchema
from services.tailor import _locate, added_terms

EXP_ID = uuid.uuid4()
PROFILE = ProfileSchema(
    experiences=[
        ExperienceResponseSchema(
            id=EXP_ID,
            user_id=uuid.uuid4(),
            job_title="Dev",
            company_name="A",
            start_date="2024-01-01",
            description="Built APIs",
            achievements=["did x", "did y"],
            created_at=datetime.now(UTC),
        )
    ]
)


def _original(profile, s):
    found = _locate(profile, s)
    return found[1] if found else None


def _s(**kw) -> RawSuggestion:
    return RawSuggestion(
        **{"section": "experience", "item_id": str(EXP_ID), "suggested": "x", **kw}
    )


def test_one_bullet_by_index():
    assert (
        _original(PROFILE, _s(field="achievements", index=1, original="did y"))
        == "did y"
    )
    assert _original(PROFILE, _s(field="description")) == "Built APIs"


def test_bad_index_item_or_field_dropped():
    assert _original(PROFILE, _s(field="achievements", index=5)) is None
    assert _original(PROFILE, _s(field="achievements")) is None
    assert (
        _original(PROFILE, _s(field="achievements", index=0, original="not there"))
        is None
    )
    assert (
        _original(
            PROFILE,
            _s(
                field="achievements",
                index=0,
                original="did x",
                item_id=str(uuid.uuid4()),
            ),
        )
        is None
    )
    assert _original(PROFILE, _s(field="highlights", index=0)) is None
    assert (
        _original(PROFILE, _s(section="summary", item_id=None, field="summary_text"))
        is None
    )


def test_flags_job_terms_the_resume_never_claimed():
    resume = "Built FastAPI services on PostgreSQL"
    jd = "Need FastAPI, Kubernetes and observability"
    asks = {"fastapi", "kubernetes", "observability"}
    out = added_terms(
        "Built FastAPI services with Kubernetes and observability", resume, jd, asks
    )
    assert out == ["kubernetes", "observability"]


def test_plain_job_words_outside_the_asks_are_not_flagged():
    jd = "We want a passionate engineer. You will use Kafka and mentoring daily."
    got = added_terms(
        "Passionate about mentoring, built Kafka consumers",
        "Built consumers",
        jd,
        asks={"mentoring"},
    )
    assert got == ["kafka", "mentoring"]


def test_without_the_asks_list_every_new_job_word_is_flagged():
    got = added_terms("Ran Kubernetes", "Ran services", "Kubernetes needed")
    assert got == ["kubernetes"]


def test_covered_needs_evidence_that_is_in_the_resume():
    from schemas.ai_schemas.tailor import RawRequirement
    from services.tailor import requirements

    resume = '{"achievements": ["Built FastAPI services on AWS"]}'
    raw = [
        RawRequirement(term="FastAPI", covered=True, evidence="FastAPI services"),
        RawRequirement(term="C/C++", covered=True, evidence="embedded C++"),
        RawRequirement(term="Cloud", covered=True, evidence=""),
        RawRequirement(term="ESP32", covered=False, evidence=""),
        # model said no, but the resume names it
        RawRequirement(term="AWS", covered=False, evidence=""),
    ]
    got = [(r.term, r.covered) for r in requirements(raw, resume)]
    assert got == [
        ("FastAPI", True),
        ("C/C++", False),
        ("Cloud", False),
        ("ESP32", False),
        ("AWS", True),
    ]


def test_plural_of_a_resume_word_is_not_flagged():
    assert added_terms("Designed REST APIs", "Built an API", "We build REST APIs") == [
        "rest"
    ]


def test_bullet_claims_checked_against_its_own_job_only():
    other = ExperienceResponseSchema(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        job_title="ML",
        company_name="B",
        start_date="2023-01-01",
        achievements=["Built RAG search"],
        created_at=datetime.now(UTC),
    )
    profile = ProfileSchema(experiences=[*PROFILE.experiences, other])
    found = _locate(profile, _s(field="achievements", index=0, original="did x"))
    assert found
    flagged = added_terms(
        "did x with a RAG pipeline", found[2], "We need RAG experience"
    )
    assert flagged == ["rag"]


def test_off_by_one_index_follows_quoted_text():
    # model said bullet 1 but quoted bullet 0: the quote wins
    found = _locate(PROFILE, _s(field="achievements", index=1, original="Did  X"))
    assert found and found[0] == 0 and found[1] == "did x"


def test_unicode_hyphen_does_not_hide_added_claim():
    flagged = added_terms(
        "Built a retrieval\u2011augmented generation platform",
        "Built a business plan generator",
        "We use retrieval-augmented generation",
    )
    assert "retrieval-augmented" in flagged


def test_short_terms_and_new_numbers_are_flagged():
    flagged = added_terms(
        "Cut costs 40% with ML and C# services",
        "Built services for the billing team",
        "We want ML and C# experience",
    )
    assert {"40%", "ml", "c#"} <= set(flagged)


def test_numbers_already_in_resume_are_not_flagged():
    assert added_terms("Cut costs 40%", "Cut costs by 40% in 2023", "Any job") == []


def test_accented_words_in_summary_backing_not_flagged():
    from schemas.user_input_schemas.summary_schemas import SummaryResponseSchema

    profile = ProfileSchema(
        summary=SummaryResponseSchema.model_construct(summary_text="Based in Zürich")
    )
    found = _locate(profile, _s(section="summary", item_id=None, field="summary_text"))
    assert found
    assert added_terms("Engineer in Zürich", found[2], "Role in Zürich") == []


def test_names_with_digits_are_flagged_not_crashing():
    resume = '{"achievements": ["Deployed services on AWS in 2022"]}'
    got = added_terms("Deployed services on AWS EC2 and S3, p95 down", resume, "EC2")
    assert got == ["ec2", "p95", "s3"]


def test_acronyms_inside_compounds_count_as_shown():
    resume = '{"skills": ["CI/CD", "C/C++", "AI-powered search"]}'
    assert added_terms("Ran CI for C++ and AI", resume, "CI C++ AI") == []


def test_last_word_of_a_bullet_in_compact_json_counts_as_shown():
    # _locate backs a bullet with its item as compact json, no space between items
    backing = '{"achievements":["Built services with PostgreSQL","Moved to Docker"]}'
    assert added_terms("Ran PostgreSQL", backing, "PostgreSQL", {"postgresql"}) == []

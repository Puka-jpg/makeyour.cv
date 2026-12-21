from io import BytesIO

from pypdf import PdfReader

from schemas.ai_schemas.parsed_cv import ParsedCV
from services.llm import complete_json
from settings import settings

SYSTEM_PROMPT = """
You are an expert resume parser. Extract structured information from the resume text.
Return strict JSON with exactly these keys:
- personal_info: { full_name, email, phone, location, linkedin_url, github_url, portfolio_url, website_url, professional_title }
- summary: string or null, the profile/summary paragraph as written
- education: list of { institution_name, degree, field_of_study, start_date, end_date, is_current, grade, location, description }
- experiences: list of { job_title, company_name, location, employment_type, start_date, end_date, is_current, description, achievements: [string], technologies_used: [string] }
- projects: list of { project_name, description, highlights: [string], project_url, github_url, start_date, end_date, technologies_used: [string] }
- skills: [string], every technical skill listed

Rules:
- Dates as YYYY-MM-DD. If only month and year are given use the 1st. "Present" means end_date null and is_current true.
- Use only what the text says. Never guess a URL, date or fact. Missing means null.
- URLs only from the text or the LINKS list.
- Copy bullet points as written, do not merge or rewrite them.
"""


class CVFileError(ValueError):
    """The upload is not a readable resume PDF. Message is safe to show the user."""


def extract_pdf(file_content: bytes) -> str:
    """Text plus link targets; resumes often hide LinkedIn/GitHub behind link text."""
    try:
        reader = PdfReader(BytesIO(file_content))
        if len(reader.pages) > settings.UPLOAD_MAX_PAGES:
            raise CVFileError(f"Resume has more than {settings.UPLOAD_MAX_PAGES} pages")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        links: list[str] = []
        for page in reader.pages:
            for annot in page.get("/Annots") or []:
                uri = annot.get_object().get("/A", {}).get("/URI")
                if isinstance(uri, str) and uri.startswith("http") and uri not in links:
                    links.append(uri)
    except CVFileError:
        raise
    except Exception as e:
        # pypdf raises more than PdfReadError on broken files
        raise CVFileError("Could not read this PDF") from e
    if not text.strip():
        raise CVFileError("No text found, scanned PDFs are not supported yet")
    if links:
        text += "\n\nLINKS:\n" + "\n".join(links)
    return text


async def parse_cv(file_content: bytes) -> ParsedCV:
    return await complete_json(
        "cv_parse", SYSTEM_PROMPT, extract_pdf(file_content), ParsedCV
    )

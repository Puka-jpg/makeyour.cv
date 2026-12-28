from typing import Optional, Self

from pydantic import BaseModel, model_validator

from schemas.common import Items


# Lenient on purpose: small models skip fields, the user fixes gaps in the editor.
class ParsedPersonalInfo(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    website_url: Optional[str] = None
    professional_title: Optional[str] = None


class ParsedEducation(BaseModel):
    institution_name: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: Optional[bool] = False
    grade: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None


class ParsedExperience(BaseModel):
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    location: Optional[str] = None
    employment_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: Optional[bool] = False
    description: Optional[str] = None
    achievements: Items[str] = []
    technologies_used: Items[str] = []


class ParsedProject(BaseModel):
    project_name: Optional[str] = None
    description: Optional[str] = None
    highlights: Items[str] = []
    project_url: Optional[str] = None
    github_url: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    technologies_used: Items[str] = []


class ParsedCV(BaseModel):
    personal_info: Optional[ParsedPersonalInfo] = None
    summary: Optional[str] = None
    education: Items[ParsedEducation] = []
    experiences: Items[ParsedExperience] = []
    projects: Items[ParsedProject] = []
    skills: Items[str] = []

    @model_validator(mode="after")
    def _not_empty(self) -> Self:
        # "{}" or an unknown wrapper key validates as empty and would wipe the
        # resume on re-import, so it counts as bad output and gets retried
        if not (
            self.summary
            or self.education
            or self.experiences
            or self.projects
            or self.skills
        ):
            raise ValueError("parsed CV has no sections")
        return self

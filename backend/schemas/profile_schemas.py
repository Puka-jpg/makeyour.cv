from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from schemas.user_input_schemas.certification_schemas import CertificationResponseSchema
from schemas.user_input_schemas.custom_section_schemas import (
    CustomSectionResponseSchema,
)
from schemas.user_input_schemas.education_schemas import EducationResponseSchema
from schemas.user_input_schemas.experience_schemas import ExperienceResponseSchema
from schemas.user_input_schemas.personal_info_schemas import (
    PersonalInfoResponseSchema,
)
from schemas.user_input_schemas.project_schemas import ProjectResponseSchema
from schemas.user_input_schemas.publication_schemas import PublicationResponseSchema
from schemas.user_input_schemas.summary_schemas import SummaryResponseSchema
from schemas.user_input_schemas.technical_skill_schemas import (
    TechnicalSkillResponseSchema,
)


class ProfileSchema(BaseModel):
    """Whole resume in one response, so the editor loads with one call"""

    personal_info: Optional[PersonalInfoResponseSchema] = None
    summary: Optional[SummaryResponseSchema] = None
    education: List[EducationResponseSchema] = []
    experiences: List[ExperienceResponseSchema] = []
    projects: List[ProjectResponseSchema] = []
    technical_skills: List[TechnicalSkillResponseSchema] = []
    certifications: List[CertificationResponseSchema] = []
    publications: List[PublicationResponseSchema] = []
    custom_sections: List[CustomSectionResponseSchema] = []

    model_config = ConfigDict(from_attributes=True)


class AiUsageSchema(BaseModel):
    used: int
    limit: int

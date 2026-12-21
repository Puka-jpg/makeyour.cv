from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Certification
from schemas.user_input_schemas.certification_schemas import (
    CertificationCreateSchema,
    CertificationUpdateSchema,
)
from utils.model_update import apply_update


class CertificationOperations:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_certification(
        self, payload: CertificationCreateSchema, user_id: UUID
    ) -> Certification:
        """Create certification in the database"""
        certification = Certification(
            user_id=user_id,
            certification_name=payload.certification_name,
            issuing_organization=payload.issuing_organization,
            issue_date=payload.issue_date,
            expiry_date=payload.expiry_date,
            credential_id=payload.credential_id,
            credential_url=payload.credential_url,
            description=payload.description,
            description_enhanced=None,  # Placeholder for AI
            display_order=payload.display_order,
            is_active=payload.is_active,
        )
        self.db.add(certification)
        await self.db.commit()
        await self.db.refresh(certification)
        return certification

    async def get_all_certifications(
        self, user_id: UUID, skip: int = 0, limit: int = 100
    ) -> List[Certification]:
        """Retrieve all certifications for a user"""
        query = (
            select(Certification)
            .where(Certification.user_id == user_id)
            .order_by(Certification.display_order)
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        certifications = result.scalars().all()
        return list(certifications)

    async def get_certification_by_id(
        self, certification_id: UUID, user_id: UUID
    ) -> Optional[Certification]:
        """Retrieve single certification by ID"""
        query = select(Certification).where(
            Certification.id == certification_id, Certification.user_id == user_id
        )
        result = await self.db.execute(query)
        certification = result.scalar_one_or_none()
        return certification

    async def update_certification(
        self, certification_id: UUID, user_id: UUID, payload: CertificationUpdateSchema
    ) -> Optional[Certification]:
        """Update existing certification"""
        certification = await self.get_certification_by_id(certification_id, user_id)

        if not certification:
            return None

        apply_update(certification, payload)

        await self.db.commit()
        await self.db.refresh(certification)
        return certification

    async def delete_certification(self, certification_id: UUID, user_id: UUID) -> bool:
        """Delete certification by ID"""
        certification = await self.get_certification_by_id(certification_id, user_id)

        if not certification:
            return False

        await self.db.delete(certification)
        await self.db.commit()
        return True

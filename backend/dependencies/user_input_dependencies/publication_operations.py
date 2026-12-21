from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Publication
from schemas.user_input_schemas.publication_schemas import (
    PublicationCreateSchema,
    PublicationUpdateSchema,
)
from utils.model_update import apply_update


class PublicationOperations:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_publication(
        self, payload: PublicationCreateSchema, user_id: UUID
    ) -> Publication:
        """Create publication in the database"""
        publication = Publication(
            user_id=user_id,
            title=payload.title,
            authors=payload.authors,
            publication_venue=payload.publication_venue,
            publication_date=payload.publication_date,
            doi=payload.doi,
            url=payload.url,
            description=payload.description,
            description_enhanced=None,  # Placeholder for AI
            display_order=payload.display_order,
            is_active=payload.is_active,
        )
        self.db.add(publication)
        await self.db.commit()
        await self.db.refresh(publication)
        return publication

    async def get_all_publications(
        self, user_id: UUID, skip: int = 0, limit: int = 100
    ) -> List[Publication]:
        """Retrieve all publications for a user"""
        query = (
            select(Publication)
            .where(Publication.user_id == user_id)
            .order_by(Publication.display_order)
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        publications = result.scalars().all()
        return list(publications)

    async def get_publication_by_id(
        self, publication_id: UUID, user_id: UUID
    ) -> Optional[Publication]:
        """Retrieve single publication by ID"""
        query = select(Publication).where(
            Publication.id == publication_id, Publication.user_id == user_id
        )
        result = await self.db.execute(query)
        publication = result.scalar_one_or_none()
        return publication

    async def update_publication(
        self,
        publication_id: UUID,
        payload: PublicationUpdateSchema,
        user_id: UUID,
    ) -> Optional[Publication]:
        """Update existing publication"""
        publication = await self.get_publication_by_id(publication_id, user_id)

        if not publication:
            return None

        apply_update(publication, payload)

        await self.db.commit()
        await self.db.refresh(publication)
        return publication

    async def delete_publication(self, publication_id: UUID, user_id: UUID) -> bool:
        """Delete publication by ID"""
        publication = await self.get_publication_by_id(publication_id, user_id)

        if not publication:
            return False

        await self.db.delete(publication)
        await self.db.commit()
        return True

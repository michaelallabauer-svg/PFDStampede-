from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import get_db_session
from app.repositories.pdf_stamp_template_repository import (
    InMemoryPdfStampTemplateRepository,
    SqlAlchemyPdfStampTemplateRepository,
)

in_memory_template_repository = InMemoryPdfStampTemplateRepository()


def get_template_repository(db_session: Session = Depends(get_db_session)):
    if settings.use_in_memory_template_repository:
        return in_memory_template_repository
    return SqlAlchemyPdfStampTemplateRepository(db_session)

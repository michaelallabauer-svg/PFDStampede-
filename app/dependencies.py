from fastapi import Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import get_db_session
from app.repositories.pdf_stamp_template_repository import (
    FileBackedPdfStampTemplateRepository,
    InMemoryPdfStampTemplateRepository,
    SqlAlchemyPdfStampTemplateRepository,
)
from app.services.stamped_pdf_persistence import LocalFilesystemStampedPdfPersistence

in_memory_template_repository = InMemoryPdfStampTemplateRepository()
file_backed_template_repository = FileBackedPdfStampTemplateRepository(settings.local_template_store_path)
stamped_pdf_persistence = LocalFilesystemStampedPdfPersistence(settings.local_output_dir)


def get_template_repository(db_session: Session = Depends(get_db_session)):
    if settings.use_in_memory_template_repository:
        return file_backed_template_repository
    return SqlAlchemyPdfStampTemplateRepository(db_session)


def get_stamped_pdf_persistence() -> LocalFilesystemStampedPdfPersistence:
    return stamped_pdf_persistence

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(slots=True)
class SavedPdfDescriptor:
    mode: str
    filename: str
    absolute_path: str
    relative_path: str


class StampedPdfPersistencePort(Protocol):
    def save_local_pdf(self, filename: str, pdf_bytes: bytes) -> SavedPdfDescriptor:
        ...

    def persist_ecm_document_version(
        self,
        document_reference: str,
        pdf_bytes: bytes,
        *,
        comment: str | None = None,
    ) -> SavedPdfDescriptor:
        ...


class LocalFilesystemStampedPdfPersistence:
    def __init__(self, output_dir: str) -> None:
        self.output_dir = Path(output_dir)

    def save_local_pdf(self, filename: str, pdf_bytes: bytes) -> SavedPdfDescriptor:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        target = self.output_dir / filename
        target.write_bytes(pdf_bytes)
        return SavedPdfDescriptor(
            mode="local",
            filename=target.name,
            absolute_path=str(target.resolve()),
            relative_path=str(target),
        )

    def persist_ecm_document_version(
        self,
        document_reference: str,
        pdf_bytes: bytes,
        *,
        comment: str | None = None,
    ) -> SavedPdfDescriptor:
        raise NotImplementedError(
            "ECM persistence is prepared but not connected yet. "
            f"Document reference '{document_reference}' would be versioned via an ECM adapter."
        )

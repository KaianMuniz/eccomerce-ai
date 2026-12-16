from pathlib import Path
from typing import Protocol

from app.ingestion.types import ExtractedDocument


class DocumentReader(Protocol):
    def read(self, path: Path) -> ExtractedDocument:
        """Extrai blocos em ordem de leitura sem transformar seu conteúdo."""

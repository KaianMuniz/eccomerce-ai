from dataclasses import dataclass


@dataclass(frozen=True)
class DocumentBlock:
    text: str
    section: str | None = None
    block_type: str = "paragraph"


@dataclass(frozen=True)
class ExtractedDocument:
    source: str
    document_type: str
    blocks: tuple[DocumentBlock, ...]

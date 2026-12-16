import re
import unicodedata

from app.ingestion.exceptions import EmptyDocumentError
from app.ingestion.types import DocumentBlock, ExtractedDocument

_HORIZONTAL_WHITESPACE = re.compile(r"[\t\f\v ]+")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def normalize_text(text: str) -> str:
    """Normalize encoding artifacts and spacing without joining paragraphs."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\u00ad", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARACTERS.sub("", text)
    lines = [_HORIZONTAL_WHITESPACE.sub(" ", line).strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


def normalize_document(document: ExtractedDocument) -> ExtractedDocument:
    blocks = tuple(
        DocumentBlock(
            text=normalized,
            section=normalize_text(block.section) if block.section else None,
            block_type=block.block_type,
        )
        for block in document.blocks
        if (normalized := normalize_text(block.text))
    )
    if not blocks:
        raise EmptyDocumentError(f"O documento não contém texto: {document.source}")
    return ExtractedDocument(
        source=document.source,
        document_type=document.document_type,
        blocks=blocks,
    )

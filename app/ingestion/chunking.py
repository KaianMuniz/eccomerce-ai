import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from app.ingestion.types import DocumentBlock, ExtractedDocument

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ“\"(])")
_ABBREVIATIONS = re.compile(r"\b(art|arts|sr|sra|dr|dra|etc)\.", re.IGNORECASE)


@dataclass(frozen=True)
class ChunkingConfig:
    chunk_size_chars: int = 1200
    overlap_chars: int = 180

    def __post_init__(self) -> None:
        if self.chunk_size_chars < 1:
            raise ValueError("chunk_size_chars precisa ser maior que zero")
        if self.overlap_chars < 0 or self.overlap_chars >= self.chunk_size_chars:
            raise ValueError("overlap_chars precisa ser não negativo e menor que chunk_size_chars")


class IngestionChunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: str
    section: str | None
    chunk_index: int = Field(ge=0)
    content: str = Field(min_length=1)
    document_type: str


class IngestionResult(BaseModel):
    source: str
    document_type: str
    chunk_count: int
    chunk_size_chars: int
    overlap_chars: int
    chunks: list[IngestionChunk]


def chunk_document(
    document: ExtractedDocument,
    config: ChunkingConfig,
) -> list[IngestionChunk]:
    groups = _group_by_section(document.blocks)
    chunks: list[IngestionChunk] = []

    for section, blocks in groups:
        section_prefix = f"{section}\n\n" if section else ""
        if len(section_prefix) >= config.chunk_size_chars:
            section_prefix = ""
        body_limit = config.chunk_size_chars - len(section_prefix)

        units: list[str] = []
        for block in blocks:
            units.extend(_split_block(block.text, body_limit))

        for body in _pack_units(units, body_limit, config.overlap_chars):
            content = f"{section_prefix}{body}" if section_prefix else body
            chunks.append(
                IngestionChunk(
                    source=document.source,
                    section=section,
                    chunk_index=len(chunks),
                    content=content,
                    document_type=document.document_type,
                )
            )
    return chunks


def _group_by_section(
    blocks: tuple[DocumentBlock, ...],
) -> list[tuple[str | None, list[DocumentBlock]]]:
    groups: list[tuple[str | None, list[DocumentBlock]]] = []
    for block in blocks:
        if not groups or groups[-1][0] != block.section:
            groups.append((block.section, [block]))
        else:
            groups[-1][1].append(block)
    return groups


def _split_block(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]

    protected = _ABBREVIATIONS.sub(lambda match: match.group(0)[:-1] + "\ue000", text)
    sentences = [part.replace("\ue000", ".").strip() for part in _SENTENCE_BOUNDARY.split(protected)]
    units: list[str] = []
    for sentence in sentences:
        while len(sentence) > limit:
            split_at = sentence.rfind(" ", 0, limit + 1)
            if split_at < max(1, limit // 3):
                split_at = limit
            units.append(sentence[:split_at].strip())
            sentence = sentence[split_at:].strip()
        if sentence:
            units.append(sentence)
    return units


def _pack_units(units: list[str], limit: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    current = ""

    for unit in units:
        candidate = f"{current}\n\n{unit}" if current else unit
        if len(candidate) <= limit:
            current = candidate
            continue

        if current:
            chunks.append(current)
        available_overlap = min(overlap, max(0, limit - len(unit) - 2))
        prefix = _tail_at_word_boundary(current, available_overlap)
        current = f"{prefix}\n\n{unit}" if prefix else unit

    if current:
        chunks.append(current)
    return chunks


def _tail_at_word_boundary(text: str, length: int) -> str:
    if length <= 0:
        return ""
    tail = text[-length:]
    if len(text) > length:
        first_space = re.search(r"\s", tail)
        if first_space:
            tail = tail[first_space.end():]
    return tail.strip()

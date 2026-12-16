from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.ingestion.exceptions import (
    DocumentNotFoundError,
    DocumentReadError,
    EmptyDocumentError,
    InvalidDocumentError,
)
from app.ingestion.types import DocumentBlock, ExtractedDocument

_HEADING_STYLE = re.compile(r"(?:heading|t[ií]tulo)\s*([1-9])", re.IGNORECASE)


class DocxReader:
    """Extrai parágrafos, listas e linhas de tabela de um arquivo DOCX."""

    def read(self, path: Path) -> ExtractedDocument:
        path = Path(path)
        if not path.is_file():
            raise DocumentNotFoundError(f"Documento não encontrado: {path}")

        try:
            document = Document(str(path))
        except PermissionError as exc:
            raise DocumentReadError(f"Sem permissão para ler: {path.name}") from exc
        except OSError as exc:
            raise DocumentReadError(f"Não foi possível ler: {path.name}") from exc
        except Exception as exc:
            raise InvalidDocumentError(f"DOCX inválido ou corrompido: {path.name}") from exc

        section_levels: dict[int, str] = {}
        heading_texts: list[str] = []
        blocks: list[DocumentBlock] = []
        for item in document.iter_inner_content():
            if isinstance(item, Paragraph):
                self._append_paragraph(item, section_levels, heading_texts, blocks)
            elif isinstance(item, Table):
                section = self._section_path(section_levels)
                for row_text in self._table_rows(item):
                    if row_text.strip():
                        blocks.append(
                            DocumentBlock(
                                text=row_text,
                                section=section,
                                block_type="table_row",
                            )
                        )

        if not blocks and heading_texts:
            blocks.append(DocumentBlock(text=" > ".join(heading_texts), block_type="heading"))
        if not blocks:
            raise EmptyDocumentError(f"O documento não contém texto: {path.name}")

        return ExtractedDocument(
            source=path.name,
            document_type="docx",
            blocks=tuple(blocks),
        )

    def _append_paragraph(
        self,
        paragraph: Paragraph,
        section_levels: dict[int, str],
        heading_texts: list[str],
        blocks: list[DocumentBlock],
    ) -> None:
        text = paragraph.text.strip()
        if not text:
            return

        heading_level = self._heading_level(paragraph)
        if heading_level is not None:
            section_levels[heading_level] = text
            heading_texts.append(text)
            for level in tuple(section_levels):
                if level > heading_level:
                    del section_levels[level]
            return

        is_list = self._is_list_item(paragraph)
        if is_list:
            text = f"- {text}"
        blocks.append(
            DocumentBlock(
                text=text,
                section=self._section_path(section_levels),
                block_type="list_item" if is_list else "paragraph",
            )
        )

    @staticmethod
    def _heading_level(paragraph: Paragraph) -> int | None:
        style_name = paragraph.style.name if paragraph.style is not None else ""
        normalized_style = style_name.casefold()
        if normalized_style in {"title", "document title", "título"}:
            return 0
        if normalized_style in {"subtitle", "subtítulo"}:
            return 1
        match = _HEADING_STYLE.search(style_name)
        if match:
            return int(match.group(1)) + 1

        properties = paragraph._p.pPr
        outline_level = properties.outlineLvl if properties is not None else None
        if outline_level is not None:
            try:
                return int(outline_level.val) + 2
            except (TypeError, ValueError):
                return None
        return None

    @staticmethod
    def _is_list_item(paragraph: Paragraph) -> bool:
        style_name = paragraph.style.name.casefold() if paragraph.style is not None else ""
        properties = paragraph._p.pPr
        has_numbering = properties is not None and properties.numPr is not None
        return has_numbering or style_name.startswith(("list", "lista"))

    @staticmethod
    def _section_path(section_levels: dict[int, str]) -> str | None:
        parts = [section_levels[level] for level in sorted(section_levels)]
        return " > ".join(parts) if parts else None

    def _table_rows(self, table: Table) -> Iterator[str]:
        seen_cells: set[object] = set()
        for row in table.rows:
            cells: list[str] = []
            for cell in row.cells:
                cell_identity = cell._tc
                if cell_identity in seen_cells:
                    continue
                seen_cells.add(cell_identity)
                cell_text = self._container_text(cell)
                cells.append(cell_text)
            if any(cell.strip() for cell in cells):
                yield " | ".join(cells)

    def _container_text(self, container: Any) -> str:
        parts: list[str] = []
        for item in container.iter_inner_content():
            if isinstance(item, Paragraph):
                text = item.text.strip()
                if text:
                    if self._is_list_item(item):
                        text = f"- {text}"
                    parts.append(text)
            elif isinstance(item, Table):
                parts.extend(row for row in self._table_rows(item) if row)
        return "\n".join(parts)

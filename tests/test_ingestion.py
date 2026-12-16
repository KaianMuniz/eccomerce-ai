import json
from pathlib import Path

import pytest
from docx import Document

from app.ingestion.chunking import ChunkingConfig, chunk_document
from app.ingestion.cli import main
from app.ingestion.exceptions import (
    DocumentNotFoundError,
    EmptyDocumentError,
    InvalidDocumentError,
    UnsupportedDocumentTypeError,
)
from app.ingestion.normalization import normalize_document, normalize_text
from app.ingestion.pipeline import ingest_document, reader_for
from app.ingestion.readers.docx_reader import DocxReader
from app.ingestion.types import DocumentBlock, ExtractedDocument


def make_policy_docx(path: Path) -> Path:
    document = Document()
    document.add_paragraph("Políticas gerais", style="Title")
    document.add_paragraph("Versão vigente", style="Subtitle")
    document.add_heading("Entrega", level=1)
    document.add_paragraph("O prazo de entrega depende do endereço informado.")
    document.add_paragraph("O cliente pode acompanhar o pedido.", style="List Bullet")

    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Região"
    table.cell(0, 1).text = "Prazo"
    table.cell(1, 0).text = "Capital"
    table.cell(1, 1).text = "Até cinco dias úteis"

    document.add_heading("Devoluções", level=1)
    document.add_paragraph("O pedido de devolução deve ser feito pelos canais de atendimento.")
    document.save(path)
    return path


def test_docx_reader_preserves_titles_paragraphs_lists_and_table_rows(tmp_path: Path) -> None:
    source = make_policy_docx(tmp_path / "policy.docx")

    document = DocxReader().read(source)

    assert document.source == "policy.docx"
    assert document.document_type == "docx"
    assert document.blocks[0].section == "Políticas gerais > Versão vigente > Entrega"
    assert document.blocks[0].text == "O prazo de entrega depende do endereço informado."
    assert document.blocks[1].block_type == "list_item"
    assert document.blocks[1].text.startswith("-")
    assert document.blocks[2].block_type == "table_row"
    assert document.blocks[2].text == "Região | Prazo"
    assert document.blocks[3].text == "Capital | Até cinco dias úteis"
    assert document.blocks[4].section == "Políticas gerais > Versão vigente > Devoluções"


def test_normalization_cleans_spacing_without_merging_paragraphs() -> None:
    text = "  Política\u00a0  válida\u00ad\r\n  Segunda\u200b linha  "

    normalized = normalize_text(text)

    assert normalized == "Política válida\nSegunda linha"

    extracted = ExtractedDocument(
        source="sample.docx",
        document_type="docx",
        blocks=(
            DocumentBlock("  Primeiro   parágrafo  ", section=" Seção\u00a0 A "),
            DocumentBlock("Segundo parágrafo"),
        ),
    )
    clean = normalize_document(extracted)
    assert [block.text for block in clean.blocks] == ["Primeiro parágrafo", "Segundo parágrafo"]
    assert clean.blocks[0].section == "Seção A"


def test_chunking_respects_size_overlap_section_and_metadata() -> None:
    policy_text = " ".join(
        f"Cláusula {index} explica que o cliente pode devolver um produto em {index + 7} dias."
        for index in range(1, 9)
    )
    document = ExtractedDocument(
        source="policy.docx",
        document_type="docx",
        blocks=(DocumentBlock(policy_text, section="Devoluções"),),
    )

    chunks = chunk_document(document, ChunkingConfig(chunk_size_chars=100, overlap_chars=20))

    assert len(chunks) > 1
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(len(chunk.content) <= 100 for chunk in chunks)
    assert all(chunk.source == "policy.docx" for chunk in chunks)
    assert all(chunk.document_type == "docx" for chunk in chunks)
    assert all(chunk.section == "Devoluções" for chunk in chunks)
    assert all(chunk.content.startswith("Devoluções\n\n") for chunk in chunks)
    assert "em 8 dias." in chunks[1].content


def test_chunks_do_not_mix_sections_and_split_long_paragraphs_near_sentences() -> None:
    document = ExtractedDocument(
        source="policy.docx",
        document_type="docx",
        blocks=(
            DocumentBlock(
                "Primeira regra explica o prazo para solicitar uma troca. "
                "Segunda regra explica como enviar o produto para análise.",
                section="Trocas",
            ),
            DocumentBlock("Terceira regra explica o prazo de reembolso.", section="Reembolsos"),
        ),
    )

    chunks = chunk_document(document, ChunkingConfig(chunk_size_chars=65, overlap_chars=0))

    assert len(chunks) >= 3
    assert {chunk.section for chunk in chunks} == {"Trocas", "Reembolsos"}
    assert all(len(chunk.content) <= 65 for chunk in chunks)
    troca_chunks = [chunk for chunk in chunks if chunk.section == "Trocas"]
    assert troca_chunks[0].content.endswith("troca.")
    assert all("Reembolsos" not in chunk.content for chunk in troca_chunks)


def test_chunking_config_rejects_invalid_overlap() -> None:
    with pytest.raises(ValueError):
        ChunkingConfig(chunk_size_chars=100, overlap_chars=100)


def test_missing_document_has_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(DocumentNotFoundError):
        DocxReader().read(tmp_path / "missing.docx")


def test_empty_docx_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "empty.docx"
    Document().save(source)

    with pytest.raises(EmptyDocumentError):
        ingest_document(source)


def test_invalid_docx_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "invalid.docx"
    source.write_bytes(b"not a valid DOCX archive")

    with pytest.raises(InvalidDocumentError):
        DocxReader().read(source)


def test_pdf_extension_has_a_reader_extension_point(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedDocumentTypeError):
        reader_for(tmp_path / "future-policy.pdf")


def test_repeated_ingestion_overwrites_json_without_duplicate_chunks(tmp_path: Path) -> None:
    source = make_policy_docx(tmp_path / "policy.docx")
    output = tmp_path / "processed" / "policy_chunks.json"
    arguments = [
        str(source),
        "--output",
        str(output),
        "--chunk-size",
        "100",
        "--overlap",
        "20",
    ]

    assert main(arguments) == 0
    first_output = output.read_text(encoding="utf-8")
    first_data = json.loads(first_output)
    assert main(arguments) == 0
    second_output = output.read_text(encoding="utf-8")
    second_data = json.loads(second_output)

    assert second_output == first_output
    assert second_data["chunk_count"] == len(second_data["chunks"])
    assert second_data["chunk_count"] == first_data["chunk_count"]
    assert [chunk["chunk_index"] for chunk in second_data["chunks"]] == list(
        range(second_data["chunk_count"])
    )

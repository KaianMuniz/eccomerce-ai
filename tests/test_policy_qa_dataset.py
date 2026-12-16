import json
from pathlib import Path

from docx import Document

from app.ingestion.chunking import ChunkingConfig
from app.ingestion.pipeline import ingest_document

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = PROJECT_ROOT / "tests" / "fixtures" / "policy_qa_dataset.json"
SOURCE_PATH = PROJECT_ROOT / "documents" / "Politicas_EcommerceKM_Completas (1).docx"


def load_dataset() -> dict:
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


def extract_original_text_and_headings(path: Path) -> tuple[str, set[str]]:
    """Read the source independently of app.ingestion to validate the answer key."""
    document = Document(path)
    text_parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    headings = {
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.style is not None
        and paragraph.style.name.casefold().startswith(("heading", "título"))
        and paragraph.text.strip()
    }
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    text_parts.append(cell.text)
    return "\n".join(text_parts), headings


def current_chunks() -> dict[int, object]:
    result = ingest_document(
        SOURCE_PATH,
        ChunkingConfig(chunk_size_chars=1200, overlap_chars=180),
    )
    return {chunk.chunk_index: chunk for chunk in result.chunks}


def test_dataset_has_unique_ids_and_expected_source() -> None:
    dataset = load_dataset()
    questions = dataset["questions"]

    assert len(questions) >= 20
    assert len({question["id"] for question in questions}) == len(questions)
    assert dataset["source"] == SOURCE_PATH.name
    assert SOURCE_PATH.is_file()


def test_answerable_questions_are_supported_by_original_and_expected_chunks() -> None:
    dataset = load_dataset()
    original_text, headings = extract_original_text_and_headings(SOURCE_PATH)
    chunks = current_chunks()

    for question in dataset["questions"]:
        if not question["answerable"]:
            continue

        assert question["supporting_excerpt"], question["id"]
        assert question["expected_chunks"], question["id"]
        assert question["expected_source"] == dataset["source"]
        assert question["chunk_assessment"]["required_information_present"] is True
        assert question["chunk_assessment"]["depends_on_multiple_chunks"] == (
            len(question["expected_chunks"]) > 1
        )
        for section in question["expected_section"].split("; "):
            assert section in headings, (question["id"], section)
        for chunk_index in question["expected_chunks"]:
            assert chunk_index in chunks, (question["id"], chunk_index)
            chunk = chunks[chunk_index]
            assert chunk.source == question["expected_source"]
            assert chunk.section in question["expected_section"]

        for excerpt in question["supporting_excerpt"]:
            assert excerpt in original_text, (question["id"], "excerpt missing from original")
            assert any(
                excerpt in chunks[chunk_index].content
                for chunk_index in question["expected_chunks"]
            ), (question["id"], "excerpt missing from expected chunks")


def test_unanswerable_questions_require_abstention_and_have_no_chunk_references() -> None:
    dataset = load_dataset()
    original_text, headings = extract_original_text_and_headings(SOURCE_PATH)
    unanswerable = [question for question in dataset["questions"] if not question["answerable"]]

    assert len(unanswerable) >= 3
    for question in unanswerable:
        abstention_phrases = ("não informa", "não fornece", "não identifica", "não apresenta")
        assert any(
            phrase in question["expected_answer"].casefold() for phrase in abstention_phrases
        ), question["id"]
        assert question["expected_chunks"] == [], question["id"]
        assert question["supporting_excerpt"] == [], question["id"]
        assert question["unanswerable_detail"]
        assert question["unanswerable_detail"].casefold() not in original_text.casefold()
        assert question["chunk_assessment"]["status"] == "not_in_document"
        assert question["chunk_assessment"]["required_information_present"] is False
        for section in question["expected_section"].split("; "):
            assert section in headings, (question["id"], section)


def test_no_question_references_nonexistent_chunks() -> None:
    chunks = current_chunks()
    for question in load_dataset()["questions"]:
        missing = set(question["expected_chunks"]) - chunks.keys()
        assert not missing, (question["id"], sorted(missing))

from __future__ import annotations

import pytest

from app.evaluation.hybrid_sweep import (
    evaluate_hybrid_configurations,
    render_hybrid_sweep,
)
from app.evaluation.schemas import (
    ChunkRecord,
    DatasetChunking,
    DatasetQuestion,
    QADataset,
    RetrievedChunk,
)


class CachedTestRetriever:
    def __init__(self, results: dict[str, list[RetrievedChunk]]) -> None:
        self.results = results
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        self.calls.append((query, top_k))
        return self.results[query][:top_k]


def test_sweep_reuses_rankings_for_a_grid_and_renders_caveats() -> None:
    source = "policy.docx"
    chunks = [
        ChunkRecord(source=source, section="Pagamentos", chunk_index=0, content="pagamento pix", document_type="docx"),
        ChunkRecord(source=source, section="Entrega", chunk_index=1, content="prazo entrega", document_type="docx"),
        ChunkRecord(source=source, section="Entrega", chunk_index=2, content="transportadora", document_type="docx"),
    ]
    questions = [
        DatasetQuestion(
            id="pay",
            question="como pagar",
            expected_answer="Pix",
            expected_section="Pagamentos",
            expected_source=source,
            expected_chunks=[0],
            supporting_excerpt=["pagamento pix"],
            answerable=True,
        ),
        DatasetQuestion(
            id="delivery",
            question="prazo de entrega",
            expected_answer="prazo",
            expected_section="Entrega",
            expected_source=source,
            expected_chunks=[1],
            supporting_excerpt=["prazo entrega"],
            answerable=True,
        ),
        DatasetQuestion(
            id="unknown",
            question="produto ZX-9000",
            expected_answer="O documento não informa esse dado.",
            expected_section=None,
            expected_source=source,
            expected_chunks=[],
            supporting_excerpt=[],
            answerable=False,
            unanswerable_detail="modelo ZX-9000",
        ),
    ]
    dataset = QADataset(
        dataset_version=1,
        source=source,
        chunking=DatasetChunking(chunk_size_chars=100, overlap_chars=10),
        questions=questions,
    )

    def retrieved(index: int, score: float) -> RetrievedChunk:
        chunk = chunks[index]
        return RetrievedChunk(
            chunk_index=index,
            score=score,
            section=chunk.section,
            content=chunk.content,
            source=source,
            document_type="docx",
        )

    bm25 = CachedTestRetriever(
        {
            "como pagar": [retrieved(0, 3.0), retrieved(1, 1.0)],
            "prazo de entrega": [retrieved(2, 2.0), retrieved(1, 1.0)],
            "produto ZX-9000": [retrieved(2, 1.0)],
        }
    )
    vector = CachedTestRetriever(
        {
            "como pagar": [retrieved(1, 0.9), retrieved(0, 0.8)],
            "prazo de entrega": [retrieved(1, 0.9), retrieved(2, 0.7)],
            "produto ZX-9000": [retrieved(0, 0.5)],
        }
    )

    results = evaluate_hybrid_configurations(
        dataset,
        chunks,
        bm25,
        vector,
        rrf_k_values=[10, 60],
        bm25_candidate_k_values=[1, 2],
        vector_candidate_k_values=[1, 2],
    )

    assert len(results) == 8
    assert len(bm25.calls) == len(questions)
    assert len(vector.calls) == len(questions)
    assert bm25.calls[0][1] == vector.calls[0][1] == 2
    assert all(report.total_questions == 3 for _config, report in results)
    assert all(report.unanswerable_question_count == 1 for _config, report in results)
    markdown = render_hybrid_sweep(results)
    assert "Configurações testadas: 8" in markdown
    assert "pode causar overfitting" in markdown
    assert "Maior resultado observado nesta grade" in markdown


@pytest.mark.parametrize(
    ("values", "label"),
    [
        ({"rrf_k_values": []}, "rrf_k_values"),
        ({"rrf_k_values": [0]}, "rrf_k_values"),
        ({"bm25_candidate_k_values": [0]}, "bm25_candidate_k_values"),
    ],
)
def test_sweep_rejects_empty_or_nonpositive_parameters(values: dict, label: str) -> None:
    source = "policy.docx"
    question = DatasetQuestion(
        id="q1",
        question="pergunta",
        expected_answer="resposta",
        expected_section="Seção",
        expected_source=source,
        expected_chunks=[0],
        supporting_excerpt=["trecho"],
        answerable=True,
    )
    dataset = QADataset(
        dataset_version=1,
        source=source,
        chunking=DatasetChunking(chunk_size_chars=100, overlap_chars=10),
        questions=[question],
    )
    chunk = ChunkRecord(source=source, section="Seção", chunk_index=0, content="trecho", document_type="docx")
    hit = RetrievedChunk(chunk_index=0, score=1, section="Seção", content="trecho", source=source)
    common = {
        "rrf_k_values": [60],
        "bm25_candidate_k_values": [5],
        "vector_candidate_k_values": [5],
    }
    common.update(values)

    with pytest.raises(ValueError, match=label):
        evaluate_hybrid_configurations(
            dataset,
            [chunk],
            CachedTestRetriever({"pergunta": [hit]}),
            CachedTestRetriever({"pergunta": [hit]}),
            **common,
        )

from __future__ import annotations

from pathlib import Path

import pytest

from app.evaluation.comparison import render_comparison
from app.evaluation.evaluate import evaluate_dataset
from app.evaluation.hybrid import HybridRetriever
from app.evaluation import run as evaluation_run
from app.evaluation.loader import load_chunks, load_dataset
from app.evaluation.retrieval import BM25LexicalRetriever
from app.evaluation.schemas import (
    ChunkRecord,
    DatasetChunking,
    DatasetQuestion,
    QADataset,
    RetrievedChunk,
)


class FakeVectorRetriever:
    strategy_description = "Busca vetorial de teste"

    def __init__(self) -> None:
        self.dataset = load_dataset()
        self.chunk_collection = load_chunks()
        self.by_question = {question.question: question for question in self.dataset.questions}
        self.by_chunk = {chunk.chunk_index: chunk for chunk in self.chunk_collection.chunks}
        self.calls: list[tuple[str, int]] = []

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        self.calls.append((query, top_k))
        question = self.by_question[query]
        indexes = question.expected_chunks or [0]
        results = []
        for index in indexes[:top_k]:
            chunk = self.by_chunk[index]
            results.append(
                RetrievedChunk(
                    chunk_index=index,
                    score=0.9,
                    section=chunk.section,
                    content=chunk.content,
                    source=chunk.source,
                    document_type=chunk.document_type,
                    metadata={"vector_fixture": True},
                    chunk_id=f"fixture-{index}",
                    distance=0.1,
                )
            )
        return results


class FakeEmbeddingService:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FakeStore:
    count = 35


class RankedFixtureRetriever:
    def __init__(self, ranked: dict[str, list[int]], chunks: list[ChunkRecord], name: str) -> None:
        self.ranked = ranked
        self.chunks = {chunk.chunk_index: chunk for chunk in chunks}
        self.strategy_description = name

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        return [
            RetrievedChunk(
                chunk_index=index,
                score=float(top_k - rank),
                section=self.chunks[index].section,
                content=self.chunks[index].content,
                source=self.chunks[index].source,
                document_type=self.chunks[index].document_type,
            )
            for rank, index in enumerate(self.ranked[query][:top_k], start=1)
        ]


def test_hybrid_cli_evaluates_three_mechanisms_on_the_same_dataset(monkeypatch, capsys) -> None:
    vector = FakeVectorRetriever()
    service = FakeEmbeddingService()
    captured: dict[str, object] = {}

    monkeypatch.setattr(
        evaluation_run,
        "_open_vector_retriever",
        lambda: (FakeStore(), service, vector),
    )

    def capture_report(report, dataset, path):
        captured[report.strategy] = report
        captured["report_path"] = Path(path)
        return Path(path)

    def capture_comparison(bm25, dense, hybrid, *, path):
        captured["comparison_reports"] = (bm25, dense, hybrid)
        captured["comparison_path"] = Path(path)
        return Path(path)

    monkeypatch.setattr(evaluation_run, "write_report", capture_report)
    monkeypatch.setattr(evaluation_run, "write_comparison", capture_comparison)

    status = evaluation_run.main(
        [
            "--retriever",
            "hybrid",
            "--rrf-k",
            "20",
            "--bm25-candidate-k",
            "8",
            "--vector-candidate-k",
            "12",
        ]
    )

    assert status == 0
    assert len(vector.calls) == 80
    assert sum(top_k == 5 for _query, top_k in vector.calls) == 40
    assert sum(top_k == 12 for _query, top_k in vector.calls) == 40
    assert service.closed is True
    reports = captured["comparison_reports"]
    assert len(reports) == 3
    assert all(report.total_questions == 40 for report in reports)
    assert all(report.dataset_source == "Politicas_EcommerceKM_Completas (1).docx" for report in reports)
    assert reports[2].strategy.endswith("k=20, candidatos BM25=8, candidatos vetoriais=12. As pontuações originais não são somadas.")
    output = capsys.readouterr().out
    assert "Avaliações BM25, vetorial e híbrida concluídas" in output
    assert "Relatório híbrido:" in output


def test_hybrid_cli_sweep_requires_hybrid_mode_and_rejects_single_question(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        evaluation_run.main(["--sweep-hybrid"])
    assert exc.value.code == 2
    assert "requer --retriever hybrid" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        evaluation_run.main(["--retriever", "hybrid", "--sweep-hybrid", "--question", "pergunta"])
    assert exc.value.code == 2
    assert "não pode ser combinado com --question" in capsys.readouterr().err


def test_comparison_reports_winners_question_changes_and_unanswerable_count() -> None:
    source = "policy.docx"
    chunks = [
        ChunkRecord(source=source, section="Pagamento", chunk_index=0, content="pagamento A", document_type="docx"),
        ChunkRecord(source=source, section="Pagamento", chunk_index=1, content="pagamento B", document_type="docx"),
        ChunkRecord(source=source, section="Pagamento", chunk_index=2, content="pagamento C", document_type="docx"),
    ]
    questions = [
        DatasetQuestion(
            id="pay-a",
            question="pagamento pergunta A",
            expected_answer="A",
            expected_section="Pagamento",
            expected_source=source,
            expected_chunks=[0],
            supporting_excerpt=["pagamento A"],
            answerable=True,
        ),
        DatasetQuestion(
            id="pay-b",
            question="pagamento pergunta B",
            expected_answer="B",
            expected_section="Pagamento",
            expected_source=source,
            expected_chunks=[1],
            supporting_excerpt=["pagamento B"],
            answerable=True,
        ),
        DatasetQuestion(
            id="unknown",
            question="produto sem documento",
            expected_answer="Não informado",
            expected_section=None,
            expected_source=source,
            expected_chunks=[],
            supporting_excerpt=[],
            answerable=False,
            unanswerable_detail="produto ausente",
        ),
    ]
    dataset = QADataset(
        dataset_version=1,
        source=source,
        chunking=DatasetChunking(chunk_size_chars=100, overlap_chars=10),
        questions=questions,
    )
    bm25 = RankedFixtureRetriever(
        {
            "pagamento pergunta A": [0, 1, 2],
            "pagamento pergunta B": [2, 1, 0],
            "produto sem documento": [2, 1, 0],
        },
        chunks,
        "BM25 lexical",
    )
    vector = RankedFixtureRetriever(
        {
            "pagamento pergunta A": [1, 0, 2],
            "pagamento pergunta B": [1, 2, 0],
            "produto sem documento": [0, 2, 1],
        },
        chunks,
        "Busca vetorial",
    )
    bm25_report = evaluate_dataset(dataset, chunks, retriever=bm25)
    vector_report = evaluate_dataset(dataset, chunks, retriever=vector)
    hybrid_report = evaluate_dataset(
        dataset,
        chunks,
        retriever=HybridRetriever(bm25, vector, rrf_k=60, bm25_candidate_k=3, vector_candidate_k=3),
    )

    markdown = render_comparison(bm25_report, vector_report, hybrid_report)

    assert "Melhor Recall@1: Busca híbrida: 1.000" in markdown
    assert "Melhor Recall@5: BM25 lexical, Busca vetorial, Busca híbrida (empate): 1.000" in markdown
    assert "Melhor MRR: Busca híbrida: 1.000" in markdown
    assert "Todos esperados no top 5" in markdown
    assert "| RRF (BM25 + ChromaDB) | 2 | 1.000 | 1.000 | 1.000 | 1.000 | 0.333 | 0.200 | 1.000 | 2/2 | 2/2 |" in markdown
    assert "`pay-a`" in markdown and "`pay-b`" in markdown
    assert "## Resultados por seção" in markdown
    assert "híbrido: 1" in markdown

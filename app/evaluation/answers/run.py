from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, settings
from app.evaluation.answers.judge import OllamaAnswerJudge
from app.evaluation.answers.report import write_reports
from app.evaluation.answers.runner import (
    ResumeStateError,
    default_evaluation_config,
    evaluate_answer_dataset,
    write_checkpoint,
)
from app.evaluation.answers.schemas import AnswerEvaluationReport
from app.evaluation.loader import DEFAULT_DATASET_PATH, EvaluationInputError, load_dataset
from app.generation.ollama import OllamaChatService
from app.rag.factory import create_default_pipeline

logger = logging.getLogger(__name__)


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Avalia respostas geradas pelo pipeline RAG com as perguntas do dataset.",
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--output-dir", type=Path, default=Path("docs"))
    parser.add_argument(
        "--json-output",
        type=Path,
        default=Path("data/evaluation/answer_evaluation.json"),
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Falha se o JSON já existir; não remove nem substitui resultados existentes.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    pipeline = None
    judge_service = None
    preserved_ids: set[str] = set()
    try:
        dataset = load_dataset(args.dataset)
        pipeline = create_default_pipeline()
        judge_service = OllamaChatService(
            model=settings.answer_judge_model,
            timeout_seconds=settings.answer_judge_timeout_seconds,
            temperature=settings.answer_judge_temperature,
            max_tokens=settings.answer_judge_max_tokens,
        )
        judge = OllamaAnswerJudge(judge_service)
        config = default_evaluation_config(pipeline, judge)
        checkpoint_path = args.json_output.expanduser()
        if not checkpoint_path.is_absolute():
            checkpoint_path = PROJECT_ROOT / checkpoint_path
        checkpoint_path = checkpoint_path.resolve()
        try:
            checkpoint_path.relative_to(PROJECT_ROOT.resolve())
        except ValueError as exc:
            raise ResumeStateError("O JSON de avaliação precisa ficar dentro do workspace") from exc

        existing_report = None
        if checkpoint_path.exists():
            if args.no_resume:
                raise ResumeStateError(
                    f"Checkpoint já existe em {checkpoint_path}; removê-lo ou sobrescrevê-lo não foi autorizado pelo comando."
                )
            try:
                existing_report = AnswerEvaluationReport.model_validate_json(
                    checkpoint_path.read_text(encoding="utf-8")
                )
            except (OSError, ValidationError, ValueError) as exc:
                raise ResumeStateError(
                    f"Checkpoint existente inválido; foi preservado sem sobrescrita: {checkpoint_path}"
                ) from exc

        if existing_report is not None:
            complete_ids = {
                item.question_id
                for item in existing_report.questions
                if item.generated_answer is not None
                and item.abstained is not None
                and item.judge_assessment is not None
            }
            preserved_ids = complete_ids
            pending_ids = [question.id for question in dataset.questions if question.id not in complete_ids]
            print(
                f"Retomada segura: {len(complete_ids)} perguntas completas preservadas; "
                f"{len(pending_ids)} pendentes serão processadas."
            )
            if pending_ids:
                print("Pendentes: " + ", ".join(pending_ids))

        def progress(index: int, total: int, item) -> None:
            if item.question_id in preserved_ids:
                print(f"[{index}/{total}] {item.question_id}: resultado existente preservado", flush=True)
                return
            status = []
            if item.generation_error:
                status.append(f"geração={item.generation_error}")
            if item.judge_error:
                status.append(f"juiz={item.judge_error}")
            timing = f"geração {item.generation_seconds:.1f}s"
            if item.judge_seconds is not None:
                timing += f", juiz {item.judge_seconds:.1f}s"
            suffix = f" ({'; '.join(status)})" if status else ""
            print(f"[{index}/{total}] {item.question_id}: {timing}{suffix}", flush=True)

        report = evaluate_answer_dataset(
            dataset,
            pipeline,
            judge,
            config=config,
            existing_report=existing_report,
            progress_callback=progress,
            checkpoint_callback=lambda checkpoint: write_checkpoint(checkpoint, checkpoint_path),
        )
        markdown_paths, json_path = write_reports(
            report,
            output_dir=args.output_dir,
            json_path=args.json_output,
        )
    except EvaluationInputError as exc:
        print(f"Erro no dataset: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        logger.error("Avaliação de respostas falhou (%s)", type(exc).__name__)
        print(
            "Não foi possível concluir a avaliação. Verifique Ollama, modelos, chunks, "
            "índice vetorial e caminhos de saída.",
            file=sys.stderr,
        )
        return 2
    finally:
        if judge_service is not None:
            judge_service.close()
        if pipeline is not None:
            pipeline.close()

    metrics = report.metrics
    print(f"Avaliação concluída: {metrics.total_questions} perguntas.")
    print(
        f"Gerações: {metrics.completed_generations}; erros: {metrics.generation_errors}; "
        f"juízos concluídos: {metrics.completed_judgements}; erros: {metrics.judge_errors}."
    )
    print(
        f"Abstenção — precisão: {metrics.abstention_precision}; recall: {metrics.abstention_recall}; "
        f"F1: {metrics.abstention_f1}."
    )
    print(f"Resumo: {markdown_paths[0]}")
    print(f"Dados estruturados: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

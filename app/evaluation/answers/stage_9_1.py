from __future__ import annotations

import logging
import sys
from pathlib import Path

from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, settings
from app.evaluation.answers.judge import OllamaAnswerJudge
from app.evaluation.answers.report import write_stage_9_1_comparison
from app.evaluation.answers.runner import (
    ResumeStateError,
    default_evaluation_config,
    evaluate_answer_dataset,
    write_checkpoint,
)
from app.evaluation.answers.schemas import AnswerEvaluationReport
from app.evaluation.loader import EvaluationInputError, load_dataset
from app.evaluation.schemas import QADataset
from app.generation.ollama import OllamaChatService
from app.rag.factory import create_default_pipeline

logger = logging.getLogger(__name__)

TARGET_QUESTION_IDS = (
    "warranty-noanswer-01",
    "tracking-noanswer-01",
    "payment-provider-noanswer-01",
    "shipping-noanswer-01",
    "refund-03",
)
BASELINE_PATH = PROJECT_ROOT / "data" / "evaluation" / "answer_evaluation.json"
CHECKPOINT_PATH = PROJECT_ROOT / "data" / "evaluation" / "answer_evaluation_stage_9_1.json"


def _load_report(path: Path) -> AnswerEvaluationReport:
    try:
        return AnswerEvaluationReport.model_validate_json(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ResumeStateError(f"Checkpoint obrigatÃ³rio nÃ£o encontrado: {path}") from exc
    except (OSError, UnicodeError, ValidationError, ValueError) as exc:
        raise ResumeStateError(f"Checkpoint invÃ¡lido; foi preservado sem alteraÃ§Ãµes: {path}") from exc


def select_stage_9_1_questions(dataset: QADataset) -> QADataset:
    by_id = {question.id: question for question in dataset.questions}
    missing = set(TARGET_QUESTION_IDS) - set(by_id)
    if missing:
        raise EvaluationInputError(f"Dataset nÃ£o contÃ©m perguntas-alvo: {sorted(missing)}")
    if any(by_id[question_id].answerable for question_id in TARGET_QUESTION_IDS[:4]):
        raise EvaluationInputError("As quatro perguntas de ausÃªncia documental precisam estar marcadas como nÃ£o respondÃ­veis")
    if not by_id[TARGET_QUESTION_IDS[4]].answerable:
        raise EvaluationInputError("refund-03 precisa ser uma pergunta respondÃ­vel")
    return dataset.model_copy(
        update={"questions": [by_id[question_id] for question_id in TARGET_QUESTION_IDS]}
    )


def main() -> int:
    pipeline = None
    judge_service = None
    try:
        baseline = _load_report(BASELINE_PATH)
        source_dataset = load_dataset()
        dataset = select_stage_9_1_questions(source_dataset)
        baseline_by_id = {item.question_id for item in baseline.questions}
        if baseline.dataset_source != dataset.source or not set(TARGET_QUESTION_IDS) <= baseline_by_id:
            raise ResumeStateError("O checkpoint integral da Etapa 9 nÃ£o corresponde ao dataset atual ou nÃ£o contÃ©m os cinco casos-alvo")

        pipeline = create_default_pipeline()
        judge_service = OllamaChatService(
            model=settings.answer_judge_model,
            timeout_seconds=settings.answer_judge_timeout_seconds,
            temperature=settings.answer_judge_temperature,
            max_tokens=settings.answer_judge_max_tokens,
        )
        judge = OllamaAnswerJudge(judge_service)
        config = default_evaluation_config(pipeline, judge)
        existing = _load_report(CHECKPOINT_PATH) if CHECKPOINT_PATH.exists() else None

        def progress(index: int, total: int, item) -> None:
            if item.generation_error:
                outcome = f"erro de geraÃ§Ã£o: {item.generation_error}"
            elif item.judge_error:
                outcome = f"erro do juiz: {item.judge_error}"
            else:
                outcome = f"{item.response_status}, abstained={item.abstained}"
            print(f"[{index}/{total}] {item.question_id}: {outcome}", flush=True)

        report = evaluate_answer_dataset(
            dataset,
            pipeline,
            judge,
            config=config,
            existing_report=existing,
            progress_callback=progress,
            checkpoint_callback=lambda checkpoint: write_checkpoint(checkpoint, CHECKPOINT_PATH),
        )
        json_path, markdown_path = write_stage_9_1_comparison(baseline, report)
    except (EvaluationInputError, ResumeStateError) as exc:
        print(f"AvaliaÃ§Ã£o direcionada nÃ£o iniciada: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        logger.exception("Falha na avaliaÃ§Ã£o direcionada (%s)", type(exc).__name__)
        print("NÃ£o foi possÃ­vel concluir a avaliaÃ§Ã£o direcionada. Confira Ollama, modelos e Ã­ndice.", file=sys.stderr)
        return 2
    finally:
        if judge_service is not None:
            judge_service.close()
        if pipeline is not None:
            pipeline.close()

    metrics = report.metrics
    print(
        f"ConcluÃ­das {metrics.completed_generations}/{metrics.total_questions} geraÃ§Ãµes e "
        f"{metrics.completed_judgements}/{metrics.total_questions} avaliaÃ§Ãµes do juiz; "
        f"falhas de geraÃ§Ã£o={metrics.generation_errors}, falhas do juiz={metrics.judge_errors}."
    )
    print(f"Checkpoint direcionado: {json_path}")
    print(f"ComparaÃ§Ã£o: {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

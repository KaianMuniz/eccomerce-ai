from __future__ import annotations

import json

from pydantic import ValidationError

from app.evaluation.answers.schemas import AnswerJudgeAssessment
from app.evaluation.schemas import DatasetQuestion
from app.generation.exceptions import GenerationError
from app.generation.ollama import OllamaChatService
from app.rag.schemas import RAGAnswer

JUDGE_RUBRIC_VERSION = "1.0"

JUDGE_SYSTEM_PROMPT = """Você é um avaliador de respostas de um RAG para políticas de e-commerce.

Avalie somente com base no contexto documental recebido e nos critérios de resposta esperada. Não use conhecimento externo, memória do modelo, legislação ou conhecimento geral como evidência. A resposta esperada é um critério de comparação, mas confira se o contexto enviado sustenta os fatos. Quando houver afirmações jurídicas ou demonstrativas no documento, avalie apenas se a resposta reproduz corretamente o que o documento diz; não declare validade jurídica real.

Dê notas inteiras de 1 a 5 e justifique separadamente cada dimensão:
- correção: fatos, prazos, valores, regras e condições em comparação com os critérios e o contexto;
- fidelidade: se as afirmações da resposta são sustentadas pelos chunks enviados, sem informação inventada ou conhecimento externo;
- completude: se incluiu elementos importantes dos critérios, sem omissões relevantes;
- suporte das citações: se as referências citadas foram enviadas e sustentam as afirmações, sem referências desnecessárias.

Escala: 1 = incorreto/sem suporte; 2 = problemas graves; 3 = parcialmente correto ou incompleto; 4 = correto com pequena ressalva; 5 = correto, completo e sustentado. Para pergunta não respondível, uma abstenção correta pode receber nota alta; uma resposta inventada deve receber nota baixa. A presença de uma referência não prova fidelidade semântica. Se a resposta for uma abstenção e não citar chunks, isso não é, por si só, falha de citação.

Liste literalmente as afirmações não sustentadas, as informações esperadas omitidas e as citações desnecessárias quando existirem. Use listas vazias quando não houver ocorrências. Para manter a saída completa, limite cada justificativa a uma frase curta de até 12 palavras e o resumo a até 12 palavras. As justificativas ainda precisam apontar evidência ou omissão concreta. Retorne somente JSON compatível com o esquema fornecido e inclua justificativa separada para cada nota."""


class AnswerJudgeError(RuntimeError):
    """Falha ao avaliar uma resposta ou validar o resultado estruturado do juiz."""


class OllamaAnswerJudge:
    """Judge de respostas com contrato e prompt próprios, separado do gerador RAG."""

    def __init__(self, service: OllamaChatService) -> None:
        self.service = service
        self.model = service.model

    @staticmethod
    def _source_payload(source) -> dict[str, str | int | None]:
        # The judge needs documentary evidence and stable citation identity, not
        # vector hashes, embedding names, scores, or internal RRF diagnostics.
        payload: dict[str, str | int | None] = {
            "source_id": source.source_id,
            "source": source.source,
            "chunk_index": source.chunk_index,
            "section": source.section,
        }
        if hasattr(source, "content"):
            payload["content"] = source.content
        return payload

    def evaluate(
        self,
        question: DatasetQuestion,
        answer: RAGAnswer,
    ) -> AnswerJudgeAssessment:
        payload = {
            "question": question.question,
            "answerable_by_document": question.answerable,
            "expected_answer_or_criteria": question.expected_answer,
            "expected_section": question.expected_section,
            "supporting_excerpts_from_dataset": question.supporting_excerpt,
            "generated_answer": answer.answer,
            "model_abstained": answer.abstained,
            "response_status": answer.response_status,
            "context_sources_sent_to_generator": [
                self._source_payload(source) for source in answer.context_sources
            ],
            "sources_cited_by_generator": [
                self._source_payload(source) for source in answer.references
            ],
            "pipeline_citation_validation_passed": answer.citation_validation_passed,
            "pipeline_citation_validation_issue": answer.citation_validation_issue,
        }
        try:
            raw_output = self.service.chat(
                JUDGE_SYSTEM_PROMPT,
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                format_schema=AnswerJudgeAssessment.model_json_schema(),
            )
        except GenerationError as exc:
            raise AnswerJudgeError("O juiz local não conseguiu avaliar a resposta.") from exc

        try:
            return AnswerJudgeAssessment.model_validate_json(raw_output)
        except (ValidationError, ValueError, TypeError) as exc:
            raise AnswerJudgeError(
                "O juiz não retornou notas e justificativas no formato estruturado esperado."
            ) from exc

    def close(self) -> None:
        self.service.close()

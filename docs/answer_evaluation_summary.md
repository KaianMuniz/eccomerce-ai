# Avaliação de respostas RAG — resumo

- Execução: `2026-12-23T09:37:43-03:00`
- Dataset: `Politicas_EcommerceKM_Completas (1).docx` (40 perguntas)
- Gerações concluídas: 40; erros de geração: 0
- Avaliações do juiz concluídas: 40; erros do juiz: 0
- URL Ollama: `http://localhost:11434`
- Recuperação: Reciprocal Rank Fusion (RRF) de BM25 lexical e busca vetorial ChromaDB/Ollama; k=60, candidatos BM25=10, candidatos vetoriais=10. As pontuações originais não são somadas.
- Embeddings: `qwen3-embedding:0.6b`
- Geração: `qwen3.5:4b`, temperatura 0.1, máximo 512 tokens, timeout 180.0s
- Contexto: top 10; até 5 chunks / 10000 caracteres
- RRF: k=60; candidatos BM25=10; vetorial=10
- Juiz: `qwen3.5:4b`, temperatura 0.0, máximo 700 tokens, timeout 180.0s; rubrica 1.0

## Métricas gerais

| Métrica | Valor |
|---|---:|
| Perguntas respondíveis | 36 |
| Perguntas sem resposta documental | 4 |
| Tempo médio de geração | 5.97 s |
| Tempo médio do juiz | 6.91 s |
| Correção média (juiz, 1–5) | 5.00/5 |
| Fidelidade média (juiz, 1–5) | 5.00/5 |
| Completude média (juiz, 1–5) | 5.00/5 |
| Suporte das citações (juiz, 1–5) | 5.00/5 |
| Afirmações não sustentadas listadas pelo juiz | 0 |
| Itens de resposta esperada omitidos | 0 |
| Sinalizações de conhecimento externo | 0 |
| Erros de validação de citações | 0 |

As notas do juiz são avaliações heurísticas, não verdade absoluta. O juiz usa o mesmo contexto enviado ao gerador e não pode usar conhecimento externo. Geração e juiz usam o mesmo nome de modelo; isso pode introduzir viés de autoavaliação e concordância.

## Relatórios detalhados

- [Abstenção](answer_evaluation_abstention.md)
- [Correção e fidelidade](answer_evaluation_quality.md)
- [Citações](answer_evaluation_citations.md)
- [Perguntas individuais](answer_evaluation_questions.md)

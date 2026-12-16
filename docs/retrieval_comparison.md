# Comparação de mecanismos de recuperação

- Dataset: `Politicas_EcommerceKM_Completas (1).docx` (40 perguntas)
- Chunks: 35
- BM25 executado em: `2026-12-15T02:51:49-03:00`
- Vetorial executado em: `2026-12-15T02:51:49-03:00`

Métricas calculadas somente nas perguntas respondíveis. Perguntas sem resposta documental ficam fora dos cálculos e não são consideradas falhas de recuperação. As duas linhas usam os mesmos chunks e o mesmo conjunto de perguntas; o valor de K é 5.

| Retriever | Respondíveis | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 lexical | 36 | 0.806 | 0.944 | 0.972 | 0.806 | 0.324 | 0.206 | 0.884 |
| ChromaDB + Ollama | 36 | 0.722 | 0.944 | 0.944 | 0.750 | 0.333 | 0.200 | 0.833 |

## Perguntas com múltiplos chunks esperados

| Retriever | N | Recall@1 | Recall@3 | Recall@5 | MRR | Todos os chunks no top 5 |
|---|---:|---:|---:|---:|---:|---:|
| BM25 lexical | 2 | 0.000 | 0.500 | 1.000 | 0.500 | 2 |
| ChromaDB + Ollama | 2 | 0.500 | 1.000 | 1.000 | 1.000 | 2 |

## Perguntas sem resposta documental

BM25: 4; vetorial: 4. Estes itens são mostrados nos relatórios individuais, sem métrica de relevância porque não têm chunks-ouro.

## Limitações da comparação

BM25 é busca lexical, enquanto o retriever vetorial compara embeddings gerados localmente pelo modelo configurado e distância cosseno. A comparação mede a recuperação de chunks esperados; não mede qualidade de respostas geradas. Os resultados dependem da versão do modelo, dos chunks e dos parâmetros documentados nos relatórios individuais.

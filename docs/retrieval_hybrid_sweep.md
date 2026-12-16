# Varredura de parâmetros da busca híbrida

- Executado em: `2026-12-16T06:07:55-03:00`
- Dataset: `Politicas_EcommerceKM_Completas (1).docx` (40 perguntas)
- Chunks: 35; K final: 5
- Configurações testadas: 27
- Rankings BM25 e vetoriais foram calculados uma vez por pergunta e reutilizados em todas as combinações.

As configurações abaixo são exploratórias: escolher parâmetros pela maior métrica neste mesmo conjunto de 40 perguntas pode causar overfitting. Valide qualquer escolha em perguntas novas antes de adotá-la.

A ordenação usa Recall@5, depois MRR e Recall@1; ela serve para inspecionar a grade, não como seleção automática de parâmetros de produção.

| # | RRF k | Candidatos BM25 | Candidatos vetoriais | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | Todos os esperados no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 20 | 5 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 2 | 20 | 10 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 3 | 20 | 10 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 4 | 20 | 20 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 5 | 20 | 20 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 6 | 60 | 5 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 7 | 60 | 10 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 8 | 60 | 10 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 9 | 60 | 20 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 10 | 60 | 20 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 11 | 100 | 5 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 12 | 100 | 10 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 13 | 100 | 10 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 14 | 100 | 20 | 10 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 15 | 100 | 20 | 20 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 |
| 16 | 20 | 10 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 17 | 20 | 20 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 18 | 60 | 10 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 19 | 60 | 20 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 20 | 100 | 10 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 21 | 100 | 20 | 5 | 0.861 | 0.972 | 0.972 | 0.889 | 0.343 | 0.206 | 0.921 | 35/36 |
| 22 | 20 | 5 | 5 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |
| 23 | 20 | 5 | 20 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |
| 24 | 60 | 5 | 5 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |
| 25 | 60 | 5 | 20 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |
| 26 | 100 | 5 | 5 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |
| 27 | 100 | 5 | 20 | 0.861 | 0.944 | 0.972 | 0.889 | 0.333 | 0.206 | 0.919 | 35/36 |

## Maior resultado observado nesta grade

15 configuração(ões) empataram em Recall@5, MRR e Recall@1; a primeira linha é apenas a ordem determinística da tabela, não um vencedor único.
RRF k=20, candidatos BM25=5, candidatos vetoriais=10: Recall@1 0.861, Recall@5 1.000, MRR 0.925. Este resultado não é uma estimativa independente; não foi usado para alterar o dataset.

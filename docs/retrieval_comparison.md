# Comparação de mecanismos de recuperação

- Dataset: `Politicas_EcommerceKM_Completas (1).docx` (40 perguntas)
- Chunks: 35; top K: 5
- BM25 executado em: `2026-12-16T06:04:47-03:00`
- Vetorial executado em: `2026-12-16T06:06:13-03:00`
- Híbrido executado em: `2026-12-16T06:06:51-03:00`

Métricas de ranking são calculadas somente para perguntas respondíveis. As perguntas sem resposta documental ficam fora dessas métricas e são apresentadas separadamente. As execuções comparadas usam o mesmo dataset, chunks e top K.

| Retriever | Respondíveis | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 esperado no top 5 | Todos esperados no top 5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BM25 lexical | 36 | 0.806 | 0.944 | 0.972 | 0.806 | 0.324 | 0.206 | 0.884 | 35/36 | 35/36 |
| ChromaDB + Ollama | 36 | 0.722 | 0.944 | 0.944 | 0.750 | 0.333 | 0.200 | 0.833 | 34/36 | 34/36 |
| RRF (BM25 + ChromaDB) | 36 | 0.861 | 0.944 | 1.000 | 0.889 | 0.333 | 0.211 | 0.925 | 36/36 | 36/36 |

## Melhores resultados gerais

- Melhor Recall@1: Busca híbrida: 0.861
- Melhor Recall@5: Busca híbrida: 1.000
- Melhor MRR: Busca híbrida: 0.925

## Perguntas com múltiplos chunks esperados

| Retriever | N | Recall@1 | Recall@3 | Recall@5 | MRR | Todos os chunks no top 5 |
|---|---:|---:|---:|---:|---:|---:|
| BM25 lexical | 2 | 0.000 | 0.500 | 1.000 | 0.500 | 2 |
| Busca vetorial | 2 | 0.500 | 1.000 | 1.000 | 1.000 | 2 |
| Busca híbrida | 2 | 0.500 | 1.000 | 1.000 | 1.000 | 2 |

## Perguntas que melhoraram ou pioraram com o híbrido

A comparação individual considera Recall@5 e MRR: melhor/pior significa dominância nos dois indicadores ou melhora/piora em um com empate no outro; `misto` indica trade-off.

| ID | BM25 R@5 / MRR | Vetorial R@5 / MRR | Híbrido R@5 / MRR | Híbrido vs BM25 | Híbrido vs vetorial |
|---|---|---|---|---|---|
| `pay-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `pay-02` | 1.000 / 1.000 | 1.000 / 0.500 | 1.000 / 1.000 | igual | melhor |
| `pay-03` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `delivery-01` | 0.000 / 0.000 | 1.000 / 0.333 | 1.000 / 0.250 | melhor | pior |
| `delivery-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `delivery-03` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `delivery-04` | 1.000 / 1.000 | 1.000 / 0.500 | 1.000 / 1.000 | igual | melhor |
| `delivery-05` | 1.000 / 1.000 | 1.000 / 0.500 | 1.000 / 1.000 | igual | melhor |
| `delivery-06` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `cancel-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `cancel-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `cancel-03` | 1.000 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | melhor | igual |
| `regret-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `regret-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `returns-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `returns-02` | 1.000 / 1.000 | 0.000 / 0.000 | 1.000 / 1.000 | igual | melhor |
| `returns-03` | 1.000 / 1.000 | 1.000 / 0.500 | 1.000 / 1.000 | igual | melhor |
| `exchange-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `exchange-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `refund-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `refund-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `refund-03` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `warranty-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `warranty-02` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `support-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `privacy-01` | 1.000 / 0.500 | 1.000 / 0.333 | 1.000 / 0.500 | igual | melhor |
| `privacy-02` | 1.000 / 0.500 | 1.000 / 0.333 | 1.000 / 0.333 | pior | igual |
| `privacy-03` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `privacy-04` | 1.000 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | melhor | igual |
| `cookies-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `security-01` | 1.000 / 0.333 | 0.000 / 0.000 | 1.000 / 0.200 | pior | melhor |
| `marketing-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `products-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `coupons-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `checkout-01` | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | igual | igual |
| `regret-refund-01` | 1.000 / 0.500 | 1.000 / 1.000 | 1.000 / 1.000 | melhor | igual |

Melhorou frente a ambos: nenhuma.
Piorou frente a ambos: nenhuma.
Melhorou/piorou frente a BM25: `delivery-01`, `cancel-03`, `privacy-04`, `regret-refund-01` / `privacy-02`, `security-01`.
Melhorou/piorou frente à busca vetorial: `pay-02`, `delivery-04`, `delivery-05`, `returns-02`, `returns-03`, `privacy-01`, `security-01` / `delivery-01`.

### Problemas de recuperação observados nas linhas de base

Consideram-se problemas anteriores as perguntas em que BM25 ou vetorial não encontrou nenhum chunk esperado no top 5. A resolução aqui significa apenas que o híbrido encontrou pelo menos um chunk esperado no top 5; isso não implica resposta gerada correta.
- Resolvidos pelo híbrido: `delivery-01`, `returns-02`, `security-01`.
- Ainda sem chunk esperado no top 5: nenhum.

## Resultados por seção

Recall@5 médio por seção respondível; em empates, todos os mecanismos são mostrados.

| Seção | N | BM25 R@5 | Vetorial R@5 | Híbrido R@5 | Melhor na seção |
|---|---:|---:|---:|---:|---|
| 10. CANCELAMENTO DO PEDIDO | 2 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 10. CANCELAMENTO DO PEDIDO; 13. REEMBOLSOS E ESTORNOS | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 11. DIREITO DE ARREPENDIMENTO | 2 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 11. DIREITO DE ARREPENDIMENTO; 13. REEMBOLSOS E ESTORNOS | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 12. TROCAS, DEVOLUÇÕES E PRODUTOS COM DEFEITO | 5 | 1.000 | 0.800 | 1.000 | BM25, Híbrido |
| 13. REEMBOLSOS E ESTORNOS | 3 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 14. GARANTIA LEGAL E GARANTIA DO FABRICANTE | 2 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 15. ATENDIMENTO AO CLIENTE | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 16. POLÍTICA DE PRIVACIDADE E PROTEÇÃO DE DADOS | 4 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 17. COOKIES E TECNOLOGIAS SEMELHANTES | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 18. SEGURANÇA DA INFORMAÇÃO | 1 | 1.000 | 0.000 | 1.000 | BM25, Híbrido |
| 23. COMUNICAÇÕES E MARKETING | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 4. PRODUTOS, DESCRIÇÕES, IMAGENS E ESTOQUE | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 5. PREÇOS, OFERTAS E CUPONS | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 6. CARRINHO, CHECKOUT E CONFIRMAÇÃO | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 7. FORMAS DE PAGAMENTO E ANÁLISE | 3 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |
| 8. FRETE, REGIÕES E PRAZOS DE ENTREGA | 5 | 0.800 | 1.000 | 1.000 | Vetorial, Híbrido |
| 9. ATRASO, EXTRAVIO, AVARIA OU ITEM FALTANTE | 1 | 1.000 | 1.000 | 1.000 | BM25, Vetorial, Híbrido |

## Perguntas sem resposta documental

BM25: 4; vetorial: 4; híbrido: 4. Não há chunks-ouro e esses itens não entram nas métricas de recuperação. A busca híbrida não implementa abstenção; consulte os resultados por pergunta no relatório individual para ver os chunks que ainda são retornados.

## Interpretação e limites

BM25 usa correspondência lexical; a busca vetorial usa embeddings locais e distância cosseno; o híbrido combina somente as posições dos dois rankings com RRF e não soma scores em escalas diferentes. Os resultados medem recuperação de chunks, não qualidade de respostas geradas.
A avaliação contém 40 perguntas e serve para comparação exploratória. Evite escolher parâmetros RRF apenas pela melhor pontuação neste dataset; valide-os também em perguntas novas.

# Avaliação da recuperação de chunks

- Executado em: `2026-12-14T20:24:32-03:00` (horário local, ISO-8601)
- Fonte: `Politicas_EcommerceKM_Completas (1).docx`
- Perguntas avaliadas: **40**
- Chunks no corpus: **35**
- Top K por pergunta: **5**

## Estratégia

BM25 lexical local (k1=1.5, b=0.75): tokeniza palavras, normaliza caixa e acentos, remove uma lista curta de stopwords em português e ranqueia por frequência/informatividade dos termos. Não usa embeddings nem representa busca semântica.

A interface de recuperação é isolada em `Retriever`; no futuro outro adaptador poderá usar ChromaDB mantendo o formato de resultados e as mesmas métricas. Esta execução não simula embeddings nem gera respostas.

## Métricas

Métricas de ranking são calculadas somente para perguntas respondíveis, pois perguntas sem chunks-ouro não têm recuperação correta definida. Recall@K divide os chunks-ouro encontrados em K pelo total de chunks-ouro da pergunta. Precision@K divide os relevantes recuperados por K. MRR é a média do inverso da posição do primeiro chunk relevante. Contagens de sucesso usam o top 5.

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 36 | 0.806 (80.6%) | 0.944 (94.4%) | 0.972 (97.2%) | 0.806 (80.6%) | 0.324 (32.4%) | 0.206 (20.6%) | 0.884 (88.4%) | 35 | 35 |

### Perguntas respondíveis com múltiplos chunks

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.000 (0.0%) | 0.500 (50.0%) | 1.000 (100.0%) | 0.000 (0.0%) | 0.333 (33.3%) | 0.400 (40.0%) | 0.500 (50.0%) | 2 | 2 |

## Perguntas sem resposta documental

Foram avaliadas **4** perguntas marcadas como não respondíveis no dataset. Elas não entram nas métricas de recuperação nem contam como erro: não há chunks-ouro para comparar. A busca lexical ainda pode retornar chunks com termos coincidentes; esse resultado não demonstra que a resposta esteja no documento nem que o sistema reconheça a necessidade de abstenção.

| ID | Detalhe não coberto | Chunks retornados (sem julgamento de acerto) |
|---|---|---|
| `warranty-noanswer-01` | ZX-9000 | 18, 16, 6, 10, 15 |
| `tracking-noanswer-01` | URL exata da página de rastreamento e código individual do pedido | 11, 18, 2, 8, 9 |
| `payment-provider-noanswer-01` | nome do prestador de pagamento | 9, 21, 20, 2, 17 |
| `shipping-noanswer-01` | valor do frete para o CEP 01311-000 | 10, 2, 32, 0, 11 |

## Resultados por pergunta

Posições são 1-based; `—` indica que nenhum chunk-ouro apareceu no top K. Para perguntas sem resposta, chunks-ouro, posições e julgamento de completude são N/A.

| ID | Pergunta | Respondível | Chunks esperados | Chunks recuperados (posição, score) | Posição dos esperados | Todos encontrados? |
|---|---|:---:|---|---|---|:---:|
| `pay-01` | Quais formas de pagamento a política informa que a loja aceita? | sim | 9 | 9 (#1, 6.791), 16 (#2, 4.365), 21 (#3, 3.142), 20 (#4, 3.053), 24 (#5, 2.450) | 9: #1 | sim |
| `pay-02` | Qual é o limite de parcelas e o valor mínimo por parcela no cartão? Há juros na condição demonstrativa? | sim | 9 | 9 (#1, 10.847), 33 (#2, 8.211), 20 (#3, 3.468), 15 (#4, 3.255), 16 (#5, 2.915) | 9: #1 | sim |
| `pay-03` | Em quanto tempo devem ser pagos pedidos por Pix e boletos? | sim | 9 | 9 (#1, 11.237), 5 (#2, 4.957), 14 (#3, 4.506), 20 (#4, 3.290), 13 (#5, 3.235) | 9: #1 | sim |
| `delivery-01` | Onde a loja entrega e quais operadores logísticos menciona? | sim | 10 | 29 (#1, 8.025), 12 (#2, 3.083), 11 (#3, 2.447), 3 (#4, 1.896), 33 (#5, 1.824) | 10: — | não |
| `delivery-02` | A partir de qual valor há frete econômico gratuito e em quais localidades? | sim | 10 | 10 (#1, 12.941), 33 (#2, 5.836), 15 (#3, 2.380), 16 (#4, 2.333), 1 (#5, 1.611) | 10: #1 | sim |
| `delivery-03` | Quais são os prazos de postagem e de transporte estimados por região? | sim | 10 | 10 (#1, 7.665), 11 (#2, 3.268), 1 (#3, 2.476), 33 (#4, 2.255), 12 (#5, 2.250) | 10: #1 | sim |
| `delivery-04` | A partir de quando os prazos de entrega são contados e finais de semana entram na contagem? | sim | 10 | 10 (#1, 13.743), 11 (#2, 12.351), 15 (#3, 5.519), 33 (#4, 4.079), 12 (#5, 2.582) | 10: #1 | sim |
| `delivery-05` | Quantas tentativas de entrega podem ser feitas e o que pode acontecer se não houver recebedor? | sim | 11 | 11 (#1, 9.098), 15 (#2, 6.814), 24 (#3, 5.666), 6 (#4, 5.335), 33 (#5, 3.794) | 11: #1 | sim |
| `delivery-06` | O que devo fazer se a entrega ultrapassar o prazo informado? | sim | 12 | 12 (#1, 8.758), 11 (#2, 4.951), 10 (#3, 4.947), 15 (#4, 3.070), 33 (#5, 2.788) | 12: #1 | sim |
| `cancel-01` | Por quais meios posso solicitar o cancelamento de um pedido? | sim | 13 | 13 (#1, 6.919), 30 (#2, 6.192), 3 (#3, 3.098), 22 (#4, 2.998), 31 (#5, 2.926) | 13: #1 | sim |
| `cancel-02` | Para quais status é permitido cancelar diretamente pela conta na implementação demonstrativa? | sim | 13 | 13 (#1, 13.266), 20 (#2, 5.551), 17 (#3, 3.201), 5 (#4, 3.155), 6 (#5, 2.766) | 13: #1 | sim |
| `cancel-03` | Depois de confirmado um cancelamento pago, por qual meio começa a restituição? | sim | 13, 17 | 15 (#1, 6.615), 13 (#2, 6.603), 16 (#3, 5.628), 17 (#4, 5.306), 30 (#5, 2.241) | 13: #2, 17: #4 | sim |
| `regret-01` | Qual é o prazo indicado para desistir de uma compra pela internet e quando ele é contado? | sim | 14 | 14 (#1, 10.339), 10 (#2, 4.179), 7 (#3, 3.969), 25 (#4, 2.908), 3 (#5, 2.320) | 14: #1 | sim |
| `regret-02` | Como posso pedir o arrependimento e há custo de devolução ou necessidade de justificar? | sim | 14 | 14 (#1, 9.149), 17 (#2, 4.644), 15 (#3, 3.065), 20 (#4, 2.344), 5 (#5, 2.266) | 14: #1 | sim |
| `returns-01` | Que informações devo fornecer ao solicitar troca ou devolução? | sim | 15 | 15 (#1, 5.145), 22 (#2, 4.481), 16 (#3, 3.598), 14 (#4, 3.557), 17 (#5, 3.009) | 15: #1 | sim |
| `returns-02` | Quais prazos a política menciona para reclamar de vícios aparentes e ocultos? | sim | 15 | 15 (#1, 9.451), 16 (#2, 4.365), 21 (#3, 2.771), 22 (#4, 2.717), 24 (#5, 2.159) | 15: #1 | sim |
| `returns-03` | Quais alternativas a política descreve se um vício não for resolvido no prazo legal? | sim | 15 | 15 (#1, 13.757), 16 (#2, 10.765), 18 (#3, 4.639), 14 (#4, 4.209), 4 (#5, 4.028) | 15: #1 | sim |
| `exchange-01` | Qual é o prazo e quais condições são exigidas para troca por preferência pessoal? | sim | 16 | 16 (#1, 12.997), 33 (#2, 6.729), 15 (#3, 4.614), 7 (#4, 3.449), 23 (#5, 3.388) | 16: #1 | sim |
| `exchange-02` | Na troca por preferência pessoal, como funcionam a logística reversa, diferença de preço e falta de estoque? | sim | 16 | 16 (#1, 25.930), 33 (#2, 8.166), 6 (#3, 5.331), 28 (#4, 3.093), 12 (#5, 2.575) | 16: #1 | sim |
| `refund-01` | Como a loja processa o estorno de uma compra paga com cartão e quando ele pode aparecer? | sim | 17 | 17 (#1, 4.813), 6 (#2, 3.876), 21 (#3, 3.165), 20 (#4, 3.074), 9 (#5, 2.883) | 17: #1 | sim |
| `refund-02` | Para onde é feita a restituição de um pagamento via Pix? | sim | 17 | 17 (#1, 5.709), 33 (#2, 4.591), 9 (#3, 4.557), 14 (#4, 4.071), 13 (#5, 2.310) | 17: #1 | sim |
| `refund-03` | Qual prazo operacional demonstrativo a política prevê para processar um reembolso? | sim | 17 | 17 (#1, 7.926), 33 (#2, 5.474), 16 (#3, 3.031), 2 (#4, 2.324), 25 (#5, 2.267) | 17: #1 | sim |
| `warranty-01` | O que a política informa sobre garantia legal e garantia contratual do fabricante ou da loja? | sim | 18 | 18 (#1, 18.781), 16 (#2, 4.261), 21 (#3, 3.136), 20 (#4, 3.046), 24 (#5, 2.450) | 18: #1 | sim |
| `warranty-02` | Como devo encaminhar uma solicitação de garantia e quais dados incluir? | sim | 18 | 18 (#1, 6.627), 3 (#2, 3.316), 17 (#3, 3.076), 19 (#4, 2.226), 21 (#5, 1.944) | 18: #1 | sim |
| `support-01` | Qual é o horário de atendimento e quais canais oficiais são indicados? | sim | 19 | 19 (#1, 7.956), 32 (#2, 7.128), 31 (#3, 4.478), 0 (#4, 4.151), 20 (#5, 3.751) | 19: #1 | sim |
| `privacy-01` | Que categorias de dados pessoais a política diz que podem ser tratadas? | sim | 20 | 21 (#1, 6.297), 20 (#2, 5.646), 24 (#3, 5.103), 7 (#4, 4.926), 22 (#5, 4.318) | 20: #2 | sim |
| `privacy-02` | Para quais finalidades a política prevê o tratamento de dados? | sim | 20 | 22 (#1, 7.118), 20 (#2, 6.723), 21 (#3, 5.685), 3 (#4, 3.952), 23 (#5, 3.644) | 20: #2 | sim |
| `privacy-03` | A loja vende dados pessoais? Com quem eles podem ser compartilhados? | sim | 21 | 21 (#1, 8.195), 7 (#2, 5.230), 20 (#3, 4.666), 28 (#4, 4.202), 3 (#5, 3.430) | 21: #1 | sim |
| `privacy-04` | Quais direitos sobre os dados o titular pode solicitar e qual canal usar? | sim | 22 | 23 (#1, 9.105), 22 (#2, 8.651), 5 (#3, 4.193), 13 (#4, 3.145), 21 (#5, 2.952) | 22: #2 | sim |
| `cookies-01` | Para que servem os cookies essenciais e o que pode ocorrer se forem bloqueados? | sim | 24 | 24 (#1, 16.525), 34 (#2, 3.979), 6 (#3, 2.321), 17 (#4, 2.321), 9 (#5, 2.142) | 24: #1 | sim |
| `security-01` | Que medidas de segurança a política menciona? | sim | 25 | 23 (#1, 4.378), 22 (#2, 4.139), 25 (#3, 4.071), 29 (#4, 3.805), 24 (#5, 3.424) | 25: #3 | sim |
| `marketing-01` | Como posso parar de receber publicidade e isso interrompe mensagens necessárias sobre pedidos? | sim | 30 | 30 (#1, 13.654), 20 (#2, 3.427), 8 (#3, 3.226), 25 (#4, 2.908), 13 (#5, 2.472) | 30: #1 | sim |
| `products-01` | O que pode acontecer se um produto ficar indisponível após a compra? | sim | 6 | 6 (#1, 11.825), 8 (#2, 4.842), 11 (#3, 3.718), 17 (#4, 3.123), 4 (#5, 2.997) | 6: #1 | sim |
| `coupons-01` | Quais condições a política estabelece para uso de cupons? | sim | 7 | 7 (#1, 6.566), 16 (#2, 4.792), 34 (#3, 4.107), 0 (#4, 3.418), 18 (#5, 3.297) | 7: #1 | sim |
| `checkout-01` | Adicionar um produto ao carrinho conclui a compra? Quando ocorre a contratação? | sim | 8 | 8 (#1, 12.112), 6 (#2, 9.611), 14 (#3, 4.715), 4 (#4, 4.120), 24 (#5, 3.208) | 8: #1 | sim |
| `regret-refund-01` | Ao solicitar arrependimento, quais canais podem ser usados e qual é o prazo operacional de processamento do reembolso? | sim | 14, 17 | 33 (#1, 8.820), 17 (#2, 7.751), 13 (#3, 6.461), 7 (#4, 6.215), 14 (#5, 5.401) | 14: #5, 17: #2 | sim |
| `warranty-noanswer-01` | Qual é o prazo exato da garantia do fabricante para o smartphone de modelo ZX-9000? | não | N/A | 18 (#1, 12.504), 16 (#2, 3.331), 6 (#3, 2.321), 10 (#4, 1.788), 15 (#5, 1.782) | N/A — pergunta sem resposta documental | N/A |
| `tracking-noanswer-01` | Qual é o endereço exato da página de rastreamento e qual código devo inserir para localizar um pedido? | não | N/A | 11 (#1, 5.998), 18 (#2, 5.100), 2 (#3, 4.470), 8 (#4, 3.572), 9 (#5, 2.690) | N/A — pergunta sem resposta documental | N/A |
| `payment-provider-noanswer-01` | Qual é o nome da instituição financeira ou do prestador que processa os pagamentos da loja? | não | N/A | 9 (#1, 4.595), 21 (#2, 3.825), 20 (#3, 3.731), 2 (#4, 2.386), 17 (#5, 2.367) | N/A — pergunta sem resposta documental | N/A |
| `shipping-noanswer-01` | Qual é o valor exato do frete para o CEP 01311-000 em um pedido específico? | não | N/A | 10 (#1, 8.446), 2 (#2, 4.518), 32 (#3, 4.434), 0 (#4, 4.380), 11 (#5, 3.962) | N/A — pergunta sem resposta documental | N/A |

## Casos com pior desempenho

- `delivery-01` — Recall@5 0.000 (0.0%), MRR 0.000 (0.0%); esperados [10], recuperados [29, 12, 11, 3, 33].
- `security-01` — Recall@5 1.000 (100.0%), MRR 0.333 (33.3%); esperados [25], recuperados [23, 22, 25, 29, 24].
- `cancel-03` — Recall@5 1.000 (100.0%), MRR 0.500 (50.0%); esperados [13, 17], recuperados [15, 13, 16, 17, 30].
- `privacy-01` — Recall@5 1.000 (100.0%), MRR 0.500 (50.0%); esperados [20], recuperados [21, 20, 24, 7, 22].
- `privacy-02` — Recall@5 1.000 (100.0%), MRR 0.500 (50.0%); esperados [20], recuperados [22, 20, 21, 3, 23].

## Cobertura do dataset

| Seção esperada | Perguntas |
|---|---:|
| 10. CANCELAMENTO DO PEDIDO | 3 |
| 11. DIREITO DE ARREPENDIMENTO | 3 |
| 12. TROCAS, DEVOLUÇÕES E PRODUTOS COM DEFEITO | 5 |
| 13. REEMBOLSOS E ESTORNOS | 5 |
| 14. GARANTIA LEGAL E GARANTIA DO FABRICANTE | 3 |
| 15. ATENDIMENTO AO CLIENTE | 1 |
| 16. POLÍTICA DE PRIVACIDADE E PROTEÇÃO DE DADOS | 4 |
| 17. COOKIES E TECNOLOGIAS SEMELHANTES | 1 |
| 18. SEGURANÇA DA INFORMAÇÃO | 1 |
| 23. COMUNICAÇÕES E MARKETING | 1 |
| 4. PRODUTOS, DESCRIÇÕES, IMAGENS E ESTOQUE | 1 |
| 5. PREÇOS, OFERTAS E CUPONS | 1 |
| 6. CARRINHO, CHECKOUT E CONFIRMAÇÃO | 1 |
| 7. FORMAS DE PAGAMENTO E ANÁLISE | 4 |
| 8. FRETE, REGIÕES E PRAZOS DE ENTREGA | 7 |
| 9. ATRASO, EXTRAVIO, AVARIA OU ITEM FALTANTE | 1 |

## Limitações e possíveis melhorias

- Esta busca é lexical: depende de sobreposição de palavras após normalização de caixa e acentos. Não identifica paráfrases ou equivalência semântica sem termos em comum.
- Não há stemming nem expansão de sinônimos; variações morfológicas podem reduzir a pontuação.
- Os títulos de seção aparecem no conteúdo dos chunks e podem influenciar a pontuação quando a pergunta repete esses termos.
- A inspeção dos chunks desta ingestão encontrou cinco começos com fragmentos da sobreposição (índices 11, 16, 21, 22 e 23). Ajustar a sobreposição para preferir limites de sentença pode reduzir esse ruído sem alterar o documento-fonte.
- A busca não decide se uma pergunta pode ser respondida; os casos sem resposta foram rotulados pelo dataset e precisam de avaliação própria de abstenção quando houver um sistema de resposta.
- Próximas comparações podem plugar outros `Retriever` e executar o mesmo dataset/métricas. Somente quando implementado, um adaptador vetorial poderá comparar embeddings/ChromaDB com esta linha de base lexical.

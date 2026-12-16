# Avaliação da recuperação de chunks

- Executado em: `2026-12-16T06:06:51-03:00` (horário local, ISO-8601)
- Fonte: `Politicas_EcommerceKM_Completas (1).docx`
- Perguntas avaliadas: **40**
- Chunks no corpus: **35**
- Top K por pergunta: **5**

## Estratégia

Reciprocal Rank Fusion (RRF) de BM25 lexical e busca vetorial ChromaDB/Ollama; k=60, candidatos BM25=10, candidatos vetoriais=10. As pontuações originais não são somadas.

A avaliação usa o mecanismo indicado acima e compara os resultados ao mesmo dataset e às mesmas métricas. A execução mede recuperação de chunks e não gera respostas.

## Métricas

Métricas de ranking são calculadas somente para perguntas respondíveis, pois perguntas sem chunks-ouro não têm recuperação correta definida. Recall@K divide os chunks-ouro encontrados em K pelo total de chunks-ouro da pergunta. Precision@K divide os relevantes recuperados por K. MRR é a média do inverso da posição do primeiro chunk relevante. Contagens de sucesso usam o top 5.

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 36 | 0.861 (86.1%) | 0.944 (94.4%) | 1.000 (100.0%) | 0.889 (88.9%) | 0.333 (33.3%) | 0.211 (21.1%) | 0.925 (92.5%) | 36 | 36 |

### Perguntas respondíveis com múltiplos chunks

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.500 (50.0%) | 1.000 (100.0%) | 1.000 (100.0%) | 1.000 (100.0%) | 0.667 (66.7%) | 0.400 (40.0%) | 1.000 (100.0%) | 2 | 2 |

## Perguntas sem resposta documental

Foram avaliadas **4** perguntas marcadas como não respondíveis no dataset. Elas não entram nas métricas de recuperação nem contam como erro: não há chunks-ouro para comparar. A fusão ainda pode retornar chunks bem posicionados nos rankings de origem; isso não demonstra que a resposta esteja no documento nem que o sistema reconheça quando deve se abster.

| ID | Detalhe não coberto | Chunks retornados (sem julgamento de acerto) |
|---|---|---|
| `warranty-noanswer-01` | ZX-9000 | 18, 15, 6, 12, 14 |
| `tracking-noanswer-01` | URL exata da página de rastreamento e código individual do pedido | 11, 8, 2, 5, 18 |
| `payment-provider-noanswer-01` | nome do prestador de pagamento | 9, 21, 17, 2, 20 |
| `shipping-noanswer-01` | valor do frete para o CEP 01311-000 | 10, 2, 0, 32, 11 |

## Resultados por pergunta

Posições são 1-based; `—` indica que nenhum chunk-ouro apareceu no top K. Para perguntas sem resposta, chunks-ouro, posições e julgamento de completude são N/A.

| ID | Pergunta | Respondível | Chunks esperados | Chunks recuperados (posição, score) | Posição dos esperados | Todos encontrados? |
|---|---|:---:|---|---|---|:---:|
| `pay-01` | Quais formas de pagamento a política informa que a loja aceita? | sim | 9 | 9 (#1, 0.033), 21 (#2, 0.032), 17 (#3, 0.030), 8 (#4, 0.029), 16 (#5, 0.016) | 9: #1 | sim |
| `pay-02` | Qual é o limite de parcelas e o valor mínimo por parcela no cartão? Há juros na condição demonstrativa? | sim | 9 | 9 (#1, 0.033), 33 (#2, 0.032), 21 (#3, 0.031), 20 (#4, 0.030), 7 (#5, 0.016) | 9: #1 | sim |
| `pay-03` | Em quanto tempo devem ser pagos pedidos por Pix e boletos? | sim | 9 | 9 (#1, 0.033), 33 (#2, 0.031), 13 (#3, 0.030), 30 (#4, 0.030), 21 (#5, 0.029) | 9: #1 | sim |
| `delivery-01` | Onde a loja entrega e quais operadores logísticos menciona? | sim | 10 | 11 (#1, 0.032), 12 (#2, 0.032), 29 (#3, 0.031), 10 (#4, 0.030), 3 (#5, 0.030) | 10: #4 | sim |
| `delivery-02` | A partir de qual valor há frete econômico gratuito e em quais localidades? | sim | 10 | 10 (#1, 0.033), 33 (#2, 0.032), 7 (#3, 0.031), 11 (#4, 0.030), 0 (#5, 0.016) | 10: #1 | sim |
| `delivery-03` | Quais são os prazos de postagem e de transporte estimados por região? | sim | 10 | 10 (#1, 0.033), 11 (#2, 0.032), 12 (#3, 0.031), 33 (#4, 0.031), 17 (#5, 0.029) | 10: #1 | sim |
| `delivery-04` | A partir de quando os prazos de entrega são contados e finais de semana entram na contagem? | sim | 10 | 10 (#1, 0.033), 11 (#2, 0.033), 12 (#3, 0.031), 33 (#4, 0.031), 15 (#5, 0.031) | 10: #1 | sim |
| `delivery-05` | Quantas tentativas de entrega podem ser feitas e o que pode acontecer se não houver recebedor? | sim | 11 | 11 (#1, 0.033), 15 (#2, 0.032), 12 (#3, 0.031), 30 (#4, 0.030), 6 (#5, 0.030) | 11: #1 | sim |
| `delivery-06` | O que devo fazer se a entrega ultrapassar o prazo informado? | sim | 12 | 12 (#1, 0.033), 11 (#2, 0.032), 10 (#3, 0.031), 15 (#4, 0.031), 8 (#5, 0.030) | 12: #1 | sim |
| `cancel-01` | Por quais meios posso solicitar o cancelamento de um pedido? | sim | 13 | 13 (#1, 0.033), 30 (#2, 0.032), 17 (#3, 0.030), 8 (#4, 0.029), 9 (#5, 0.029) | 13: #1 | sim |
| `cancel-02` | Para quais status é permitido cancelar diretamente pela conta na implementação demonstrativa? | sim | 13 | 13 (#1, 0.033), 17 (#2, 0.031), 5 (#3, 0.031), 4 (#4, 0.016), 20 (#5, 0.016) | 13: #1 | sim |
| `cancel-03` | Depois de confirmado um cancelamento pago, por qual meio começa a restituição? | sim | 13, 17 | 13 (#1, 0.032), 17 (#2, 0.032), 15 (#3, 0.031), 16 (#4, 0.031), 30 (#5, 0.031) | 13: #1, 17: #2 | sim |
| `regret-01` | Qual é o prazo indicado para desistir de uma compra pela internet e quando ele é contado? | sim | 14 | 14 (#1, 0.033), 15 (#2, 0.031), 4 (#3, 0.031), 30 (#4, 0.030), 7 (#5, 0.030) | 14: #1 | sim |
| `regret-02` | Como posso pedir o arrependimento e há custo de devolução ou necessidade de justificar? | sim | 14 | 14 (#1, 0.033), 17 (#2, 0.032), 15 (#3, 0.032), 13 (#4, 0.031), 16 (#5, 0.030) | 14: #1 | sim |
| `returns-01` | Que informações devo fornecer ao solicitar troca ou devolução? | sim | 15 | 15 (#1, 0.033), 16 (#2, 0.032), 22 (#3, 0.031), 17 (#4, 0.031), 14 (#5, 0.031) | 15: #1 | sim |
| `returns-02` | Quais prazos a política menciona para reclamar de vícios aparentes e ocultos? | sim | 15 | 15 (#1, 0.032), 22 (#2, 0.030), 24 (#3, 0.030), 29 (#4, 0.016), 16 (#5, 0.016) | 15: #1 | sim |
| `returns-03` | Quais alternativas a política descreve se um vício não for resolvido no prazo legal? | sim | 15 | 15 (#1, 0.033), 16 (#2, 0.032), 4 (#3, 0.031), 14 (#4, 0.030), 17 (#5, 0.030) | 15: #1 | sim |
| `exchange-01` | Qual é o prazo e quais condições são exigidas para troca por preferência pessoal? | sim | 16 | 16 (#1, 0.033), 15 (#2, 0.032), 33 (#3, 0.031), 7 (#4, 0.030), 22 (#5, 0.016) | 16: #1 | sim |
| `exchange-02` | Na troca por preferência pessoal, como funcionam a logística reversa, diferença de preço e falta de estoque? | sim | 16 | 16 (#1, 0.033), 6 (#2, 0.032), 12 (#3, 0.031), 33 (#4, 0.031), 7 (#5, 0.030) | 16: #1 | sim |
| `refund-01` | Como a loja processa o estorno de uma compra paga com cartão e quando ele pode aparecer? | sim | 17 | 17 (#1, 0.033), 9 (#2, 0.032), 21 (#3, 0.031), 8 (#4, 0.030), 4 (#5, 0.029) | 17: #1 | sim |
| `refund-02` | Para onde é feita a restituição de um pagamento via Pix? | sim | 17 | 17 (#1, 0.033), 33 (#2, 0.032), 9 (#3, 0.032), 13 (#4, 0.031), 14 (#5, 0.031) | 17: #1 | sim |
| `refund-03` | Qual prazo operacional demonstrativo a política prevê para processar um reembolso? | sim | 17 | 17 (#1, 0.033), 33 (#2, 0.032), 16 (#3, 0.031), 14 (#4, 0.016), 11 (#5, 0.016) | 17: #1 | sim |
| `warranty-01` | O que a política informa sobre garantia legal e garantia contratual do fabricante ou da loja? | sim | 18 | 18 (#1, 0.033), 21 (#2, 0.031), 23 (#3, 0.030), 24 (#4, 0.030), 16 (#5, 0.016) | 18: #1 | sim |
| `warranty-02` | Como devo encaminhar uma solicitação de garantia e quais dados incluir? | sim | 18 | 18 (#1, 0.033), 22 (#2, 0.031), 21 (#3, 0.031), 20 (#4, 0.030), 23 (#5, 0.029) | 18: #1 | sim |
| `support-01` | Qual é o horário de atendimento e quais canais oficiais são indicados? | sim | 19 | 19 (#1, 0.033), 31 (#2, 0.032), 32 (#3, 0.032), 11 (#4, 0.030), 0 (#5, 0.030) | 19: #1 | sim |
| `privacy-01` | Que categorias de dados pessoais a política diz que podem ser tratadas? | sim | 20 | 21 (#1, 0.033), 20 (#2, 0.032), 22 (#3, 0.032), 24 (#4, 0.031), 23 (#5, 0.031) | 20: #2 | sim |
| `privacy-02` | Para quais finalidades a política prevê o tratamento de dados? | sim | 20 | 22 (#1, 0.033), 21 (#2, 0.032), 20 (#3, 0.032), 3 (#4, 0.031), 24 (#5, 0.031) | 20: #3 | sim |
| `privacy-03` | A loja vende dados pessoais? Com quem eles podem ser compartilhados? | sim | 21 | 21 (#1, 0.033), 20 (#2, 0.032), 22 (#3, 0.031), 28 (#4, 0.031), 3 (#5, 0.030) | 21: #1 | sim |
| `privacy-04` | Quais direitos sobre os dados o titular pode solicitar e qual canal usar? | sim | 22 | 22 (#1, 0.033), 23 (#2, 0.033), 5 (#3, 0.032), 21 (#4, 0.031), 20 (#5, 0.030) | 22: #1 | sim |
| `cookies-01` | Para que servem os cookies essenciais e o que pode ocorrer se forem bloqueados? | sim | 24 | 24 (#1, 0.033), 6 (#2, 0.030), 27 (#3, 0.016), 34 (#4, 0.016), 29 (#5, 0.016) | 24: #1 | sim |
| `security-01` | Que medidas de segurança a política menciona? | sim | 25 | 23 (#1, 0.032), 24 (#2, 0.032), 27 (#3, 0.031), 22 (#4, 0.031), 25 (#5, 0.031) | 25: #5 | sim |
| `marketing-01` | Como posso parar de receber publicidade e isso interrompe mensagens necessárias sobre pedidos? | sim | 30 | 30 (#1, 0.033), 13 (#2, 0.032), 8 (#3, 0.031), 4 (#4, 0.030), 24 (#5, 0.030) | 30: #1 | sim |
| `products-01` | O que pode acontecer se um produto ficar indisponível após a compra? | sim | 6 | 6 (#1, 0.033), 8 (#2, 0.032), 4 (#3, 0.031), 14 (#4, 0.031), 12 (#5, 0.016) | 6: #1 | sim |
| `coupons-01` | Quais condições a política estabelece para uso de cupons? | sim | 7 | 7 (#1, 0.033), 24 (#2, 0.031), 34 (#3, 0.030), 3 (#4, 0.016), 16 (#5, 0.016) | 7: #1 | sim |
| `checkout-01` | Adicionar um produto ao carrinho conclui a compra? Quando ocorre a contratação? | sim | 8 | 8 (#1, 0.033), 6 (#2, 0.032), 4 (#3, 0.032), 3 (#4, 0.031), 24 (#5, 0.030) | 8: #1 | sim |
| `regret-refund-01` | Ao solicitar arrependimento, quais canais podem ser usados e qual é o prazo operacional de processamento do reembolso? | sim | 14, 17 | 17 (#1, 0.033), 14 (#2, 0.032), 13 (#3, 0.031), 33 (#4, 0.031), 15 (#5, 0.031) | 14: #2, 17: #1 | sim |
| `warranty-noanswer-01` | Qual é o prazo exato da garantia do fabricante para o smartphone de modelo ZX-9000? | não | N/A | 18 (#1, 0.033), 15 (#2, 0.032), 6 (#3, 0.030), 12 (#4, 0.030), 14 (#5, 0.030) | N/A — pergunta sem resposta documental | N/A |
| `tracking-noanswer-01` | Qual é o endereço exato da página de rastreamento e qual código devo inserir para localizar um pedido? | não | N/A | 11 (#1, 0.033), 8 (#2, 0.032), 2 (#3, 0.031), 5 (#4, 0.029), 18 (#5, 0.016) | N/A — pergunta sem resposta documental | N/A |
| `payment-provider-noanswer-01` | Qual é o nome da instituição financeira ou do prestador que processa os pagamentos da loja? | não | N/A | 9 (#1, 0.033), 21 (#2, 0.032), 17 (#3, 0.031), 2 (#4, 0.031), 20 (#5, 0.016) | N/A — pergunta sem resposta documental | N/A |
| `shipping-noanswer-01` | Qual é o valor exato do frete para o CEP 01311-000 em um pedido específico? | não | N/A | 10 (#1, 0.033), 2 (#2, 0.032), 0 (#3, 0.031), 32 (#4, 0.031), 11 (#5, 0.031) | N/A — pergunta sem resposta documental | N/A |

## Casos com pior desempenho

- `security-01` — Recall@5 1.000 (100.0%), MRR 0.200 (20.0%); esperados [25], recuperados [23, 24, 27, 22, 25].
- `delivery-01` — Recall@5 1.000 (100.0%), MRR 0.250 (25.0%); esperados [10], recuperados [11, 12, 29, 10, 3].
- `privacy-02` — Recall@5 1.000 (100.0%), MRR 0.333 (33.3%); esperados [20], recuperados [22, 21, 20, 3, 24].
- `privacy-01` — Recall@5 1.000 (100.0%), MRR 0.500 (50.0%); esperados [20], recuperados [21, 20, 22, 24, 23].
- `cancel-01` — Recall@5 1.000 (100.0%), MRR 1.000 (100.0%); esperados [13], recuperados [13, 30, 17, 8, 9].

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

- O RRF depende dos candidatos recuperados por cada mecanismo; chunks que não aparecem nos rankings de origem não podem ser promovidos pela fusão.
- O valor de k e os tamanhos dos rankings de entrada afetam o resultado. As 40 perguntas atuais são uma amostra exploratória e não devem ser usadas sozinhas para escolher parâmetros finais.
- O RRF combina posições, não as pontuações originais BM25 e vetoriais, que têm escalas diferentes.
- Os títulos de seção aparecem no conteúdo dos chunks e podem influenciar a pontuação quando a pergunta repete esses termos.
- A inspeção dos chunks desta ingestão encontrou cinco começos com fragmentos da sobreposição (índices 11, 16, 21, 22 e 23). Ajustar a sobreposição para preferir limites de sentença pode reduzir esse ruído sem alterar o documento-fonte.
- A busca não decide se uma pergunta pode ser respondida; os casos sem resposta foram rotulados pelo dataset e precisam de avaliação própria de abstenção quando houver um sistema de resposta.
- Outros mecanismos podem implementar a interface `Retriever` e ser comparados com o mesmo dataset e as mesmas métricas.

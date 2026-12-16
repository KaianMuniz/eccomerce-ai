# Avaliação da recuperação de chunks

- Executado em: `2026-12-15T02:51:49-03:00` (horário local, ISO-8601)
- Fonte: `Politicas_EcommerceKM_Completas (1).docx`
- Perguntas avaliadas: **40**
- Chunks no corpus: **35**
- Top K por pergunta: **5**

## Estratégia

Busca vetorial por distância cosseno em ChromaDB com embeddings locais do modelo Ollama qwen3-embedding:0.6b.

A avaliação usa o mecanismo indicado acima e compara os resultados ao mesmo dataset e às mesmas métricas. A execução mede recuperação de chunks e não gera respostas.

## Métricas

Métricas de ranking são calculadas somente para perguntas respondíveis, pois perguntas sem chunks-ouro não têm recuperação correta definida. Recall@K divide os chunks-ouro encontrados em K pelo total de chunks-ouro da pergunta. Precision@K divide os relevantes recuperados por K. MRR é a média do inverso da posição do primeiro chunk relevante. Contagens de sucesso usam o top 5.

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 36 | 0.722 (72.2%) | 0.944 (94.4%) | 0.944 (94.4%) | 0.750 (75.0%) | 0.333 (33.3%) | 0.200 (20.0%) | 0.833 (83.3%) | 34 | 34 |

### Perguntas respondíveis com múltiplos chunks

| N | Recall@1 | Recall@3 | Recall@5 | Precision@1 | Precision@3 | Precision@5 | MRR | ≥1 ouro no top 5 | Todos os chunks-ouro no top 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.500 (50.0%) | 1.000 (100.0%) | 1.000 (100.0%) | 1.000 (100.0%) | 0.667 (66.7%) | 0.400 (40.0%) | 1.000 (100.0%) | 2 | 2 |

## Perguntas sem resposta documental

Foram avaliadas **4** perguntas marcadas como não respondíveis no dataset. Elas não entram nas métricas de recuperação nem contam como erro: não há chunks-ouro para comparar. A busca vetorial ainda pode retornar chunks próximos no espaço dos embeddings; isso não demonstra que a resposta esteja no documento nem que o sistema reconheça quando deve se abster.

| ID | Detalhe não coberto | Chunks retornados (sem julgamento de acerto) |
|---|---|---|
| `warranty-noanswer-01` | ZX-9000 | 18, 15, 12, 14, 11 |
| `tracking-noanswer-01` | URL exata da página de rastreamento e código individual do pedido | 8, 11, 4, 13, 30 |
| `payment-provider-noanswer-01` | nome do prestador de pagamento | 9, 21, 17, 2, 28 |
| `shipping-noanswer-01` | valor do frete para o CEP 01311-000 | 10, 7, 0, 2, 11 |

## Resultados por pergunta

Posições são 1-based; `—` indica que nenhum chunk-ouro apareceu no top K. Para perguntas sem resposta, chunks-ouro, posições e julgamento de completude são N/A.

| ID | Pergunta | Respondível | Chunks esperados | Chunks recuperados (posição, score) | Posição dos esperados | Todos encontrados? |
|---|---|:---:|---|---|---|:---:|
| `pay-01` | Quais formas de pagamento a política informa que a loja aceita? | sim | 9 | 9 (#1, 0.554), 21 (#2, 0.483), 3 (#3, 0.457), 17 (#4, 0.446), 4 (#5, 0.436) | 9: #1 | sim |
| `pay-02` | Qual é o limite de parcelas e o valor mínimo por parcela no cartão? Há juros na condição demonstrativa? | sim | 9 | 7 (#1, 0.503), 9 (#2, 0.494), 21 (#3, 0.443), 33 (#4, 0.392), 6 (#5, 0.377) | 9: #2 | sim |
| `pay-03` | Em quanto tempo devem ser pagos pedidos por Pix e boletos? | sim | 9 | 9 (#1, 0.508), 17 (#2, 0.488), 33 (#3, 0.443), 8 (#4, 0.368), 30 (#5, 0.358) | 9: #1 | sim |
| `delivery-01` | Onde a loja entrega e quais operadores logísticos menciona? | sim | 10 | 11 (#1, 0.500), 12 (#2, 0.455), 10 (#3, 0.431), 2 (#4, 0.393), 18 (#5, 0.389) | 10: #3 | sim |
| `delivery-02` | A partir de qual valor há frete econômico gratuito e em quais localidades? | sim | 10 | 10 (#1, 0.638), 0 (#2, 0.362), 7 (#3, 0.357), 33 (#4, 0.355), 2 (#5, 0.355) | 10: #1 | sim |
| `delivery-03` | Quais são os prazos de postagem e de transporte estimados por região? | sim | 10 | 10 (#1, 0.573), 11 (#2, 0.557), 12 (#3, 0.351), 30 (#4, 0.337), 33 (#5, 0.336) | 10: #1 | sim |
| `delivery-04` | A partir de quando os prazos de entrega são contados e finais de semana entram na contagem? | sim | 10 | 11 (#1, 0.592), 10 (#2, 0.429), 12 (#3, 0.388), 19 (#4, 0.382), 33 (#5, 0.333) | 10: #2 | sim |
| `delivery-05` | Quantas tentativas de entrega podem ser feitas e o que pode acontecer se não houver recebedor? | sim | 11 | 12 (#1, 0.503), 11 (#2, 0.496), 30 (#3, 0.378), 15 (#4, 0.364), 29 (#5, 0.341) | 11: #2 | sim |
| `delivery-06` | O que devo fazer se a entrega ultrapassar o prazo informado? | sim | 12 | 12 (#1, 0.653), 11 (#2, 0.514), 15 (#3, 0.432), 10 (#4, 0.389), 4 (#5, 0.372) | 12: #1 | sim |
| `cancel-01` | Por quais meios posso solicitar o cancelamento de um pedido? | sim | 13 | 13 (#1, 0.633), 30 (#2, 0.462), 17 (#3, 0.396), 14 (#4, 0.386), 4 (#5, 0.360) | 13: #1 | sim |
| `cancel-02` | Para quais status é permitido cancelar diretamente pela conta na implementação demonstrativa? | sim | 13 | 13 (#1, 0.605), 4 (#2, 0.433), 30 (#3, 0.432), 17 (#4, 0.374), 7 (#5, 0.373) | 13: #1 | sim |
| `cancel-03` | Depois de confirmado um cancelamento pago, por qual meio começa a restituição? | sim | 13, 17 | 17 (#1, 0.658), 13 (#2, 0.533), 14 (#3, 0.439), 8 (#4, 0.429), 9 (#5, 0.409) | 13: #2, 17: #1 | sim |
| `regret-01` | Qual é o prazo indicado para desistir de uma compra pela internet e quando ele é contado? | sim | 14 | 14 (#1, 0.667), 4 (#2, 0.486), 15 (#3, 0.434), 30 (#4, 0.425), 13 (#5, 0.424) | 14: #1 | sim |
| `regret-02` | Como posso pedir o arrependimento e há custo de devolução ou necessidade de justificar? | sim | 14 | 14 (#1, 0.565), 17 (#2, 0.485), 15 (#3, 0.467), 13 (#4, 0.419), 16 (#5, 0.395) | 14: #1 | sim |
| `returns-01` | Que informações devo fornecer ao solicitar troca ou devolução? | sim | 15 | 15 (#1, 0.556), 12 (#2, 0.464), 16 (#3, 0.455), 17 (#4, 0.438), 30 (#5, 0.428) | 15: #1 | sim |
| `returns-02` | Quais prazos a política menciona para reclamar de vícios aparentes e ocultos? | sim | 15 | 29 (#1, 0.366), 27 (#2, 0.350), 3 (#3, 0.328), 31 (#4, 0.307), 12 (#5, 0.288) | 15: — | não |
| `returns-03` | Quais alternativas a política descreve se um vício não for resolvido no prazo legal? | sim | 15 | 29 (#1, 0.433), 15 (#2, 0.384), 12 (#3, 0.379), 4 (#4, 0.366), 16 (#5, 0.360) | 15: #2 | sim |
| `exchange-01` | Qual é o prazo e quais condições são exigidas para troca por preferência pessoal? | sim | 16 | 16 (#1, 0.457), 15 (#2, 0.360), 22 (#3, 0.353), 17 (#4, 0.351), 4 (#5, 0.346) | 16: #1 | sim |
| `exchange-02` | Na troca por preferência pessoal, como funcionam a logística reversa, diferença de preço e falta de estoque? | sim | 16 | 16 (#1, 0.520), 6 (#2, 0.415), 17 (#3, 0.402), 12 (#4, 0.396), 15 (#5, 0.385) | 16: #1 | sim |
| `refund-01` | Como a loja processa o estorno de uma compra paga com cartão e quando ele pode aparecer? | sim | 17 | 17 (#1, 0.727), 9 (#2, 0.560), 13 (#3, 0.520), 8 (#4, 0.519), 21 (#5, 0.498) | 17: #1 | sim |
| `refund-02` | Para onde é feita a restituição de um pagamento via Pix? | sim | 17 | 17 (#1, 0.580), 33 (#2, 0.386), 9 (#3, 0.385), 13 (#4, 0.333), 11 (#5, 0.286) | 17: #1 | sim |
| `refund-03` | Qual prazo operacional demonstrativo a política prevê para processar um reembolso? | sim | 17 | 17 (#1, 0.577), 14 (#2, 0.409), 11 (#3, 0.384), 15 (#4, 0.365), 33 (#5, 0.360) | 17: #1 | sim |
| `warranty-01` | O que a política informa sobre garantia legal e garantia contratual do fabricante ou da loja? | sim | 18 | 18 (#1, 0.594), 31 (#2, 0.423), 29 (#3, 0.413), 3 (#4, 0.406), 21 (#5, 0.368) | 18: #1 | sim |
| `warranty-02` | Como devo encaminhar uma solicitação de garantia e quais dados incluir? | sim | 18 | 18 (#1, 0.536), 22 (#2, 0.397), 12 (#3, 0.391), 15 (#4, 0.349), 21 (#5, 0.348) | 18: #1 | sim |
| `support-01` | Qual é o horário de atendimento e quais canais oficiais são indicados? | sim | 19 | 19 (#1, 0.459), 31 (#2, 0.338), 29 (#3, 0.325), 30 (#4, 0.311), 32 (#5, 0.310) | 19: #1 | sim |
| `privacy-01` | Que categorias de dados pessoais a política diz que podem ser tratadas? | sim | 20 | 22 (#1, 0.476), 21 (#2, 0.475), 20 (#3, 0.437), 23 (#4, 0.398), 3 (#5, 0.370) | 20: #3 | sim |
| `privacy-02` | Para quais finalidades a política prevê o tratamento de dados? | sim | 20 | 21 (#1, 0.452), 22 (#2, 0.425), 20 (#3, 0.373), 24 (#4, 0.369), 3 (#5, 0.366) | 20: #3 | sim |
| `privacy-03` | A loja vende dados pessoais? Com quem eles podem ser compartilhados? | sim | 21 | 21 (#1, 0.621), 20 (#2, 0.522), 22 (#3, 0.504), 23 (#4, 0.484), 5 (#5, 0.414) | 21: #1 | sim |
| `privacy-04` | Quais direitos sobre os dados o titular pode solicitar e qual canal usar? | sim | 22 | 22 (#1, 0.497), 23 (#2, 0.362), 5 (#3, 0.349), 18 (#4, 0.344), 21 (#5, 0.339) | 22: #1 | sim |
| `cookies-01` | Para que servem os cookies essenciais e o que pode ocorrer se forem bloqueados? | sim | 24 | 24 (#1, 0.570), 27 (#2, 0.387), 29 (#3, 0.352), 28 (#4, 0.336), 25 (#5, 0.326) | 24: #1 | sim |
| `security-01` | Que medidas de segurança a política menciona? | sim | 25 | 27 (#1, 0.286), 24 (#2, 0.282), 23 (#3, 0.279), 3 (#4, 0.276), 29 (#5, 0.271) | 25: — | não |
| `marketing-01` | Como posso parar de receber publicidade e isso interrompe mensagens necessárias sobre pedidos? | sim | 30 | 30 (#1, 0.694), 13 (#2, 0.494), 14 (#3, 0.400), 4 (#4, 0.399), 22 (#5, 0.382) | 30: #1 | sim |
| `products-01` | O que pode acontecer se um produto ficar indisponível após a compra? | sim | 6 | 6 (#1, 0.518), 12 (#2, 0.485), 4 (#3, 0.463), 8 (#4, 0.462), 14 (#5, 0.442) | 6: #1 | sim |
| `coupons-01` | Quais condições a política estabelece para uso de cupons? | sim | 7 | 7 (#1, 0.440), 3 (#2, 0.376), 24 (#3, 0.360), 21 (#4, 0.306), 29 (#5, 0.305) | 7: #1 | sim |
| `checkout-01` | Adicionar um produto ao carrinho conclui a compra? Quando ocorre a contratação? | sim | 8 | 8 (#1, 0.640), 4 (#2, 0.519), 6 (#3, 0.424), 3 (#4, 0.407), 34 (#5, 0.406) | 8: #1 | sim |
| `regret-refund-01` | Ao solicitar arrependimento, quais canais podem ser usados e qual é o prazo operacional de processamento do reembolso? | sim | 14, 17 | 17 (#1, 0.617), 14 (#2, 0.546), 15 (#3, 0.427), 13 (#4, 0.380), 19 (#5, 0.369) | 14: #2, 17: #1 | sim |
| `warranty-noanswer-01` | Qual é o prazo exato da garantia do fabricante para o smartphone de modelo ZX-9000? | não | N/A | 18 (#1, 0.457), 15 (#2, 0.339), 12 (#3, 0.325), 14 (#4, 0.306), 11 (#5, 0.270) | N/A — pergunta sem resposta documental | N/A |
| `tracking-noanswer-01` | Qual é o endereço exato da página de rastreamento e qual código devo inserir para localizar um pedido? | não | N/A | 8 (#1, 0.489), 11 (#2, 0.458), 4 (#3, 0.455), 13 (#4, 0.411), 30 (#5, 0.410) | N/A — pergunta sem resposta documental | N/A |
| `payment-provider-noanswer-01` | Qual é o nome da instituição financeira ou do prestador que processa os pagamentos da loja? | não | N/A | 9 (#1, 0.479), 21 (#2, 0.470), 17 (#3, 0.463), 2 (#4, 0.432), 28 (#5, 0.422) | N/A — pergunta sem resposta documental | N/A |
| `shipping-noanswer-01` | Qual é o valor exato do frete para o CEP 01311-000 em um pedido específico? | não | N/A | 10 (#1, 0.511), 7 (#2, 0.447), 0 (#3, 0.393), 2 (#4, 0.392), 11 (#5, 0.391) | N/A — pergunta sem resposta documental | N/A |

## Casos com pior desempenho

- `returns-02` — Recall@5 0.000 (0.0%), MRR 0.000 (0.0%); esperados [15], recuperados [29, 27, 3, 31, 12].
- `security-01` — Recall@5 0.000 (0.0%), MRR 0.000 (0.0%); esperados [25], recuperados [27, 24, 23, 3, 29].
- `delivery-01` — Recall@5 1.000 (100.0%), MRR 0.333 (33.3%); esperados [10], recuperados [11, 12, 10, 2, 18].
- `privacy-01` — Recall@5 1.000 (100.0%), MRR 0.333 (33.3%); esperados [20], recuperados [22, 21, 20, 23, 3].
- `privacy-02` — Recall@5 1.000 (100.0%), MRR 0.333 (33.3%); esperados [20], recuperados [21, 22, 20, 24, 3].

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

- A relevância depende do modelo de embeddings, da representação da consulta e da distância cosseno; proximidade vetorial não garante que o chunk contenha a resposta completa.
- Não há limiar de similaridade para rejeitar perguntas sem suporte; a recuperação não decide sozinha quando o sistema deve se abster.
- Os títulos de seção aparecem no conteúdo dos chunks e podem influenciar a pontuação quando a pergunta repete esses termos.
- A inspeção dos chunks desta ingestão encontrou cinco começos com fragmentos da sobreposição (índices 11, 16, 21, 22 e 23). Ajustar a sobreposição para preferir limites de sentença pode reduzir esse ruído sem alterar o documento-fonte.
- A busca não decide se uma pergunta pode ser respondida; os casos sem resposta foram rotulados pelo dataset e precisam de avaliação própria de abstenção quando houver um sistema de resposta.
- Outros mecanismos podem implementar a interface `Retriever` e ser comparados com o mesmo dataset e as mesmas métricas.

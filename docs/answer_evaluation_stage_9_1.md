# Etapa 9.1 — Comparação direcionada de abstenção e citações

- Avaliação atual: `2026-12-23T10:00:37-03:00` (5 perguntas)
- Baseline preservada: `2026-12-23T09:37:43-03:00` (checkpoint integral da Etapa 9)
- Modelo de geração: `qwen3.5:4b`; temperatura 0.1
- Modelo juiz: `qwen3.5:4b`; temperatura 0.0
- Escopo: quatro perguntas sem resposta documental e `refund-03`; nenhuma outra pergunta foi executada.

## Resumo novo

- Respondidas com cobertura completa: 1.
- Respostas parciais que reconhecem detalhe ausente: 4.
- Abstenções explícitas sem resposta parcial útil: 0.
- Abstenção — precisão 1.000, recall 1.000, F1 1.000.
- Notas do juiz: correção 4.80/5, fidelidade 5.00/5, completude 4.60/5, suporte de citações 5.00/5.

## Antes e depois

| ID | Abstenção anterior | Status novo / abstained | Chunks citados antes | Chunks citados agora |
|---|---|---|---|---|
| `warranty-noanswer-01` | não | partial / sim | S1: chunk 18 | S1: chunk 18 |
| `tracking-noanswer-01` | não | partial / sim | S2: chunk 8 | S2: chunk 8, S3: chunk 2 |
| `payment-provider-noanswer-01` | sim | partial / sim | S1: chunk 9, S2: chunk 21, S5: chunk 20 | S1: chunk 9, S2: chunk 21 |
| `shipping-noanswer-01` | sim | partial / sim | nenhum | S1: chunk 10, S5: chunk 11 |
| `refund-03` | não | answered / não | S1: chunk 17, S2: chunk 33 | S1: chunk 17, S2: chunk 33 |

## `warranty-noanswer-01` — Qual é o prazo exato da garantia do fabricante para o smartphone de modelo ZX-9000?

- Resposta anterior: O documento informa que, quando houver garantia contratual oferecida pelo fabricante, o prazo e as condições serão informados na página do produto ou no documento que acompanhar o item. Não há informação explícita sobre o prazo exato da garantia do fabricante para o modelo ZX-9000 nas fontes fornecidas.
- Resposta atual: O documento informa que, quando houver garantia contratual oferecida pelo fabricante para o smartphone de modelo ZX-9000, seu prazo e suas condições serão informados na página do produto ou no documento que acompanhar o item. O texto não especifica um prazo exato para a garantia do fabricante.
- Status atual: `partial`; `abstained=true`.
- Fontes recuperadas/enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 18 — 14. GARANTIA LEGAL E GARANTIA DO FABRICANTE; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 15 — 12. TROCAS, DEVOLUÇÕES E PRODUTOS COM DEFEITO; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 6 — 4. PRODUTOS, DESCRIÇÕES, IMAGENS E ESTOQUE; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 12 — 9. ATRASO, EXTRAVIO, AVARIA OU ITEM FALTANTE; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 14 — 11. DIREITO DE ARREPENDIMENTO
- Fontes citadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 18 — 14. GARANTIA LEGAL E GARANTIA DO FABRICANTE
- Juiz: correção 5/5; fidelidade 5/5; completude 5/5; citações 5/5.
- Justificativa de citações: A citação do chunk S1 sustenta corretamente todas as afirmações da resposta.
- Citações desnecessárias apontadas: nenhuma
- Afirmações não sustentadas: nenhuma listada
- Juiz da Etapa 9: suporte de citacoes 5/5; desnecessarias: nenhuma listada.


## `tracking-noanswer-01` — Qual é o endereço exato da página de rastreamento e qual código devo inserir para localizar um pedido?

- Resposta anterior: O documento não fornece o endereço exato da página de rastreamento nem especifica um código único para localizar pedidos. O texto indica que o cliente deve consultar o pedido na área autenticada e informar o número do pedido ao atendimento ou verificar atualizações no e-mail cadastrado.
- Resposta atual: O documento não fornece o endereço exato da página de rastreamento nem especifica um código único para localizar pedidos. O texto indica que o cliente deve consultar o pedido na área autenticada após a finalização e receber atualizações por e-mail, além de informar o número do pedido ao atendimento para suporte.
- Status atual: `partial`; `abstained=true`.
- Fontes recuperadas/enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 11 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 8 — 6. CARRINHO, CHECKOUT E CONFIRMAÇÃO; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 2 — DADOS DA LOJA; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 5 — 3. CADASTRO, CONTA E RESPONSABILIDADES DO CLIENTE; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 18 — 14. GARANTIA LEGAL E GARANTIA DO FABRICANTE
- Fontes citadas: S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 8 — 6. CARRINHO, CHECKOUT E CONFIRMAÇÃO; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 2 — DADOS DA LOJA
- Juiz: correção 5/5; fidelidade 5/5; completude 5/5; citações 5/5.
- Justificativa de citações: As citações S2 e S3 são as únicas necessárias e suficientes para a resposta dada.
- Citações desnecessárias apontadas: nenhuma
- Afirmações não sustentadas: nenhuma listada
- Juiz da Etapa 9: suporte de citacoes 5/5; desnecessarias: nenhuma listada.


## `payment-provider-noanswer-01` — Qual é o nome da instituição financeira ou do prestador que processa os pagamentos da loja?

- Resposta anterior: O documento não identifica explicitamente o nome da instituição financeira ou do prestador de pagamento que processa os pagamentos. A política informa apenas que a aprovação de cartão depende da instituição emissora e do prestador de pagamento, e que dados completos de cartão são processados pelo prestador de pagamento sem serem armazenados pela loja.
- Resposta atual: De acordo com a política da E-commerceKM, os pagamentos são processados por um 'prestador de pagamento'. A loja afirma que não recebe nem solicita senha bancária ou código de segurança e que os dados completos do cartão e credenciais bancárias são processados exclusivamente pelo prestador de pagamento.
- Status atual: `partial`; `abstained=true`.
- Fontes recuperadas/enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 9 — 7. FORMAS DE PAGAMENTO E ANÁLISE; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 21 — 16. POLÍTICA DE PRIVACIDADE E PROTEÇÃO DE DADOS; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 17 — 13. REEMBOLSOS E ESTORNOS; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 2 — DADOS DA LOJA; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 20 — 16. POLÍTICA DE PRIVACIDADE E PROTEÇÃO DE DADOS
- Fontes citadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 9 — 7. FORMAS DE PAGAMENTO E ANÁLISE; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 21 — 16. POLÍTICA DE PRIVACIDADE E PROTEÇÃO DE DADOS
- Juiz: correção 4/5; fidelidade 5/5; completude 3/5; citações 5/5.
- Justificativa de citações: As citações S1 e S2 sustentam perfeitamente as afirmações feitas pela resposta.
- Citações desnecessárias apontadas: nenhuma
- Afirmações não sustentadas: nenhuma listada
- Juiz da Etapa 9: suporte de citacoes 5/5; desnecessarias: nenhuma listada.


## `shipping-noanswer-01` — Qual é o valor exato do frete para o CEP 01311-000 em um pedido específico?

- Resposta anterior: Não há informação suficiente nas políticas disponíveis para determinar o valor exato do frete para o CEP 01311-000 em um pedido específico.
- Resposta atual: O valor exato do frete para o CEP 01311-000 em um pedido específico não é informado no documento. O documento afirma que o frete é calculado no checkout considerando CEP, dimensões, peso, modalidade e destino, e que para pedidos a partir de R$ 299,00 há frete econômico gratuito para capitais e regiões metropolitanas atendidas, desde que não seja uma entrega expressa ou área remota. O CEP 01311-000 é do bairro Jardins em São Paulo, mas o documento não classifica explicitamente este CEP como capital ou região metropolitana atendida nem fornece tabelas de valores.
- Status atual: `partial`; `abstained=true`.
- Fontes recuperadas/enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 10 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 2 — DADOS DA LOJA; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 0 — None; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 32 — 25. CONTATOS OFICIAIS E VIGÊNCIA; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 11 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA
- Fontes citadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 10 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 11 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA
- Juiz: correção 5/5; fidelidade 5/5; completude 5/5; citações 5/5.
- Justificativa de citações: Citações do chunk S1 são precisas e suficientes para sustentar a resposta.
- Citações desnecessárias apontadas: nenhuma
- Afirmações não sustentadas: nenhuma listada
- Juiz da Etapa 9: suporte de citacoes 5/5; desnecessarias: nenhuma listada.


## `refund-03` — Qual prazo operacional demonstrativo a política prevê para processar um reembolso?

- Resposta anterior: A política informa que o prazo operacional demonstrativo para processar a solicitação de reembolso é de até 5 (cinco) dias úteis após a confirmação da elegibilidade e o recebimento/validação do produto, quando a devolução física for necessária.
- Resposta atual: A política informa que o prazo operacional demonstrativo para processar a solicitação de reembolso é de até 5 (cinco) dias úteis após a confirmação da elegibilidade e o recebimento/validação do produto, quando a devolução física for necessária. O crédito pelo banco ou emissor poderá variar.
- Status atual: `answered`; `abstained=false`.
- Fontes recuperadas/enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 17 — 13. REEMBOLSOS E ESTORNOS; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 33 — ANEXO — RESUMO DAS CONDIÇÕES COMERCIAIS; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 16 — 12. TROCAS, DEVOLUÇÕES E PRODUTOS COM DEFEITO; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 14 — 11. DIREITO DE ARREPENDIMENTO; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 11 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA
- Fontes citadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 17 — 13. REEMBOLSOS E ESTORNOS; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 33 — ANEXO — RESUMO DAS CONDIÇÕES COMERCIAIS
- Juiz: correção 5/5; fidelidade 5/5; completude 5/5; citações 5/5.
- Justificativa de citações: As citações fornecidas correspondem exatamente às afirmações da resposta.
- Citações desnecessárias apontadas: nenhuma
- Afirmações não sustentadas: nenhuma listada
- Juiz da Etapa 9: suporte de citacoes 5/5; desnecessarias: source_id:S2.

## Revisao manual dos casos focalizados

- `refund-03`: chunks 17 e 33 continuam citados juntos. O juiz da Etapa 9 marcou source_id:S2 como redundante; o juiz atual marcou nenhuma fonte. A instrucao para citar o conjunto minimo nao eliminou a redundancia nesta execucao.
- `shipping-noanswer-01`: a resposta associa o CEP 01311-000 ao bairro Jardins, informacao ausente dos chunks enviados. O juiz nao sinalizou essa afirmacao nao sustentada.

## Escopo das validações

A validação determinística das referências verifica se os IDs citados existem no contexto enviado. Ela não comprova pertinência semântica nem necessidade da fonte. O juiz avalia suporte semântico heuristicamente, mas usou o mesmo modelo de geração e não constitui prova independente.
A busca mantém os chunks retornados pelo RRF. Esta etapa ajusta a seleção explícita de citações pelo gerador; não removeu nem reindexou chunks no ChromaDB.

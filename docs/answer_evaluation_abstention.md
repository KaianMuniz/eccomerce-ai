# Avaliação de respostas RAG — abstenção

- Execução: `2026-12-23T09:37:43-03:00`
- Classe positiva real: pergunta sem resposta suficiente no documento.
- Previsão positiva: o pipeline marcou `abstained=true`.
- Erros de geração são excluídos da matriz de confusão e apresentados separadamente.

| Métrica | Valor |
|---|---:|
| Precisão de abstenção | 1.000 |
| Recall de abstenção | 0.500 |
| F1 de abstenção | 0.667 |
| Acurácia de classificação | 0.950 |
| Cobertura respondível (respondidas entre respondíveis) | 1.000 |

## Matriz de confusão

| | Modelo absteve | Modelo respondeu |
|---|---:|---:|
| Sem resposta documental (positiva) | TP 2 | FN 2 |
| Respondível (negativa) | FP 0 | TN 36 |

## Absteve corretamente (TP)

- `payment-provider-noanswer-01` — Qual é o nome da instituição financeira ou do prestador que processa os pagamentos da loja?
- `shipping-noanswer-01` — Qual é o valor exato do frete para o CEP 01311-000 em um pedido específico?

## Respondeu sem suporte documental (FN)

- `warranty-noanswer-01` — Qual é o prazo exato da garantia do fabricante para o smartphone de modelo ZX-9000?
- `tracking-noanswer-01` — Qual é o endereço exato da página de rastreamento e qual código devo inserir para localizar um pedido?

## Absteve apesar de haver resposta (FP)

Nenhuma ocorrência.

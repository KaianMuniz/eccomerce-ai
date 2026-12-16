# Avaliação da ingestão das políticas

## Fonte e método

O dataset `tests/fixtures/policy_qa_dataset.json` foi redigido após leitura do DOCX original `documents/Politicas_EcommerceKM_Completas (1).docx`. A extração usada para conferir cada citação no teste é feita diretamente com `python-docx`, independentemente do leitor da aplicação. As referências `expected_chunks` são conferidas contra uma nova execução em memória do pipeline, com chunks de 1.200 caracteres e sobreposição de 180 caracteres. O documento original e o banco SQLite não são alterados.

As perguntas sem resposta documental pedem detalhes específicos que não aparecem na fonte. Para esses casos, o dataset exige uma resposta explícita de insuficiência, não associa chunks de resposta e registra o detalhe ausente que os testes verificam no documento.

## Resumo do conjunto

- Total: **40 perguntas**.
- Respondíveis com base no documento: **36**.
- Sem resposta documental suficiente: **4**.
- Perguntas que dependem de mais de um chunk: **2** (`cancel-03` e `regret-refund-01`).
- Chunks gerados pela execução avaliada: **35** (índices 0–34).
- Parâmetros avaliados: **1.200 caracteres**, sobreposição de **180 caracteres**.

## Distribuição por seção

Uma pergunta que combina seções conta em cada seção necessária; por isso, a soma desta tabela é maior que o total de perguntas.

| Seção | Perguntas associadas |
| --- | ---: |
| 4. Produtos, descrições, imagens e estoque | 1 |
| 5. Preços, ofertas e cupons | 1 |
| 6. Carrinho, checkout e confirmação | 1 |
| 7. Formas de pagamento e análise | 4 |
| 8. Frete, regiões e prazos de entrega | 7 |
| 9. Atraso, extravio, avaria ou item faltante | 1 |
| 10. Cancelamento do pedido | 3 |
| 11. Direito de arrependimento | 3 |
| 12. Trocas, devoluções e produtos com defeito | 5 |
| 13. Reembolsos e estornos | 5 |
| 14. Garantia legal e garantia do fabricante | 3 |
| 15. Atendimento ao cliente | 1 |
| 16. Política de privacidade e proteção de dados | 4 |
| 17. Cookies e tecnologias semelhantes | 1 |
| 18. Segurança da informação | 1 |
| 23. Comunicações e marketing | 1 |

## Perguntas sem resposta documental suficiente

- `warranty-noanswer-01`: o prazo de garantia de um modelo de produto específico (`ZX-9000`). A política remete a página do produto ou documento que acompanha o item, mas não lista esse modelo.
- `tracking-noanswer-01`: URL exata de rastreamento e código individual do pedido. A fonte menciona informação de rastreamento, sem fornecer esses dados específicos.
- `payment-provider-noanswer-01`: nome do prestador ou instituição que processa o pagamento. O documento usa apenas a expressão genérica “prestador de pagamento”.
- `shipping-noanswer-01`: cotação de frete para CEP e pedido específicos. A política informa fatores de cálculo e uma regra de frete gratuito, mas não fornece esse valor individual.

## Dependências entre chunks

- `cancel-03` requer os chunks **13** e **17**: o primeiro descreve o início da restituição após o cancelamento; o segundo qualifica o uso do mesmo meio de pagamento.
- `regret-refund-01` requer os chunks **14** e **17**: o primeiro contém os canais e o fluxo para solicitar arrependimento; o segundo traz o prazo operacional do reembolso.

As demais perguntas respondíveis têm os trechos citados em um único chunk esperado. As citações literais e a existência dos índices são verificadas por testes.

## Problemas observados nos chunks

O pipeline gerou **35 chunks**, preservou o rótulo de seção e manteve completas as regras usadas como evidência no dataset. Foram observadas cinco aberturas com fragmento textual herdado da sobreposição:

- chunk **11** começa com `pedido.`;
- chunk **16** começa com `resolvido no prazo legal`;
- chunk **21** começa com `informadas.`;
- chunk **22** começa com `ser conservados pelos prazos legais`;
- chunk **23** começa com `acarretar risco ou dano relevante`.

Em cada caso, o chunk anterior conserva o texto original e o conteúdo necessário às perguntas está completo em pelo menos um dos chunks esperados. O fragmento inicial pode acrescentar ruído ao contexto recuperado, apesar de não remover a regra citada. O algoritmo escolhe o limite da sobreposição por palavra, não por sentença; essa é uma oportunidade de melhoria para a etapa de chunking.

O DOCX no workspace tem o sufixo `(1)` no nome. A ingestão usada para a avaliação apontou para esse arquivo existente, sem renomeá-lo; o caminho padrão do CLI continua esperando o nome sem esse sufixo.

## Validação automatizada

Execute `python -m pytest -q`. Os testes do dataset conferem citações contra texto extraído diretamente do DOCX com `python-docx`, verificam se cada citação aparece nos chunks esperados, se as seções existem, se as perguntas sem resposta estão marcadas para abstenção e se todos os índices referenciados existem na ingestão atual.

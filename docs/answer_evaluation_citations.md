# Avaliação de respostas RAG — citações

- Execução: `2026-12-23T09:37:43-03:00`
- Integridade técnica verifica se cada referência citada pertence aos chunks enviados ao gerador.
- Suporte semântico é avaliado separadamente pelo juiz. Uma referência existente não prova que o chunk sustenta a resposta.

| Métrica | Valor |
|---|---:|
| Referências citadas | 55 |
| Referências presentes no contexto enviado | 55 |
| Integridade das referências não vazias | 1.000 |
| Respostas dadas sem citações | 0 |
| Falhas de validação no pipeline | 0 |
| Suporte semântico médio (juiz, 1–5) | 5.00/5 |
| Citações consideradas desnecessárias pelo juiz | 1 |

## Casos para revisão

### `refund-03` — Qual prazo operacional demonstrativo a política prevê para processar um reembolso?

- Enviadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 17 — 13. REEMBOLSOS E ESTORNOS; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 33 — ANEXO — RESUMO DAS CONDIÇÕES COMERCIAIS; S3 → `Politicas_EcommerceKM_Completas (1).docx` chunk 16 — 12. TROCAS, DEVOLUÇÕES E PRODUTOS COM DEFEITO; S4 → `Politicas_EcommerceKM_Completas (1).docx` chunk 14 — 11. DIREITO DE ARREPENDIMENTO; S5 → `Politicas_EcommerceKM_Completas (1).docx` chunk 11 — 8. FRETE, REGIÕES E PRAZOS DE ENTREGA
- Citadas: S1 → `Politicas_EcommerceKM_Completas (1).docx` chunk 17 — 13. REEMBOLSOS E ESTORNOS; S2 → `Politicas_EcommerceKM_Completas (1).docx` chunk 33 — ANEXO — RESUMO DAS CONDIÇÕES COMERCIAIS
- Integridade técnica: True; motivo: nenhum
- Suporte semântico: 5.00/5
- Justificativa: A citação fornecida (S1) contém exatamente o texto necessário para sustentar a resposta. As outras fontes citadas (S2) são redundantes para esta pergunta específica e não adicionam valor semântico ao suporte da afirmação principal.
- Citações desnecessárias: source_id:S2

# eccomerce-ai

Serviço de IA do projeto `eccomerce-ai`, isolado da aplicação Django. A API mantém conversas e mensagens em SQLite; ainda não gera respostas com IA.

## Pré-requisitos

- Python 3.10 ou superior
- `pip`
- Windows com PowerShell para os comandos abaixo

Confirme o Python no Windows:

```powershell
py -3 --version
```

## Instalação no Windows

Execute na raiz do repositório. Se `.venv` já existir e estiver quebrado, remova apenas essa pasta local antes de recriá-la.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `.env` para definir as configurações locais. O caminho abaixo é o padrão:

```dotenv
APP_NAME=eccomerce-ai
ENVIRONMENT=development
CHROMA_PERSIST_DIRECTORY=data/chroma
CHROMA_COLLECTION_NAME=eccomercekm_policy_chunks
SQLITE_DATABASE_PATH=./data/conversations.db
INGESTION_CHUNK_SIZE_CHARS=1200
INGESTION_CHUNK_OVERLAP_CHARS=180
OLLAMA_BASE_URL=http://localhost:11434
EMBEDDING_MODEL=qwen3-embedding:0.6b
OLLAMA_TIMEOUT_SECONDS=120
EMBEDDING_BATCH_SIZE=16
GENERATION_MODEL=qwen3.5:4b
GENERATION_TIMEOUT_SECONDS=180
GENERATION_TEMPERATURE=0.1
GENERATION_MAX_TOKENS=512
ANSWER_JUDGE_MODEL=qwen3.5:4b
ANSWER_JUDGE_TIMEOUT_SECONDS=180
ANSWER_JUDGE_TEMPERATURE=0.0
ANSWER_JUDGE_MAX_TOKENS=700
RAG_RETRIEVAL_TOP_K=10
RAG_MAX_CONTEXT_CHUNKS=5
RAG_MAX_CONTEXT_CHARS=10000
HYBRID_RRF_K=60
HYBRID_BM25_CANDIDATE_K=10
HYBRID_VECTOR_CANDIDATE_K=10
```

`SQLITE_DATABASE_PATH` pode ser absoluto ou relativo à raiz do projeto. A API cria as tabelas no startup se ainda não existirem. A criação não apaga nem limpa dados. Esta etapa não inclui migrações; mudanças futuras no esquema precisarão ser tratadas explicitamente.

## Inicialização e testes

Com `.venv` ativado:

```powershell
uvicorn app.main:app --reload
```

Em outro terminal, rode os testes:

```powershell
python -m pytest -q
```

Os testes usam bancos SQLite isolados no diretório temporário ignorado pelo Git e não acessam o banco de desenvolvimento.

## Ingestão de documentos

O comando padrão lê `documents/Politicas_EcommerceKM_Completas.docx`, extrai parágrafos, listas e linhas de tabelas em ordem, reconhece estilos de título e normaliza espaços sem juntar parágrafos. O leitor é separado do pipeline para permitir adicionar outro formato, como PDF, sem refazer chunking e serialização.

Com o DOCX no caminho padrão:

```powershell
python -m app.ingestion.cli
```

Para escolher outro DOCX ou ajustar os parâmetros nesta execução:

```powershell
python -m app.ingestion.cli documents/outro-documento.docx `
  --output data/processed/resultado.json `
  --chunk-size 1200 `
  --overlap 180
```

O JSON padrão é salvo em `data/processed/policy_chunks.json`, ignorado pelo Git. A execução substitui o arquivo de forma atômica em vez de acrescentar resultados; repetir o comando não duplica chunks. Nenhum embedding ou gravação no ChromaDB é feito.

Cada item contém `source`, `section`, `chunk_index` (começa em zero), `content` e `document_type`. O arquivo também registra o total e os parâmetros usados. Exemplo de formato:

```json
{
  "source": "nome-do-documento.docx",
  "document_type": "docx",
  "chunk_count": 1,
  "chunk_size_chars": 1200,
  "overlap_chars": 180,
  "chunks": [
    {
      "source": "nome-do-documento.docx",
      "section": "Título > Seção",
      "chunk_index": 0,
      "content": "Título > Seção\n\n<texto extraído do documento>",
      "document_type": "docx"
    }
  ]
}
```

O tamanho inicial é **1.200 caracteres** e a sobreposição **180 caracteres**. São valores iniciais para manter cláusulas e parágrafos de políticas manejáveis na recuperação: 1.200 caracteres correspondem aproximadamente a 200–300 tokens em texto em português, e 180 caracteres dão cerca de 15% de contexto compartilhado. A conversão em tokens varia conforme o conteúdo. O chunker mantém limites de seção, prefere limites de frases e só divide por palavra quando um bloco excede o tamanho configurado. O título da seção é repetido no início do conteúdo e também fica nos metadados.

Os valores podem ser definidos por `INGESTION_CHUNK_SIZE_CHARS` e `INGESTION_CHUNK_OVERLAP_CHARS` no `.env`, ou substituídos com `--chunk-size` e `--overlap`.

## Persistência e segurança

O SQLAlchemy mantém duas tabelas: `conversations` e `messages`. Cada mensagem pertence a uma conversa por chave estrangeira; excluir a conversa exclui suas mensagens. As chaves estrangeiras do SQLite são ativadas em cada conexão. Conversas são listadas por `updated_at`, da mais recente para a mais antiga.

Nesta etapa, `user_id` é recebido diretamente pela API para desenvolvimento e testes. Ele limita as consultas e impede que uma chamada com outro identificador leia, altere ou exclua a conversa. Isso **não é autenticação**. Na integração futura, a identidade deverá vir do backend Django autenticado e nunca de um campo enviado livremente pelo frontend.

## Endpoints

| Método | Caminho | Descrição |
| --- | --- | --- |
| `GET` | `/health` | Verifica a disponibilidade da API |
| `GET` | `/docs` | Documentação interativa Swagger |
| `GET` | `/openapi.json` | Esquema OpenAPI |
| `POST` | `/conversations` | Cria uma conversa (`user_id` obrigatório, `title` opcional) |
| `GET` | `/conversations?user_id=...` | Lista conversas do usuário por atualização mais recente |
| `GET` | `/conversations/{id}?user_id=...` | Consulta conversa e mensagens |
| `POST` | `/conversations/{id}/messages?user_id=...` | Salva uma mensagem `user` ou `assistant` |
| `DELETE` | `/conversations/{id}?user_id=...` | Exclui a conversa e suas mensagens (204) |

IDs inexistentes e conversas de outro usuário retornam o mesmo 404. Roles fora de `user` e `assistant`, conteúdo vazio e campos inválidos retornam 422. Erros inesperados do banco são registrados internamente e não expõem detalhes SQL na resposta.

## Exemplos no PowerShell

Crie uma conversa:

```powershell
$conversation = Invoke-RestMethod -Method Post `
  -Uri 'http://127.0.0.1:8000/conversations' `
  -ContentType 'application/json' `
  -Body '{"user_id":"demo-user","title":"Primeira conversa"}'
$conversation
```

Salve uma mensagem do usuário, depois uma resposta do assistente:

```powershell
$conversationId = $conversation.id
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/conversations/$conversationId/messages?user_id=demo-user" `
  -ContentType 'application/json' `
  -Body '{"role":"user","content":"Como funciona a persistência?"}'

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/conversations/$conversationId/messages?user_id=demo-user" `
  -ContentType 'application/json' `
  -Body '{"role":"assistant","content":"O histórico é salvo no SQLite."}'
```

Liste ou consulte o histórico:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/conversations?user_id=demo-user'
Invoke-RestMethod -Uri "http://127.0.0.1:8000/conversations/$conversationId`?user_id=demo-user"
```

## Dataset de avaliação das políticas

`tests/fixtures/policy_qa_dataset.json` contém perguntas respondíveis e perguntas sem resposta suficiente no documento, com respostas esperadas, seções, citações literais e índices dos chunks. O relatório de cobertura e dos limites encontrados está em `docs/policy_qa_evaluation.md`.

Os testes verificam as citações lendo o DOCX original diretamente com `python-docx` e conferem as referências contra uma nova execução do pipeline. No workspace atual, o arquivo está nomeado `documents/Politicas_EcommerceKM_Completas (1).docx`; para processá-lo, passe o caminho explicitamente:

```powershell
python -m app.ingestion.cli "documents/Politicas_EcommerceKM_Completas (1).docx"
python -m pytest -q
```

## Avaliação da recuperação

Depois de gerar `data/processed/policy_chunks.json` com o comando de ingestão acima, avalie os mecanismos sobre o mesmo dataset de 40 perguntas:

```powershell
python -m app.evaluation.run --retriever bm25
python -m app.evaluation.run --retriever vector
python -m app.evaluation.run --retriever hybrid
```

O BM25 é uma linha de base lexical e não usa embeddings. O retriever vetorial usa embeddings locais e distância cosseno. O híbrido combina as posições dos dois rankings por Reciprocal Rank Fusion (RRF), sem somar scores em escalas diferentes. Métricas de recuperação incluem somente perguntas respondíveis; perguntas sem resposta documental são listadas à parte, sem serem contadas como falhas de recuperação.

O RRF usa `k=60` por padrão. Os tamanhos iniciais de candidatos são 10 para BM25 e 10 para busca vetorial, para que a fusão tenha alternativas além do top 5 final. Configure `HYBRID_RRF_K`, `HYBRID_BM25_CANDIDATE_K` e `HYBRID_VECTOR_CANDIDATE_K` no `.env`, ou substitua por execução:

```powershell
python -m app.evaluation.run --retriever hybrid --rrf-k 60 --bm25-candidate-k 10 --vector-candidate-k 10 --top-k 5
```

Para explorar uma grade de parâmetros sem consultar novamente Ollama em cada configuração:

```powershell
python -m app.evaluation.run --retriever hybrid --sweep-hybrid
```

A varredura padrão combina `k` 20/60/100 com candidatos 5/10/20 para cada mecanismo (27 configurações) e grava `docs/retrieval_hybrid_sweep.md`. Valores podem ser passados com `--rrf-k-values`, `--bm25-candidate-k-values` e `--vector-candidate-k-values`. A ordenação da grade é exploratória: não escolha parâmetros finais apenas com as mesmas 40 perguntas; valide com perguntas novas.

Para inspecionar uma pergunta individual, incluindo chunks, pontuações e comparação com o dataset quando o texto da pergunta corresponder exatamente:

```powershell
python -m app.evaluation.run --retriever hybrid --question "Qual é o prazo para solicitar uma devolução?"
```

O avaliador também aceita `--retriever bm25|vector|hybrid`, `--dataset`, `--chunks`, `--output` e `--top-k`. Para consultas híbridas individuais, os parâmetros `--rrf-k`, `--bm25-candidate-k` e `--vector-candidate-k` usam os mesmos padrões da avaliação completa. `--top-k` deve ser pelo menos 5 para manter disponíveis Recall@5 e Precision@5.

## ChromaDB, Ollama e busca vetorial

O ChromaDB grava vetores em `CHROMA_PERSIST_DIRECTORY` e usa `CHROMA_COLLECTION_NAME`. Esse armazenamento é separado do banco SQLite de conversas. O Ollama precisa estar instalado e em execução no endereço de `OLLAMA_BASE_URL`; o modelo configurado não é baixado automaticamente.

No Windows, instale e inicie o Ollama pelo instalador oficial. Em seguida, confira o serviço e, se necessário, baixe manualmente o modelo configurado:

```powershell
ollama --version
ollama list
ollama pull qwen3-embedding:0.6b
```

`ollama pull` baixa os pesos do modelo. Só execute esse comando quando quiser fazer esse download. Depois, crie ou atualize o índice a partir dos chunks já processados:

```powershell
python -m app.ingestion.index_vectors
```

Para reconstruir integralmente a collection vetorial:

```powershell
python -m app.ingestion.index_vectors --rebuild
```

Reindexações normais preservam IDs por origem/índice, atualizam chunks modificados, removem chunks obsoletos e ignoram embeddings cujo conteúdo e modelo não mudaram. Os embeddings de uma execução são calculados antes das gravações; se uma alteração na collection falhar, o serviço tenta restaurar os registros anteriores.

Avalie os três mecanismos sobre as mesmas 40 perguntas:

```powershell
python -m app.evaluation.run --retriever bm25
python -m app.evaluation.run --retriever vector
python -m app.evaluation.run --retriever hybrid
python -m app.evaluation.run --retriever vector --question "Quais formas de pagamento a política informa que a loja aceita?"
python -m app.evaluation.run --retriever hybrid --question "Por quais meios posso solicitar o cancelamento de um pedido?"
```

Os relatórios individuais ficam em `docs/retrieval_evaluation_bm25.md`, `docs/retrieval_evaluation_vector.md` e `docs/retrieval_evaluation_hybrid.md`; a comparação dos três fica em `docs/retrieval_comparison.md`. O comando híbrido calcula as três linhas de base para uma comparação com o mesmo dataset e top K, sem sobrescrever os relatórios históricos BM25 e vetorial. Se a collection não existir, indexe os chunks primeiro. A execução vetorial requer Ollama e o modelo disponíveis; testes automatizados usam mocks e não baixam pesos.

## Geração de respostas RAG com Ollama

A camada de geração usa o endpoint HTTP local do Ollama e o modelo configurado por `GENERATION_MODEL` (padrão `qwen3.5:4b`). Esse modelo é independente de `EMBEDDING_MODEL`: trocar um não altera o outro. O cliente não baixa modelos automaticamente. Confira `ollama list`; se o modelo de geração não estiver instalado e você decidir baixá-lo, execute `ollama pull qwen3.5:4b`.

O fluxo executável de uma pergunta é Hybrid Retrieval → Context Builder → Ollama. O builder mantém a ordem de relevância, evita referências duplicadas e limita o contexto a `RAG_MAX_CONTEXT_CHUNKS` chunks e `RAG_MAX_CONTEXT_CHARS` caracteres. A saída estruturada do modelo é validada; IDs de fontes são aceitos somente quando correspondem aos chunks enviados ao modelo. Se não houver contexto, o pipeline se abstém sem chamar o LLM.

Configurações disponíveis no `.env`:

| Variável | Padrão | Uso |
| --- | --- | --- |
| `GENERATION_MODEL` | `qwen3.5:4b` | Modelo de geração; separado do modelo de embeddings |
| `GENERATION_TIMEOUT_SECONDS` | `180` | Tempo limite da chamada de geração |
| `GENERATION_TEMPERATURE` | `0.1` | Temperatura da geração |
| `GENERATION_MAX_TOKENS` | `512` | Limite de tokens de saída |
| `ANSWER_JUDGE_MODEL` | `qwen3.5:4b` | Modelo do avaliador; configuração independente do serviço de geração |
| `ANSWER_JUDGE_TIMEOUT_SECONDS` | `180` | Timeout do avaliador |
| `ANSWER_JUDGE_TEMPERATURE` | `0.0` | Temperatura do avaliador |
| `ANSWER_JUDGE_MAX_TOKENS` | `700` | Limite de tokens do avaliador |
| `RAG_RETRIEVAL_TOP_K` | `10` | Candidatos retornados pelo retriever híbrido |
| `RAG_MAX_CONTEXT_CHUNKS` | `5` | Número máximo de chunks enviados ao modelo |
| `RAG_MAX_CONTEXT_CHARS` | `10000` | Limite aproximado do texto serializado de contexto, em caracteres |

Para uma consulta pontual no terminal:

```powershell
python -m app.rag.ask --question "Qual é o prazo para solicitar uma devolução?"
```

O comando imprime JSON com a pergunta, resposta, indicador de abstenção, modelo, estratégia de recuperação e referências validadas (`source_id`, documento, chunk, seção e metadados). O pipeline também pode ser injetado diretamente em outros serviços:

```python
from app.rag.factory import create_default_pipeline

with create_default_pipeline() as rag:
    result = rag.answer("Qual é o prazo para solicitar uma devolução?")
    print(result.model_dump_json(indent=2))
```

As falhas de conexão, timeout, modelo ausente e resposta inválida são tratadas pelo cliente de geração. Testes automatizados usam mocks. O pipeline expõe `abstained`, os chunks enviados e as referências citadas para a avaliação automatizada.

### Avaliar a qualidade das respostas geradas

Com Ollama, os modelos, os chunks processados e o índice disponíveis, execute o pipeline real nas 40 perguntas e avalie cada resposta com um juiz Ollama:

```powershell
python -m app.evaluation.answers.run
```

O comando grava relatórios Markdown separados em `docs/answer_evaluation_summary.md`, `docs/answer_evaluation_abstention.md`, `docs/answer_evaluation_quality.md`, `docs/answer_evaluation_citations.md` e `docs/answer_evaluation_questions.md`. Os dados estruturados completos, incluindo conteúdo dos chunks enviados, são salvos em `data/evaluation/answer_evaluation.json`, ignorado pelo Git. A execução faz uma geração e uma avaliação por pergunta; pode levar vários minutos em modelos locais.

O JSON é também um checkpoint atômico, atualizado após cada item. Ao executar novamente, o comando valida dataset e configuração, preserva itens com geração e avaliação concluídas e processa somente itens ausentes ou incompletos. Se dataset ou configuração divergirem, a retomada para sem substituir o checkpoint existente. Gerações já salvas com falha apenas no juiz são reaproveitadas e somente o juiz é chamado novamente.

Precisão, recall e F1 de abstenção usam como classe positiva “pergunta sem resposta suficiente no documento”; a previsão positiva é `abstained=true`. Erros técnicos são contados e excluídos da matriz de confusão. Correção, fidelidade, completude e suporte semântico das citações recebem notas de 1 a 5 com justificativas de um LLM juiz. Essas notas são avaliações heurísticas, não verdade absoluta. Por padrão, geração e juiz usam `qwen3.5:4b` em serviços e prompts separados; usar o mesmo modelo pode introduzir viés de autoavaliação.

O juiz recebe pergunta, critério esperado, resposta gerada e chunks de contexto enviados. Ele é instruído a ignorar conhecimento externo. A integridade técnica das referências é calculada pela correspondência entre IDs citados e IDs de chunks enviados; o suporte semântico da fonte é avaliado separadamente pelo juiz. Isso evita tratar a mera presença de uma citação como prova de fidelidade. A execução não altera o dataset nem os relatórios históricos de recuperação.

## Estrutura

```text
app/
  api/routes/      Endpoints HTTP
  core/            Configurações
  db/              Engine, sessões e Base SQLAlchemy
  embeddings/       Cliente local de embeddings via Ollama
  generation/       Cliente HTTP de chat local via Ollama
  evaluation/      Avaliação lexical e vetorial de recuperação
  models/          Conversation e Message
  schemas/         Schemas Pydantic
  services/        Operações de persistência
  memory/          Componentes da memória conversacional
  rag/              Recuperação, montagem de contexto e pipeline RAG
  ingestion/        Leitores, normalização, chunking, pipeline e CLI
data/
  conversations.db Banco local (ignorado pelo Git)
  processed/        JSON de chunks (ignorado pelo Git)
  chroma/           Índice vetorial local persistente (ignorado pelo Git)
tests/              Testes da API e da persistência
```

O projeto implementa embeddings locais, recuperação vetorial com ChromaDB/Ollama, BM25, fusão híbrida RRF e geração pontual de respostas baseada no contexto com um LLM local. Esta etapa não cria endpoint ou interface de chat, memória conversacional avançada, MCP ou integração com Django. O documento disponível no workspace é `documents/Politicas_EcommerceKM_Completas (1).docx`; o comando de ingestão aceita esse caminho explicitamente, conforme mostrado acima. O índice em `data/chroma/` e os documentos em `documents/` são dados locais ignorados pelo Git.

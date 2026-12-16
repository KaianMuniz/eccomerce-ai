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

Depois de gerar `data/processed/policy_chunks.json` com o comando de ingestão acima, execute a busca lexical BM25 contra as perguntas do dataset:

```powershell
python -m app.evaluation.run --retriever bm25
```

O relatório atual é gravado em `docs/retrieval_evaluation_bm25.md`; o arquivo histórico `docs/retrieval_evaluation.md` não é sobrescrito. A estratégia compara termos após normalizar maiúsculas/minúsculas e acentos; não usa embeddings e não é busca semântica. Métricas de recuperação incluem somente perguntas respondíveis. As perguntas marcadas sem resposta documental são listadas à parte e não contam como falhas de recuperação.

Para inspecionar uma pergunta individual, incluindo chunks, pontuações e comparação com o dataset quando o texto da pergunta corresponder exatamente:

```powershell
python -m app.evaluation.run --retriever bm25 --question "Qual é o prazo para solicitar uma devolução?"
```

O avaliador também aceita `--dataset`, `--chunks`, `--output` e `--top-k` para selecionar entradas, arquivo do relatório e quantidade recuperada. `--top-k` deve ser pelo menos 5 para manter disponíveis Recall@5 e Precision@5.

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

Avalie os dois mecanismos sobre as mesmas 40 perguntas:

```powershell
python -m app.evaluation.run --retriever bm25
python -m app.evaluation.run --retriever vector
python -m app.evaluation.run --retriever vector --question "Quais formas de pagamento a política informa que a loja aceita?"
```

Os relatórios são `docs/retrieval_evaluation_bm25.md`, `docs/retrieval_evaluation_vector.md` e `docs/retrieval_comparison.md`. Se a collection ainda não existir, o avaliador vetorial informa o comando de indexação. A execução vetorial requer Ollama e o modelo disponíveis; seus testes automatizados usam mocks e não baixam pesos.

## Estrutura

```text
app/
  api/routes/      Endpoints HTTP
  core/            Configurações
  db/              Engine, sessões e Base SQLAlchemy
  embeddings/       Cliente local de embeddings via Ollama
  evaluation/      Avaliação lexical e vetorial de recuperação
  models/          Conversation e Message
  schemas/         Schemas Pydantic
  services/        Operações de persistência
  memory/          Componentes da memória conversacional
  rag/              ChromaDB persistente e retriever vetorial
  ingestion/        Leitores, normalização, chunking, pipeline e CLI
data/
  conversations.db Banco local (ignorado pelo Git)
  processed/        JSON de chunks (ignorado pelo Git)
  chroma/           Índice vetorial local persistente (ignorado pelo Git)
tests/              Testes da API e da persistência
```

Esta etapa implementa embeddings locais e recuperação vetorial com ChromaDB/Ollama, além da linha de base lexical BM25. Ainda não implementa geração de respostas, chat, memória conversacional, MCP ou integração com Django. O documento disponível no workspace é `documents/Politicas_EcommerceKM_Completas (1).docx`; o comando de ingestão aceita esse caminho explicitamente, conforme mostrado acima. O índice em `data/chroma/` e os documentos em `documents/` são dados locais ignorados pelo Git.

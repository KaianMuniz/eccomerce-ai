class EmbeddingError(RuntimeError):
    """Falha ao solicitar ou validar embeddings."""


class EmbeddingConnectionError(EmbeddingError):
    """O servidor local de embeddings não pôde ser acessado."""


class EmbeddingModelNotFoundError(EmbeddingError):
    """O modelo configurado não está instalado no Ollama."""


class EmbeddingResponseError(EmbeddingError):
    """A resposta do servidor não contém vetores válidos e consistentes."""

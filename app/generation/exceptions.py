class GenerationError(RuntimeError):
    """Falha ao solicitar ou validar uma geração de texto."""


class GenerationConnectionError(GenerationError):
    """O serviço local de geração não pôde ser acessado."""


class GenerationTimeoutError(GenerationError):
    """A geração excedeu o tempo limite configurado."""


class GenerationModelNotFoundError(GenerationError):
    """O modelo de geração configurado não está disponível no Ollama."""


class GenerationResponseError(GenerationError):
    """O Ollama retornou uma resposta de geração inválida."""

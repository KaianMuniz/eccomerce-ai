class VectorIndexError(RuntimeError):
    """Falha ao abrir, consultar ou atualizar o índice vetorial."""


class VectorIndexNotFoundError(VectorIndexError):
    """A collection configurada ainda não foi criada/indexada."""


class VectorIndexConfigurationError(VectorIndexError):
    """A collection contém configurações incompatíveis com o modelo atual."""


class VectorIndexConsistencyError(VectorIndexError):
    """Uma atualização falhou e também não foi possível restaurar o estado anterior."""

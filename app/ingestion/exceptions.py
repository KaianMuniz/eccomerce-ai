class IngestionError(Exception):
    """Erro esperado ao ler ou processar um documento."""


class DocumentNotFoundError(IngestionError):
    """O arquivo de entrada não existe ou não é um arquivo regular."""


class UnsupportedDocumentTypeError(IngestionError):
    """Ainda não existe um leitor para a extensão informada."""


class DocumentReadError(IngestionError):
    """O documento existe, mas não pôde ser lido."""


class InvalidDocumentError(IngestionError):
    """O arquivo não contém um DOCX válido."""


class EmptyDocumentError(IngestionError):
    """O documento não contém texto que possa ser ingerido."""

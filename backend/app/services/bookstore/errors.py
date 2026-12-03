"""Errors the book store reports to its caller."""


class StoreUnavailable(RuntimeError):
    """Qdrant, the embedding model or the local index cannot be used right now."""


class BookNotFound(ValueError):
    """The name given does not pick out exactly one loaded book."""

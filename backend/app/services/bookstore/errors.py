"""Errors the book store reports to its caller."""


class StoreUnavailable(RuntimeError):
    """Qdrant, the embedding model or the local index cannot be used right now."""

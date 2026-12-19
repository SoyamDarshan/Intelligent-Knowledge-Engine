"""Errors the book store reports to its caller."""


class StoreUnavailable(RuntimeError):  # noqa: N818 baseline
    """Qdrant, the embedding model or the local index cannot be used right now."""


class BookNotFound(ValueError):  # noqa: N818 baseline
    """The name given does not pick out exactly one loaded book."""

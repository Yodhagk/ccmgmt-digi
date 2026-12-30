class DomainError(Exception):
    """A business rule was violated. Rendered as an HTTP error with a readable message."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message = message
        self.status = status


class NotFound(DomainError):
    def __init__(self, what: str = "Record"):
        super().__init__(f"{what} not found", 404)

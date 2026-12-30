from ..core.errors import DomainError


def calc(function, *args, **kwargs):
    """Turn a calculation's ValueError into a readable 422."""
    try:
        return function(*args, **kwargs)
    except ValueError as exc:
        raise DomainError(str(exc))

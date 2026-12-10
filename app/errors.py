class DomainError(Exception):
    code = "DOMAIN_ERROR"


class NotFound(DomainError):
    code = "NOT_FOUND"


class AlreadyExists(DomainError):
    code = "ALREADY_EXISTS"


class Conflict(DomainError):
    code = "CONFLICT"


class InvalidInput(DomainError):
    code = "INVALID_INPUT"


class Forbidden(DomainError):
    code = "FORBIDDEN"

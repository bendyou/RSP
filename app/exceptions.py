from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from app.errors import AlreadyExists, Conflict, DomainError, InvalidInput, NotFound


STATUS_CODES = {
    NotFound: 404,
    AlreadyExists: 409,
    Conflict: 409,
    InvalidInput: 400,
}


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        status = next((value for error, value in STATUS_CODES.items() if isinstance(exc, error)), 500)
        return Response({"error": {"code": exc.code, "message": str(exc)}}, status=status)
    response = drf_exception_handler(exc, context)
    if response is not None and isinstance(exc, ValidationError):
        response.data = {"error": {"code": "VALIDATION_ERROR", "details": response.data}}
    return response

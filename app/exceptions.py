import logging
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound as DRFNotFound, ParseError, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from app.errors import AlreadyExists, Conflict, DomainError, Forbidden, InvalidInput, NotFound

logger = logging.getLogger("commandx.errors")


def error_body(code, message, details, request_id):
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "requestId": request_id,
            "timestamp": timezone.now().isoformat().replace("+00:00", "Z"),
        }
    }


def flatten_details(value, field=""):
    result = []
    if isinstance(value, dict):
        for key, item in value.items():
            result.extend(flatten_details(item, str(key)))
    elif isinstance(value, (list, tuple)):
        for item in value:
            result.extend(flatten_details(item, field))
    else:
        result.append({"field": field, "issue": str(value)})
    return result


def exception_handler(exc, context):
    request = context.get("request")
    request_id = getattr(request, "request_id", "")
    if isinstance(exc, DomainError):
        if isinstance(exc, Forbidden):
            status, code = 403, "FORBIDDEN"
        elif isinstance(exc, NotFound):
            status, code = 404, "NOT_FOUND"
        elif isinstance(exc, AlreadyExists):
            status, code = 409, "CONFLICT"
        elif isinstance(exc, Conflict):
            status, code = 409, "CONFLICT"
        elif isinstance(exc, InvalidInput):
            status, code = 400, "INVALID_INPUT"
        else:
            status, code = 400, exc.code
        body = error_body(code, str(exc), [], request_id)
        return Response(body, status=status)

    response = drf_exception_handler(exc, context)
    if isinstance(exc, ValidationError):
        status, code, message = 400, "VALIDATION_ERROR", "Проверьте поля запроса"
        details = flatten_details(response.data if response else exc.detail)
    elif isinstance(exc, ParseError):
        status, code, message = 400, "MALFORMED_JSON", "Некорректный JSON или неизвестное поле"
        details = flatten_details(response.data if response else exc.detail)
    elif isinstance(exc, DRFNotFound):
        status, code, message, details = 404, "NOT_FOUND", "Ресурс не найден", []
    elif isinstance(exc, PermissionDenied):
        status, code, message, details = 403, "FORBIDDEN", "Недостаточно прав", []
    elif isinstance(exc, APIException):
        status = exc.status_code
        code = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 409: "CONFLICT"}.get(status, "API_ERROR")
        message = str(exc.detail)
        details = flatten_details(response.data if response else exc.detail)
    else:
        logger.exception("requestId=%s request failed", request_id)
        status, code, message, details = 500, "INTERNAL_ERROR", "internal server error", []

    return Response(error_body(code, message, details, request_id), status=status)

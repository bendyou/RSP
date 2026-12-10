import json
import logging
from time import perf_counter
from uuid import uuid4

logger = logging.getLogger("commandx.access")


class RequestInfoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = uuid4().hex
        request.request_id = request_id
        started = perf_counter()
        response = self.get_response(request)
        response["X-Request-ID"] = request_id
        user = getattr(request, "user", None)
        entry = {
            "requestId": request_id,
            "method": request.method,
            "path": request.path,
            "status": response.status_code,
            "latencyMs": round((perf_counter() - started) * 1000, 2),
            "userId": getattr(user, "id", None),
        }
        logger.info(json.dumps(entry, ensure_ascii=False))
        return response

from django.conf import settings
from django.db import DatabaseError, connections
from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response

from app.service import get_health


@api_view(["GET"])
def health(request):
    data = get_health(settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
        data.update(status="UP", db="UP")
        return Response(data)
    except DatabaseError:
        data.update(status="DOWN", db="DOWN")
        return Response(data, status=503)


urlpatterns = [path("api/v1/health", health)]

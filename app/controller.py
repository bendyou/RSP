from django.conf import settings
from django.db import DatabaseError, connections
from django.http import JsonResponse
from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response

from app.repository.django import DjangoMetricRepository, DjangoServerRepository
from app.exceptions import error_body
from app.serializers import MetricResponseSerializer, MetricWriteSerializer, ServerIDSerializer, ServerListQuerySerializer, ServerResponseSerializer, ServerWriteSerializer
from app.service import MetricService, ServerService, get_health

servers = ServerService(DjangoServerRepository())
metrics = MetricService(DjangoServerRepository(), DjangoMetricRepository())


def owner_id(request):
    user = getattr(request, "user", None)
    return getattr(user, "id", None)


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


@api_view(["GET", "POST"])
def server_collection(request):
    if request.method == "GET":
        query = ServerListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        rows = servers.list(owner_id(request), **query.validated_data)
        return Response(ServerResponseSerializer(rows, many=True).data)
    serializer = ServerWriteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    server = servers.create(owner_id(request), **serializer.validated_data)
    location = request.build_absolute_uri(f"/api/v1/servers/{server.id}/")
    return Response(ServerResponseSerializer(server).data, status=201, headers={"Location": location})


@api_view(["GET", "PUT", "DELETE"])
def server_detail(request, server_id):
    id_data = ServerIDSerializer(data={"id": server_id})
    id_data.is_valid(raise_exception=True)
    server_id = id_data.validated_data["id"]
    current_owner = owner_id(request)
    if request.method == "GET":
        return Response(ServerResponseSerializer(servers.get(server_id, current_owner)).data)
    if request.method == "PUT":
        current_server = servers.get(server_id, current_owner)
        serializer = ServerWriteSerializer(instance=current_server, data=request.data)
        serializer.is_valid(raise_exception=True)
        server = servers.update(server_id, current_owner, **serializer.validated_data)
        return Response(ServerResponseSerializer(server).data)
    servers.delete(server_id, current_owner)
    return Response(status=204)


@api_view(["GET", "POST"])
def server_metrics(request, server_id):
    id_data = ServerIDSerializer(data={"id": server_id})
    id_data.is_valid(raise_exception=True)
    server_id = id_data.validated_data["id"]
    query = ServerListQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    if request.method == "GET":
        rows = metrics.list(owner_id(request), server_id, **query.validated_data)
        return Response(MetricResponseSerializer(rows, many=True).data)
    serializer = MetricWriteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    metric = metrics.create(owner_id(request), server_id, **serializer.validated_data)
    return Response(MetricResponseSerializer(metric).data, status=201)


urlpatterns = [
    path("api/v1/health", health),
    path("api/v1/servers/", server_collection),
    path("api/v1/servers/<str:server_id>/", server_detail),
    path("api/v1/servers/<str:server_id>/metrics/", server_metrics),
]



def not_found(request, exception):
    return JsonResponse(error_body("NOT_FOUND", "Ресурс не найден", [], getattr(request, "request_id", "")), status=404)


handler404 = not_found

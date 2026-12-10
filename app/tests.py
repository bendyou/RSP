from types import SimpleNamespace
from unittest import TestCase as UnitTestCase
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APITestCase

from app.errors import AlreadyExists, Conflict, InvalidInput, NotFound
from app.repository.django import DjangoMetricRepository, DjangoServerRepository, DjangoUserRepository
from app.service import MetricService


class RepositoryTests(TestCase):
    def setUp(self):
        self.users = DjangoUserRepository()
        self.servers = DjangoServerRepository()
        self.user = self.users.create("student@example.test", "password123")

    def test_user_password_is_hashed_and_found_by_email(self):
        user = self.users.get_by_email("student@example.test")
        self.assertTrue(user.check_password("password123"))

    def test_server_can_be_created_and_read(self):
        server = self.servers.create(self.user.id, name="Test", host="127.0.0.1", username="student")
        self.assertEqual(self.servers.get_by_id(server.id, self.user.id).host, "127.0.0.1")

    def test_server_list_obeys_limit(self):
        for name in ("One", "Two", "Three"):
            self.servers.create(self.user.id, name=name, host="127.0.0.1", username="student")
        self.assertEqual(len(self.servers.list(self.user.id, limit=2)), 2)

    def test_duplicate_server_name_maps_to_domain_error(self):
        self.servers.create(self.user.id, name="Same", host="127.0.0.1", username="student")
        with self.assertRaises(AlreadyExists):
            self.servers.create(self.user.id, name="Same", host="127.0.0.2", username="student")

    def test_delete_and_missing_record(self):
        server = self.servers.create(self.user.id, name="Delete", host="127.0.0.1", username="student")
        self.servers.delete(server.id, self.user.id)
        with self.assertRaises(NotFound):
            self.servers.get_by_id(server.id, self.user.id)

    def test_email_lookup_does_not_run_sql_from_input(self):
        with self.assertRaises(NotFound):
            self.users.get_by_email("' OR 1=1 --")

    def test_database_check_constraint_becomes_invalid_input(self):
        server = self.servers.create(self.user.id, name="Metrics", host="127.0.0.1", username="student")
        metrics = DjangoMetricRepository()
        with self.assertRaises(InvalidInput):
            metrics.create(server.id, cpu_percent=101, memory_percent=50, disk_percent=50)


class FakeServerRepository:
    def __init__(self, active=True, exists=True):
        self.server = SimpleNamespace(is_active=active) if exists else None

    def get_by_id(self, server_id, owner_id=None):
        if self.server is None:
            raise NotFound("Запись не найдена")
        return self.server


class FakeMetricRepository:
    def create(self, server_id, **values):
        return {"server_id": server_id, **values}

    def list(self, server_id, limit, offset):
        return []


class MetricServiceTests(UnitTestCase):
    def test_metric_is_created_for_an_active_server(self):
        service = MetricService(FakeServerRepository(), FakeMetricRepository())
        result = service.create(None, 1, cpu_percent=20, memory_percent=40, disk_percent=60)
        self.assertEqual(result["server_id"], 1)

    def test_metric_value_above_100_is_rejected(self):
        service = MetricService(FakeServerRepository(), FakeMetricRepository())
        with self.assertRaises(InvalidInput):
            service.create(None, 1, cpu_percent=101, memory_percent=40, disk_percent=60)

    def test_metrics_are_rejected_for_a_paused_server(self):
        service = MetricService(FakeServerRepository(active=False), FakeMetricRepository())
        with self.assertRaises(Conflict):
            service.create(None, 1, cpu_percent=20, memory_percent=40, disk_percent=60)


class HTTPErrorTests(APITestCase):
    path = "/api/v1/servers/"
    valid_server = {
        "name": "Student server",
        "host": "example.test",
        "username": "student",
        "auth_type": "password",
        "password": "test-password",
    }

    def test_validation_error_lists_the_field_and_request_id(self):
        response = self.client.post(self.path, {**self.valid_server, "name": ""}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")
        self.assertTrue(any(item["field"] == "name" for item in response.data["error"]["details"]))
        self.assertEqual(response["X-Request-ID"], response.data["error"]["requestId"])

    def test_missing_server_returns_404(self):
        response = self.client.get("/api/v1/servers/999999/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "NOT_FOUND")

    def test_server_error_hides_internal_message(self):
        with patch("app.controller.servers.create", side_effect=RuntimeError("private-debug-message")):
            response = self.client.post(self.path, self.valid_server, format="json")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data["error"]["message"], "internal server error")
        self.assertNotIn("private-debug-message", str(response.data))
        self.assertEqual(response["X-Request-ID"], response.data["error"]["requestId"])

    def test_auth_type_requires_its_matching_credential(self):
        response = self.client.post(self.path, {
            "name": "Key server",
            "host": "example.test",
            "username": "student",
            "auth_type": "private_key",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(any(item["field"] == "private_key" for item in response.data["error"]["details"]))

    def test_malformed_json_is_rejected(self):
        response = self.client.generic("POST", self.path, b"{broken", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "MALFORMED_JSON")

    def test_unknown_json_field_is_rejected(self):
        response = self.client.post(self.path, {**self.valid_server, "role": "admin"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "MALFORMED_JSON")

    def test_invalid_limit_is_rejected(self):
        response = self.client.get(self.path, {"limit": 1000})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")
        self.assertTrue(any(item["field"] == "limit" for item in response.data["error"]["details"]))

    def test_nonnumeric_path_id_is_a_validation_error(self):
        response = self.client.get("/api/v1/servers/abc/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")

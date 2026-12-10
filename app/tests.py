from types import SimpleNamespace
from unittest import TestCase as UnitTestCase
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase
from rest_framework.test import APITestCase

from app.errors import AlreadyExists, Conflict, Forbidden, InvalidInput, NotFound
from app.repository.django import DjangoMetricRepository, DjangoServerRepository, DjangoUserRepository
from app.service import MetricService
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken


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

    def setUp(self):
        user = DjangoUserRepository().create("http@example.test", "test-password")
        self.client.force_authenticate(user=user)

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


class AuthHTTPTests(APITestCase):
    register_path = "/api/v1/auth/register"
    login_path = "/api/v1/auth/login"

    def register_user(self, email):
        return self.client.post(self.register_path, {"email": email, "password": "StrongPass123"}, format="json")

    def login_user(self, email):
        return self.client.post(self.login_path, {"email": email, "password": "StrongPass123"}, format="json")

    def test_registration_returns_user_without_password(self):
        response = self.register_user("student@example.test")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["role"], "user")
        self.assertNotIn("password", response.data)
        self.assertNotIn("password_hash", response.data)

    def test_duplicate_email_returns_conflict(self):
        self.register_user("student@example.test")
        response = self.register_user("STUDENT@example.test")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "CONFLICT")

    def test_login_returns_signed_token_with_user_and_role(self):
        registered = self.register_user("student@example.test")
        response = self.login_user("student@example.test")
        self.assertEqual(response.status_code, 200)
        token = AccessToken(response.data["accessToken"])
        self.assertEqual(token["role"], "user")
        self.assertEqual(token["userId"], str(registered.data["id"]))
        self.assertEqual(response.data["expiresIn"], 3600)

    def test_bad_login_uses_one_generic_message(self):
        self.register_user("student@example.test")
        bad_password = self.client.post(self.login_path, {"email": "student@example.test", "password": "WrongPass123"}, format="json")
        unknown_email = self.client.post(self.login_path, {"email": "missing@example.test", "password": "WrongPass123"}, format="json")
        self.assertEqual(bad_password.status_code, 401)
        self.assertEqual(bad_password.data["error"]["message"], "invalid email or password")
        self.assertEqual(bad_password.data["error"]["message"], unknown_email.data["error"]["message"])

    def test_protected_server_requires_token(self):
        response = self.client.get("/api/v1/servers/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"]["code"], "UNAUTHORIZED")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token")
        invalid = self.client.get("/api/v1/servers/")
        self.assertEqual(invalid.status_code, 401)
        self.assertEqual(invalid.data["error"]["code"], "UNAUTHORIZED")

    def test_user_cannot_open_admin_endpoint(self):
        self.register_user("student@example.test")
        token = self.login_user("student@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/v1/admin/users/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "FORBIDDEN")

    def test_user_cannot_read_another_users_server(self):
        self.register_user("owner@example.test")
        owner_token = self.login_user("owner@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_token}")
        created = self.client.post("/api/v1/servers/", {
            "name": "Owned server",
            "host": "server.example.test",
            "username": "student",
            "auth_type": "password",
            "password": "ssh-secret",
        }, format="json")
        server_id = created.data["id"]
        self.register_user("other@example.test")
        other_token = self.login_user("other@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {other_token}")
        response = self.client.get(f"/api/v1/servers/{server_id}/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "FORBIDDEN")

    def test_admin_can_open_admin_endpoint_and_other_users_server(self):
        self.register_user("owner@example.test")
        owner_token = self.login_user("owner@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_token}")
        created = self.client.post("/api/v1/servers/", {
            "name": "Owned server",
            "host": "server.example.test",
            "username": "student",
            "auth_type": "password",
            "password": "ssh-secret",
        }, format="json")
        server_id = created.data["id"]
        User = get_user_model()
        admin = User.objects.create_user(username="admin@example.test", email="admin@example.test", password="StrongPass123", is_staff=True)
        admin_token = self.login_user("admin@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        self.assertEqual(self.client.get("/api/v1/admin/users/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/servers/{server_id}/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/servers/").data[0]["id"], server_id)

    def test_admin_can_read_another_users_metrics(self):
        self.register_user("owner@example.test")
        owner_token = self.login_user("owner@example.test").data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_token}")
        created = self.client.post("/api/v1/servers/", {
            "name": "Owned server",
            "host": "server.example.test",
            "username": "student",
            "auth_type": "password",
            "password": "ssh-secret",
        }, format="json")
        server_id = created.data["id"]
        admin = get_user_model().objects.create_user(username="admin@example.test", email="admin@example.test", password="StrongPass123", is_staff=True)
        admin_token = self.login_user(admin.email).data["accessToken"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        response = self.client.get(f"/api/v1/servers/{server_id}/metrics/")
        self.assertEqual(response.status_code, 200)


class EndToEndTests(APITestCase):
    def test_user_server_lifecycle(self):
        email = f"student-{uuid4().hex}@example.test"
        registered = self.client.post("/api/v1/auth/register", {
            "email": email,
            "password": "StrongPass123",
        }, format="json")
        self.assertEqual(registered.status_code, 201)

        login = self.client.post("/api/v1/auth/login", {
            "email": email,
            "password": "StrongPass123",
        }, format="json")
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['accessToken']}")

        server_data = {
            "name": "E2E server",
            "host": "server.example.test",
            "username": "student",
            "auth_type": "password",
            "password": "ssh-secret",
        }
        created = self.client.post("/api/v1/servers/", server_data, format="json")
        self.assertEqual(created.status_code, 201)
        server_id = created.data["id"]
        self.assertEqual(self.client.get("/api/v1/servers/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/servers/{server_id}/").status_code, 200)

        duplicate = self.client.post("/api/v1/servers/", server_data, format="json")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(self.client.delete(f"/api/v1/servers/{server_id}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/v1/servers/{server_id}/").status_code, 404)

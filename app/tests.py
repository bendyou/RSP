from django.test import TestCase

from app.errors import AlreadyExists, InvalidInput, NotFound
from app.repository.django import DjangoMetricRepository, DjangoServerRepository, DjangoUserRepository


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

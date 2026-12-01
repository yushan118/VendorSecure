"""TC09 and objective O4: the audit log cannot be altered."""
import unittest

from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from apps.audit import service
from apps.audit.models import AuditLog


class AuditTests(TestCase):
    def test_rows_are_chained_and_verify(self):
        a = service.log("one", None, "x", "1")
        b = service.log("two", None, "x", "2")
        self.assertEqual(b.prev_hash, a.entry_hash)
        self.assertEqual(service.verify_chain(), (True, None))

    @unittest.skipUnless(connection.vendor == "postgresql", "append-only trigger is installed on PostgreSQL only")
    def test_tc09_update_and_delete_are_blocked_by_the_database(self):
        row = service.log("sample", None, "x", "1")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditLog.objects.filter(pk=row.pk).update(action="tampered")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditLog.objects.filter(pk=row.pk).delete()
        row.refresh_from_db()
        self.assertEqual(row.action, "sample")

    @unittest.skipUnless(connection.vendor == "postgresql", "append-only trigger is installed on PostgreSQL only")
    def test_inserts_still_work_after_a_blocked_change(self):
        row = service.log("first", None, "x", "1")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditLog.objects.filter(pk=row.pk).update(action="tampered")
        service.log("second", None, "x", "2")
        self.assertEqual(AuditLog.objects.count(), 2)

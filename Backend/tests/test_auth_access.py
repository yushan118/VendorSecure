"""TC01-TC04 (sign-in, MFA, access control) and objective O1."""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.audit.models import AuditLog

from .helpers import PASSWORD, client_for, make_user, make_vendor


class SignInTests(TestCase):
    def test_tc01_password_then_code_issues_tokens(self):
        user = make_user("analyst", email="a@test.example")
        c = APIClient()
        r = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["mfa_required"])
        code = mfa.current_code(mfa.get_device(user))
        r2 = c.post("/api/auth/mfa/verify/", {"mfa_token": r.data["mfa_token"], "code": code}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertIn("access", r2.data)
        self.assertEqual(r2.data["user"]["role"], "analyst")
        self.assertTrue(AuditLog.objects.filter(action="login_success", actor=user).exists())

    def test_tc02_wrong_code_is_rejected_and_logged(self):
        user = make_user("analyst", email="b@test.example")
        c = APIClient()
        token = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json").data["mfa_token"]
        good = mfa.current_code(mfa.get_device(user))
        wrong = str((int(good) + 7) % 1000000).zfill(6)
        r = c.post("/api/auth/mfa/verify/", {"mfa_token": token, "code": wrong}, format="json")
        self.assertEqual(r.status_code, 401)
        self.assertNotIn("access", r.data)
        self.assertTrue(AuditLog.objects.filter(action="mfa_failed", actor=user).exists())

    def test_wrong_password_is_rejected_and_logged_without_the_email(self):
        user = make_user("analyst", email="c@test.example")
        r = APIClient().post("/api/auth/login/", {"email": user.email, "password": "wrong"}, format="json")
        self.assertEqual(r.status_code, 401)
        row = AuditLog.objects.get(action="login_failed")
        self.assertNotIn("c@test.example", str(row.detail) + row.entity_id)

    def test_staff_account_without_mfa_device_cannot_sign_in(self):
        user = make_user("analyst", email="d@test.example", with_mfa=False)
        r = APIClient().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_vendor_signs_in_with_password_only(self):
        user = make_user("vendor", vendor=make_vendor(), email="v@test.example")
        r = APIClient().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)

    def test_expired_or_garbage_mfa_token_is_rejected(self):
        r = APIClient().post("/api/auth/mfa/verify/", {"mfa_token": "garbage", "code": "123456"}, format="json")
        self.assertEqual(r.status_code, 401)


class AccessControlTests(TestCase):
    def test_tc03_no_token_gives_401(self):
        self.assertEqual(APIClient().get("/api/vendors/").status_code, 401)

    def test_tc04_vendor_role_gets_403_on_analyst_route(self):
        vendor_user = make_user("vendor", vendor=make_vendor())
        self.assertEqual(client_for(vendor_user).get("/api/vendors/").status_code, 403)

    def test_analyst_and_ciso_can_read_the_queue(self):
        for role in ("analyst", "ciso"):
            self.assertEqual(client_for(make_user(role)).get("/api/vendors/").status_code, 200)

    def test_audit_log_is_for_ciso_and_admin_only(self):
        self.assertEqual(client_for(make_user("analyst")).get("/api/audit-log/").status_code, 403)
        self.assertEqual(client_for(make_user("vendor", vendor=make_vendor())).get("/api/audit-log/").status_code, 403)
        self.assertEqual(client_for(make_user("ciso")).get("/api/audit-log/").status_code, 200)
        self.assertEqual(client_for(make_user("admin")).get("/api/audit-log/").status_code, 200)

    def test_ciso_cannot_approve(self):
        r = client_for(make_user("ciso")).post("/api/playbook-executions/00000000-0000-0000-0000-000000000000/approve/")
        self.assertEqual(r.status_code, 403)

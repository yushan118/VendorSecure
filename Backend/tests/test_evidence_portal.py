"""TC10 and US05: evidence upload rules, vendor isolation, integrity check, and the vendor questionnaire."""
import tempfile

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.audit.models import AuditLog
from apps.evidence.models import EvidenceFile
from apps.vendors.controls import CONTROL_KEYS

from .helpers import client_for, make_assessment, make_user, make_vendor

TMP = tempfile.mkdtemp()
LOCAL = {"default": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {"location": TMP}},
         "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}


@override_settings(STORAGES=LOCAL, STORAGE_BACKEND="local")
class EvidenceTests(TestCase):
    def setUp(self):
        self.vendor = make_vendor("Vendor A")
        self.assessment = make_assessment(self.vendor)
        self.vuser = make_user("vendor", vendor=self.vendor)
        self.c = client_for(self.vuser)

    def _upload(self, name="policy.pdf", content=b"%PDF-1.4 sample", client=None, assessment=None):
        f = SimpleUploadedFile(name, content, content_type="application/octet-stream")
        return (client or self.c).post("/api/evidence/", {
            "assessment_id": str((assessment or self.assessment).id), "evidence_type": "policy_pack", "file": f},
            format="multipart")

    def test_valid_pdf_is_stored_hashed_and_logged(self):
        r = self._upload()
        self.assertEqual(r.status_code, 201)
        ev = EvidenceFile.objects.get()
        self.assertEqual(len(ev.sha256), 64)
        self.assertTrue(ev.object_key.startswith("evidence/"))
        self.assertNotIn("policy", ev.object_key)             # original file name is not used for storage
        self.assertTrue(AuditLog.objects.filter(action="evidence_uploaded").exists())

    def test_tc10_exe_is_rejected(self):
        r = self._upload("setup.exe", b"MZ\x90\x00")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(EvidenceFile.objects.exists())

    def test_tc10_file_over_ten_megabytes_is_rejected(self):
        r = self._upload("big.pdf", b"%PDF" + b"0" * (10 * 1024 * 1024 + 1))
        self.assertEqual(r.status_code, 400)

    def test_renamed_executable_is_rejected_by_content(self):
        self.assertEqual(self._upload("report.pdf", b"MZ\x90\x00").status_code, 400)

    def test_vendor_cannot_upload_to_another_vendors_assessment(self):
        other = make_assessment(make_vendor("Vendor B"))
        self.assertEqual(self._upload(assessment=other).status_code, 404)

    def test_vendor_sees_only_its_own_files(self):
        self._upload()
        other_user = make_user("vendor", vendor=make_vendor("Vendor C"))
        self.assertEqual(client_for(other_user).get("/api/evidence/").data["results"], [])

    def test_analyst_gets_a_link_and_the_download_matches(self):
        self._upload(content=b"%PDF-1.4 hello")
        ev = EvidenceFile.objects.get()
        analyst = client_for(make_user("analyst"))
        r = analyst.get(f"/api/evidence/{ev.id}/download-url/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["expires_in"], 300)
        d = self.client.get(r.data["url"])
        self.assertEqual(d.status_code, 200)
        self.assertEqual(b"".join(d.streaming_content), b"%PDF-1.4 hello")
        self.assertTrue(AuditLog.objects.filter(action="evidence_downloaded").exists())

    def test_vendor_cannot_request_a_download_link(self):
        self._upload()
        ev = EvidenceFile.objects.get()
        self.assertEqual(self.c.get(f"/api/evidence/{ev.id}/download-url/").status_code, 403)

    def test_tampered_file_fails_the_integrity_check(self):
        self._upload()
        ev = EvidenceFile.objects.get()
        default_storage.delete(ev.object_key)
        default_storage.save(ev.object_key, ContentFile(b"%PDF-1.4 tampered"))
        r = client_for(make_user("analyst")).get(f"/api/evidence/{ev.id}/download-url/")
        self.assertEqual(r.status_code, 409)
        self.assertTrue(AuditLog.objects.filter(action="evidence_integrity_failed").exists())

    def test_bad_or_wrong_token_is_refused(self):
        self._upload()
        ev = EvidenceFile.objects.get()
        self.assertEqual(self.client.get(f"/api/evidence/{ev.id}/download/?token=bad").status_code, 403)


class QuestionnaireTests(TestCase):
    def setUp(self):
        self.vendor = make_vendor("Vendor A")
        self.assessment = make_assessment(self.vendor, yes=0)
        self.c = client_for(make_user("vendor", vendor=self.vendor))

    def test_vendor_sees_its_own_assessment(self):
        r = self.c.get("/api/me/assessment/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["id"], str(self.assessment.id))
        self.assertEqual(len(r.data["controls"]), len(CONTROL_KEYS))

    def test_submit_counts_only_yes_as_met_and_rescores(self):
        answers = {k: "yes" for k in CONTROL_KEYS[:4]}
        answers.update({k: "partial" for k in CONTROL_KEYS[4:7]})
        answers.update({k: "no" for k in CONTROL_KEYS[7:]})
        r = self.c.post(f"/api/assessments/{self.assessment.id}/responses/", {"answers": answers}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["controls_met"], 4)
        self.assertTrue(AuditLog.objects.filter(action="assessment_submitted").exists())

    def test_every_control_must_be_answered(self):
        r = self.c.post(f"/api/assessments/{self.assessment.id}/responses/",
                        {"answers": {CONTROL_KEYS[0]: "yes"}}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_vendor_cannot_submit_for_another_vendor(self):
        other = make_assessment(make_vendor("Vendor B"))
        r = self.c.post(f"/api/assessments/{other.id}/responses/",
                        {"answers": {k: "yes" for k in CONTROL_KEYS}}, format="json")
        self.assertEqual(r.status_code, 404)

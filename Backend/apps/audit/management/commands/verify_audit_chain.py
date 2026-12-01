from django.core.management.base import BaseCommand, CommandError

from apps.audit.service import verify_chain


class Command(BaseCommand):
    help = "Recompute the audit-log hash chain and report the first row that does not match."

    def handle(self, *args, **opts):
        ok, bad_id = verify_chain()
        if not ok:
            raise CommandError(f"Audit chain broken at row id {bad_id}.")
        self.stdout.write(self.style.SUCCESS("Audit chain verified."))

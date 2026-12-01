from django.core.management.base import BaseCommand

from apps.playbooks.triggers import evaluate_triggers


class Command(BaseCommand):
    help = "Evaluate playbook triggers now (the same work Celery beat does hourly). Useful without Redis/Celery."

    def handle(self, *args, **opts):
        self.stdout.write(f"Started {evaluate_triggers()} playbook run(s).")

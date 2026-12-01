from celery import shared_task

from .triggers import evaluate_triggers as _evaluate


@shared_task
def evaluate_triggers():
    """Scheduled by Celery beat (see CELERY_BEAT_SCHEDULE). Returns how many playbook runs were started."""
    return _evaluate()

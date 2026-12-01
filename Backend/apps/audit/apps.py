from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.audit"

    def ready(self):
        from django.db.models.signals import post_migrate

        from .triggers import install_append_only_trigger

        post_migrate.connect(install_append_only_trigger, sender=self)

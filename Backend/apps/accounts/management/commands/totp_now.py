from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts import mfa


class Command(BaseCommand):
    help = "DEV ONLY: print the current TOTP code for a user (useful when no phone is at hand)."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("totp_now is disabled when DJANGO_DEBUG is off.")
        user = get_user_model().objects.filter(email=opts["email"]).first()
        device = mfa.get_device(user) if user else None
        if device is None:
            raise CommandError("No confirmed TOTP device for that user.")
        self.stdout.write(mfa.current_code(device))

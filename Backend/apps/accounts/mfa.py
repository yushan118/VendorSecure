"""Thin helpers around django-otp so views, commands and tests share one implementation."""
from django.core import signing
from django_otp.plugins.otp_totp.models import TOTPDevice

MFA_SALT = "vendorsecure.mfa"
MFA_TOKEN_SECONDS = 300


def get_device(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


def enrol(user, name="default"):
    """Create (or return) a confirmed TOTP device. The secret is shown once, via device.config_url."""
    device = get_device(user)
    if device is None:
        device = TOTPDevice.objects.create(user=user, name=name, confirmed=True)
    return device


def make_mfa_token(user):
    return signing.dumps({"uid": str(user.pk)}, salt=MFA_SALT)


def read_mfa_token(token):
    """Return the user id inside a valid, unexpired MFA token, or None."""
    try:
        data = signing.loads(token, salt=MFA_SALT, max_age=MFA_TOKEN_SECONDS)
    except signing.BadSignature:
        return None
    return data.get("uid")


def current_code(device):
    """Current TOTP code for a device. Used only by the dev-only totp_now command and by tests."""
    from django_otp.oath import TOTP

    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    return str(totp.token()).zfill(device.digits)

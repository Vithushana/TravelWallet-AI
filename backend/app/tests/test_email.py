from email.message import EmailMessage

from app.config.settings import get_settings
from app.services.email import deliver_email


class SMTPStub:
    def __init__(self, host: str, port: int, timeout: int) -> None:
        self.args = (host, port, timeout)
        self.tls_started = False
        self.login_args = None
        self.message = None

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def starttls(self) -> None:
        self.tls_started = True

    def login(self, username: str, password: str) -> None:
        self.login_args = (username, password)

    def send_message(self, message: EmailMessage) -> None:
        self.message = message


def test_local_smtp_can_send_without_tls_or_auth(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_port", 1025)
    monkeypatch.setattr(settings, "smtp_username", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "smtp_from_email", "travelwallet@localhost")
    monkeypatch.setattr(settings, "smtp_use_starttls", False)
    captured = []

    def create_smtp(host: str, port: int, timeout: int) -> SMTPStub:
        smtp = SMTPStub(host, port, timeout)
        captured.append(smtp)
        return smtp

    monkeypatch.setattr("app.services.email.smtplib.SMTP", create_smtp)

    assert deliver_email("test@example.test", "Verify account", "Local verification link")
    assert len(captured) == 1
    assert captured[0].args == ("127.0.0.1", 1025, 10)
    assert captured[0].tls_started is False
    assert captured[0].login_args is None
    assert captured[0].message["To"] == "test@example.test"


def test_production_rejects_plaintext_smtp_configuration(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "smtp_host", "127.0.0.1")
    monkeypatch.setattr(settings, "smtp_username", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "smtp_from_email", "travelwallet@localhost")
    monkeypatch.setattr(settings, "smtp_use_starttls", False)

    assert settings.email_configured is False

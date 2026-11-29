"""
Tiện ích gửi Email cho AquaPlant Shop (hỗ trợ HTTPS Webhook, Resend API và Django SMTP).
"""

import logging
import smtplib

import requests
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def is_email_delivery_configured():
    """Kiểm tra hệ thống đã sẵn sàng gửi email (HTTPS Webhook, Resend API, SMTP hoặc Console khi DEBUG)."""
    if getattr(settings, "EMAIL_WEBHOOK_URL", "").strip():
        return True
    if getattr(settings, "RESEND_API_KEY", "").strip():
        return True
    if settings.EMAIL_BACKEND != "django.core.mail.backends.console.EmailBackend":
        return True
    return bool(settings.DEBUG)


def _send_via_webhook(webhook_url, webhook_secret, subject, text_body, recipient_email, html_body=None):
    """Gửi email qua HTTPS Webhook (ví dụ Google Apps Script Web App chạy cổng 443)."""
    if not settings.DEBUG and not webhook_url.lower().startswith("https://"):
        logger.warning("Email webhook URL rejected in production because it does not use HTTPS.")
        return False

    payload = {
        "secret": webhook_secret,
        "to": recipient_email,
        "subject": subject,
        "text": text_body,
        "html": html_body or "",
        "from_name": "AquaPlant Shop",
    }
    try:
        resp = requests.post(
            webhook_url,
            json=payload,
            timeout=15,
            allow_redirects=True,
        )
    except requests.RequestException as exc:
        logger.warning("Email webhook request failed: %s", exc.__class__.__name__)
        return False

    if not (200 <= resp.status_code < 300):
        logger.warning("Email webhook returned status %s.", resp.status_code)
        return False

    try:
        data = resp.json()
    except ValueError:
        logger.warning("Email webhook returned non-JSON response (check Web App 'Anyone' access setting).")
        return False

    if isinstance(data, dict) and data.get("ok") is True:
        return True

    logger.warning("Email webhook rejected delivery.")
    return False


def send_shop_email(subject, text_body, recipient_email, html_body=None):
    """
    Gửi email qua HTTPS Webhook (ưu tiên), Resend HTTPS API hoặc Django EMAIL_BACKEND.
    Trả về True nếu gửi thành công, False nếu chưa cấu hình hoặc gửi thất bại.
    """
    webhook_url = getattr(settings, "EMAIL_WEBHOOK_URL", "").strip()
    if webhook_url:
        webhook_secret = getattr(settings, "EMAIL_WEBHOOK_SECRET", "").strip()
        return _send_via_webhook(
            webhook_url=webhook_url,
            webhook_secret=webhook_secret,
            subject=subject,
            text_body=text_body,
            recipient_email=recipient_email,
            html_body=html_body,
        )

    resend_key = getattr(settings, "RESEND_API_KEY", "").strip()
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "AquaPlant Shop <no-reply@aquaplant.local>")

    if resend_key:
        payload = {
            "from": from_email,
            "to": [recipient_email],
            "subject": subject,
            "text": text_body,
        }
        if html_body:
            payload["html"] = html_body
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {resend_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=10,
            )
            if 200 <= resp.status_code < 300:
                return True
            logger.warning("Resend API returned status %s when sending password reset email.", resp.status_code)
            return False
        except requests.RequestException as exc:
            logger.warning("Resend API request failed: %s", exc.__class__.__name__)
            return False

    using_console_in_prod = (
        not settings.DEBUG and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
    )
    if using_console_in_prod:
        logger.warning("Email delivery skipped in production because only console backend is configured.")
        return False

    try:
        sent_count = send_mail(
            subject=subject,
            message=text_body,
            from_email=from_email,
            recipient_list=[recipient_email],
            html_message=html_body,
            fail_silently=False,
        )
        return bool(sent_count)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        logger.warning("SMTP/Email backend failed: %s", exc.__class__.__name__)
        return False

"""
Tích hợp đối soát thanh toán VietQR tự động qua Webhook ngân hàng (SePay & Casso).

Chức năng:
- Xác thực khóa Webhook bằng hmac.compare_digest (hỗ trợ header Authorization: Apikey <secret>,
  Secure-Token: <secret>, X-Webhook-Secret: <secret>).
- Bóc tách linh hoạt mã đơn HD-YYYYMMDD-XXXXXXXX từ nội dung chuyển khoản (kể cả khi mất dấu gạch ngang).
- Xử lý giao dịch nguyên tử (transaction.atomic + select_for_update + unique external_id) chống cộng trùng,
  tự chuyển payment_status -> 'paid' và nâng status từ 'pending' -> 'confirmed'.
"""

import hmac
import re
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Order, PaymentTransaction

_ORDER_CODE_RE = re.compile(r"HD[-_\s]?(\d{8})[-_\s]?([A-Z0-9]{8})", re.IGNORECASE)


def extract_order_code(content_text):
    """Tìm và chuẩn hóa mã đơn dạng HD-YYYYMMDD-XXXXXXXX từ nội dung chuyển khoản."""
    if not content_text:
        return ""
    m = _ORDER_CODE_RE.search(str(content_text).upper())
    if not m:
        return ""
    return f"HD-{m.group(1)}-{m.group(2).upper()}"


def verify_webhook_secret(request):
    """Kiểm tra khóa bí mật Webhook gửi từ SePay hoặc Casso."""
    expected = (getattr(settings, "VIETQR_WEBHOOK_SECRET", "") or "").strip()
    if not expected:
        return False

    candidates = []
    auth_header = (request.META.get("HTTP_AUTHORIZATION") or "").strip()
    if auth_header:
        parts = auth_header.split(None, 1)
        if len(parts) == 2 and parts[0].lower() in ("apikey", "bearer", "token"):
            candidates.append(parts[1].strip())
        else:
            candidates.append(auth_header)

    for hdr in ("HTTP_SECURE_TOKEN", "HTTP_X_WEBHOOK_SECRET", "HTTP_X_SEPAY_SECRET"):
        val = (request.META.get(hdr) or "").strip()
        if val:
            candidates.append(val)

    return any(hmac.compare_digest(c, expected) for c in candidates if c)


def parse_webhook_transactions(payload):
    """
    Chuẩn hóa JSON từ SePay (dict đơn lẻ) hoặc Casso (dict có mảng data[]) thành danh sách giao dịch chuẩn.
    Mỗi phần tử trả về: {provider, external_id, amount, content, gateway}.
    """
    if not isinstance(payload, dict):
        return []

    # Casso format: {"error": 0, "data": [{id, description, amount, bankName, ...}]}
    if isinstance(payload.get("data"), list):
        items = []
        for idx, row in enumerate(payload["data"]):
            if not isinstance(row, dict):
                continue
            try:
                amount = Decimal(str(row.get("amount", 0) or 0))
            except (ValueError, ArithmeticError):
                continue
            if amount <= 0:
                continue
            raw_id = row.get("id") or row.get("tid") or f"casso-{idx}-{amount}"
            items.append(
                {
                    "provider": "casso",
                    "external_id": f"casso:{raw_id}",
                    "amount": amount,
                    "content": str(row.get("description") or row.get("content") or "").strip(),
                    "gateway": str(row.get("bankName") or row.get("bank_sub_acc_id") or "Casso").strip()[:80],
                    "raw": row,
                }
            )
        return items

    # SePay format: {"id": 92704, "gateway": "MBBank", "transferType": "in", "transferAmount": 100000, "content": "..."}
    transfer_type = str(payload.get("transferType") or "in").strip().lower()
    if transfer_type and transfer_type != "in":
        return []

    raw_amt = payload.get("transferAmount", payload.get("amount", 0))
    try:
        amount = Decimal(str(raw_amt or 0))
    except (ValueError, ArithmeticError):
        return []
    if amount <= 0:
        return []

    raw_id = payload.get("id") or payload.get("referenceCode") or payload.get("code")
    if not raw_id:
        return []

    return [
        {
            "provider": "sepay",
            "external_id": f"sepay:{raw_id}",
            "amount": amount,
            "content": str(payload.get("content") or payload.get("description") or "").strip(),
            "gateway": str(payload.get("gateway") or "MBBank").strip()[:80],
            "raw": payload,
        }
    ]


def process_bank_transaction(external_id, amount, content, provider="sepay", gateway="", raw_payload=None):
    """
    Ghi nhận giao dịch ngân hàng nguyên tử (idempotent theo external_id) và đối soát đơn hàng VietQR.
    Trả về dict: {duplicate, matched, order_code, payment_status}.
    """
    amount_dec = Decimal(str(amount or 0))
    if amount_dec <= 0 or not external_id:
        return {"duplicate": False, "matched": False, "order_code": "", "payment_status": ""}

    order_code = extract_order_code(content)

    with transaction.atomic():
        if PaymentTransaction.objects.filter(external_id=external_id).exists():
            return {"duplicate": True, "matched": False, "order_code": order_code, "payment_status": ""}

        order = None
        if order_code:
            order = Order.objects.select_for_update().filter(order_code__iexact=order_code).first()

        matched = False
        if order and order.status != "cancelled":
            matched = True
            order.paid_amount = (order.paid_amount or Decimal("0")) + amount_dec
            order.payment_reference = external_id[:100]
            now_local = timezone.localtime()
            time_str = now_local.strftime("%H:%M %d/%m/%Y")
            base_note = (order.tracking_note or "").strip()

            if order.paid_amount >= (order.total_amount or Decimal("0")):
                order.payment_status = "paid"
                order.paid_at = timezone.now()
                status_note = (
                    f"[{time_str}] Hệ thống đối soát VietQR ({provider.upper()}): "
                    f"Đã nhận đủ {amount_dec:,.0f}₫ ({external_id})."
                )
                if order.status == "pending":
                    order.status = "confirmed"
                    status_note += " Tự động xác nhận đơn & chuyển kho đóng gói."
                order.tracking_note = f"{base_note}\n{status_note}".strip()
                order.save(
                    update_fields=[
                        "paid_amount",
                        "payment_reference",
                        "payment_status",
                        "paid_at",
                        "status",
                        "tracking_note",
                        "updated_at",
                    ]
                )
            else:
                part_note = (
                    f"[{time_str}] Ghi nhận chuyển khoản một phần {amount_dec:,.0f}₫ ({external_id}); "
                    f"lũy kế {order.paid_amount:,.0f}₫/{order.total_amount:,.0f}₫."
                )
                order.tracking_note = f"{base_note}\n{part_note}".strip()
                order.save(update_fields=["paid_amount", "payment_reference", "tracking_note", "updated_at"])

        try:
            PaymentTransaction.objects.create(
                order=order,
                provider=provider[:20],
                external_id=external_id[:100],
                amount=amount_dec,
                transfer_content=str(content or "")[:500],
                gateway=str(gateway or "")[:80],
                matched=matched,
                raw_payload=raw_payload if isinstance(raw_payload, dict) else {},
            )
        except IntegrityError:
            return {"duplicate": True, "matched": False, "order_code": order_code, "payment_status": ""}

        return {
            "duplicate": False,
            "matched": matched,
            "order_code": order.order_code if order else order_code,
            "payment_status": order.payment_status if order else "",
        }

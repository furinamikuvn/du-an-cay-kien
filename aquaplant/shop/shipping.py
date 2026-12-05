"""
Tích hợp API Hãng vận chuyển Giao Hàng Nhanh (GHN Sandbox & Production).

Hỗ trợ:
- Lấy danh mục Tỉnh/Thành, Quận/Huyện, Phường/Xã (có cache 1 giờ & fallback offline khi chưa gắn token).
- Tính cước phí giao hàng động theo địa chỉ nhận hàng tại trang Thanh toán.
- Tạo vận đơn GHN tự động từ Bảng điều hành kho vận (trả mã thật khi có GHN_API_TOKEN/GHN_SHOP_ID,
  hoặc sinh mã thử nghiệm rõ nhãn GHN-DEMO-... khi chạy demo chưa cấu hình token).
- Tiếp nhận Webhook cập nhật hành trình từ GHN và đồng bộ trạng thái đơn hàng + hoàn kho FIFO nếu hủy/hoàn.
"""

import hmac
import secrets
from decimal import Decimal

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .inventory import transition_order_status

GHN_SANDBOX_BASE = "https://dev-online-gateway.ghn.vn/shiip/public-api"
GHN_PROD_BASE = "https://online-gateway.ghn.vn/shiip/public-api"

FALLBACK_PROVINCES = [
    {"ProvinceID": 202, "ProvinceName": "TP. Hồ Chí Minh"},
    {"ProvinceID": 201, "ProvinceName": "Hà Nội"},
    {"ProvinceID": 203, "ProvinceName": "Đà Nẵng"},
    {"ProvinceID": 220, "ProvinceName": "Cần Thơ"},
]

FALLBACK_DISTRICTS = {
    202: [
        {"DistrictID": 1446, "DistrictName": "Quận 5"},
        {"DistrictID": 1442, "DistrictName": "Quận 1"},
        {"DistrictID": 1444, "DistrictName": "Quận 3"},
        {"DistrictID": 1450, "DistrictName": "Quận 8"},
        {"DistrictID": 1454, "DistrictName": "Quận 12"},
        {"DistrictID": 3695, "DistrictName": "TP. Thủ Đức"},
    ],
    201: [
        {"DistrictID": 1488, "DistrictName": "Quận Hoàn Kiếm"},
        {"DistrictID": 1485, "DistrictName": "Quận Cầu Giấy"},
        {"DistrictID": 1490, "DistrictName": "Quận Đống Đa"},
    ],
    203: [
        {"DistrictID": 1526, "DistrictName": "Quận Hải Châu"},
        {"DistrictID": 1528, "DistrictName": "Quận Thanh Khê"},
    ],
    220: [
        {"DistrictID": 1572, "DistrictName": "Quận Ninh Kiều"},
    ],
}

FALLBACK_WARDS = {
    1446: [
        {"WardCode": "20504", "WardName": "Phường 4"},
        {"WardCode": "20501", "WardName": "Phường 1"},
        {"WardCode": "20505", "WardName": "Phường 5"},
    ],
    1442: [
        {"WardCode": "20101", "WardName": "Phường Bến Nghé"},
        {"WardCode": "20102", "WardName": "Phường Bến Thành"},
    ],
    1444: [
        {"WardCode": "20301", "WardName": "Phường 1"},
        {"WardCode": "20306", "WardName": "Phường Võ Thị Sáu"},
    ],
}


def get_ghn_config():
    token = (getattr(settings, "GHN_API_TOKEN", "") or "").strip()
    shop_id = str(getattr(settings, "GHN_SHOP_ID", "") or "").strip()
    sandbox = bool(getattr(settings, "GHN_SANDBOX", True))
    base_url = GHN_SANDBOX_BASE if sandbox else GHN_PROD_BASE
    from_district = int(getattr(settings, "GHN_FROM_DISTRICT_ID", 1446) or 1446)
    from_ward = str(getattr(settings, "GHN_FROM_WARD_CODE", "20504") or "20504").strip()
    return {
        "token": token,
        "shop_id": shop_id,
        "sandbox": sandbox,
        "base_url": base_url,
        "from_district_id": from_district,
        "from_ward_code": from_ward,
        "configured": bool(token and shop_id),
    }


def _ghn_headers(cfg, include_shop=False):
    headers = {"Content-Type": "application/json", "Token": cfg["token"]}
    if include_shop and cfg["shop_id"]:
        headers["ShopId"] = cfg["shop_id"]
    return headers


def get_ghn_provinces():
    cached = cache.get("ghn:provinces")
    if cached:
        return cached
    cfg = get_ghn_config()
    if cfg["token"]:
        try:
            resp = requests.get(
                f"{cfg['base_url']}/master-data/province",
                headers=_ghn_headers(cfg),
                timeout=8,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            if data:
                result = [{"ProvinceID": p["ProvinceID"], "ProvinceName": p["ProvinceName"]} for p in data]
                cache.set("ghn:provinces", result, 3600)
                return result
        except (requests.RequestException, KeyError, ValueError):
            pass
    return FALLBACK_PROVINCES


def get_ghn_districts(province_id):
    try:
        pid = int(province_id)
    except (TypeError, ValueError):
        return []
    cache_key = f"ghn:districts:{pid}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    cfg = get_ghn_config()
    if cfg["token"]:
        try:
            resp = requests.post(
                f"{cfg['base_url']}/master-data/district",
                headers=_ghn_headers(cfg),
                json={"province_id": pid},
                timeout=8,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            if data:
                result = [{"DistrictID": d["DistrictID"], "DistrictName": d["DistrictName"]} for d in data]
                cache.set(cache_key, result, 3600)
                return result
        except (requests.RequestException, KeyError, ValueError):
            pass
    return FALLBACK_DISTRICTS.get(pid, [{"DistrictID": 1446, "DistrictName": "Quận trung tâm"}])


def get_ghn_wards(district_id):
    try:
        did = int(district_id)
    except (TypeError, ValueError):
        return []
    cache_key = f"ghn:wards:{did}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    cfg = get_ghn_config()
    if cfg["token"]:
        try:
            resp = requests.post(
                f"{cfg['base_url']}/master-data/ward",
                headers=_ghn_headers(cfg),
                json={"district_id": did},
                timeout=8,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            if data:
                result = [{"WardCode": str(w["WardCode"]), "WardName": w["WardName"]} for w in data]
                cache.set(cache_key, result, 3600)
                return result
        except (requests.RequestException, KeyError, ValueError):
            pass
    return FALLBACK_WARDS.get(did, [{"WardCode": "20504", "WardName": "Phường trung tâm"}])


def calculate_ghn_fee(to_district_id, to_ward_code="", weight_grams=600, insurance_value=0):
    """
    Tính cước vận chuyển GHN (VNĐ). Trả về (fee_decimal, is_live_api).
    Nếu chưa cấu hình token hoặc gọi API lỗi, trả phí ước tính hợp lý theo vùng (22.000đ nội thành / 32.000đ liên tỉnh).
    """
    try:
        did = int(to_district_id)
    except (TypeError, ValueError):
        return Decimal("0"), False

    cfg = get_ghn_config()
    if cfg["configured"]:
        try:
            payload = {
                "from_district_id": cfg["from_district_id"],
                "from_ward_code": cfg["from_ward_code"],
                "service_type_id": 2,
                "to_district_id": did,
                "to_ward_code": str(to_ward_code or ""),
                "weight": max(200, int(weight_grams or 600)),
                "length": 25,
                "width": 18,
                "height": 15,
                "insurance_value": min(5000000, max(0, int(insurance_value or 0))),
            }
            resp = requests.post(
                f"{cfg['base_url']}/v2/shipping-order/fee",
                headers=_ghn_headers(cfg, include_shop=True),
                json=payload,
                timeout=8,
            )
            resp.raise_for_status()
            total_fee = (resp.json().get("data") or {}).get("total")
            if total_fee is not None and int(total_fee) > 0:
                return Decimal(str(int(total_fee))), True
        except (requests.RequestException, KeyError, ValueError, TypeError):
            pass

    # Dự phòng ước tính theo mã quận TP.HCM (1442..1463, 3695) vs tỉnh khác
    hcm_districts = {
        1442,
        1443,
        1444,
        1446,
        1447,
        1448,
        1449,
        1450,
        1451,
        1452,
        1453,
        1454,
        1455,
        1456,
        1457,
        1458,
        1459,
        1460,
        1461,
        1462,
        1463,
        3695,
    }
    fallback_fee = Decimal("22000") if did in hcm_districts else Decimal("32000")
    return fallback_fee, False


def create_ghn_shipping_order(order):
    """
    Tạo vận đơn Giao Hàng Nhanh cho Order (hoặc sinh mã thử nghiệm GHN-DEMO-... khi chưa gắn token).
    Trả về (success: bool, tracking_code: str, message: str, is_live: bool).
    """
    if order.status == "cancelled":
        return False, "", f"Đơn hàng {order.order_code} đã hủy nên không thể tạo vận đơn.", False

    cfg = get_ghn_config()
    cod_amount = (
        0 if order.payment_status == "paid" or order.payment_method == "vietqr" else int(order.total_amount or 0)
    )
    to_district = int(order.ghn_district_id or cfg["from_district_id"])
    to_ward = str(order.ghn_ward_code or cfg["from_ward_code"])

    tracking_code = ""
    is_live = False

    if cfg["configured"]:
        items_payload = []
        total_qty = 0
        for item in order.items.select_related("product").all():
            total_qty += item.quantity
            items_payload.append(
                {
                    "name": item.product.name[:80],
                    "quantity": int(item.quantity),
                    "price": int(item.unit_price),
                    "weight": 200,
                }
            )
        payload = {
            "payment_type_id": 1 if order.shipping_fee > 0 else 2,
            "note": f"Cây thủy sinh dễ dập - {order.customer_note}".strip()[:200],
            "required_note": "CHOXEMHANGKHONGTHU",
            "from_district_id": cfg["from_district_id"],
            "from_ward_code": cfg["from_ward_code"],
            "to_name": order.customer_name[:80],
            "to_phone": order.phone[:20],
            "to_address": order.shipping_address[:200],
            "to_ward_code": to_ward,
            "to_district_id": to_district,
            "cod_amount": cod_amount,
            "content": f"Đơn cây thủy sinh AquaPlant {order.order_code}",
            "weight": max(300, total_qty * 250),
            "length": 25,
            "width": 18,
            "height": 15,
            "service_type_id": 2,
            "client_order_code": order.order_code,
            "items": items_payload,
        }
        try:
            resp = requests.post(
                f"{cfg['base_url']}/v2/shipping-order/create",
                headers=_ghn_headers(cfg, include_shop=True),
                json=payload,
                timeout=12,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or {}
            tracking_code = str(data.get("order_code") or "").strip()
            if tracking_code:
                is_live = True
        except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
            return False, "", f"Không thể tạo vận đơn qua API GHN: {exc}", False

    if not tracking_code:
        tracking_code = f"GHN-DEMO-{secrets.token_hex(4).upper()}"

    time_str = timezone.localtime().strftime("%H:%M %d/%m/%Y")
    mode_lbl = "GHN API" if is_live else "GHN Sandbox Demo"
    order.shipping_provider = "ghn"
    order.shipping_tracking_code = tracking_code
    order.shipping_status_note = f"Đã tạo vận đơn {mode_lbl} ({tracking_code})"
    base_note = (order.tracking_note or "").strip()
    append_line = f"[{time_str}] Đẩy đơn sang {mode_lbl}. Mã vận đơn: {tracking_code}."
    order.tracking_note = f"{base_note}\n{append_line}".strip()
    order.save(
        update_fields=[
            "shipping_provider",
            "shipping_tracking_code",
            "shipping_status_note",
            "tracking_note",
            "updated_at",
        ]
    )

    if order.status in ("pending", "confirmed"):
        transition_order_status(order.id, "shipping", append_tracking_note=True)

    return True, tracking_code, f"Đã tạo vận đơn {mode_lbl}: {tracking_code}.", is_live


def verify_ghn_webhook_secret(request):
    expected = (getattr(settings, "GHN_WEBHOOK_SECRET", "") or "").strip()
    if not expected:
        return False
    token = (
        request.META.get("HTTP_X_GHN_SECRET")
        or request.META.get("HTTP_X_WEBHOOK_SECRET")
        or request.GET.get("secret")
        or ""
    ).strip()
    return bool(token and hmac.compare_digest(token, expected))


def process_ghn_webhook(payload):
    """Đồng bộ trạng thái vận đơn từ Webhook GHN vào Order."""
    from .models import Order

    if not isinstance(payload, dict):
        return False, "Payload không hợp lệ."

    tracking_code = str(payload.get("OrderCode") or "").strip()
    client_code = str(payload.get("ClientOrderCode") or "").strip()
    ghn_status = str(payload.get("Status") or "").strip().lower()

    order = None
    if tracking_code:
        order = Order.objects.filter(shipping_tracking_code=tracking_code).first()
    if not order and client_code:
        order = Order.objects.filter(order_code=client_code).first()
    if not order:
        return False, "Không tìm thấy đơn hàng tương ứng."

    time_str = timezone.localtime().strftime("%H:%M %d/%m/%Y")
    order.shipping_status_note = f"GHN cập nhật lúc {time_str}: {ghn_status or 'unknown'}"
    order.save(update_fields=["shipping_status_note", "updated_at"])

    if ghn_status in ("picking", "storing", "transporting", "delivering", "money_collect_delivering"):
        if order.status in ("pending", "confirmed"):
            transition_order_status(order.id, "shipping", append_tracking_note=True)
    elif ghn_status == "delivered":
        if order.status != "cancelled":
            transition_order_status(order.id, "completed", append_tracking_note=True)
    elif ghn_status in ("cancel", "returned"):
        if order.status != "cancelled":
            transition_order_status(order.id, "cancelled", append_tracking_note=True)

    return True, f"Đã đồng bộ trạng thái GHN '{ghn_status}' cho đơn {order.order_code}."

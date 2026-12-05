# ==============================================================================
# KỊCH BẢN NẠP DỮ LIỆU BAN ĐẦU TOÀN DIỆN (SEED_DATA.PY - IDEMPOTENT)
# ==============================================================================

import os
import sys
from decimal import Decimal
import django

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from shop.models import (  # noqa: E402
    Article,
    Category,
    Coupon,
    InventoryLot,
    LayoutPreset,
    LayoutPresetItem,
    Order,
    OrderItem,
    Product,
    ProductImage,
    ProductReview,
    ProductVariant,
    UserProfile,
)

WEAK_SEED_PASSWORDS = {"admin123", "nhanvien123", "123456", "12345678", "password", "admin", "staff"}


def _is_weak_seed_password(raw_password):
    pwd = (raw_password or "").strip()
    return len(pwd) < 8 or pwd.lower() in WEAK_SEED_PASSWORDS


def sync_seed_users(is_render=None):
    """Đồng bộ tài khoản mẫu an toàn: chặn tạo tài khoản với mật khẩu mặc định yếu khi chạy Production."""
    if is_render is None:
        is_render = ("RENDER" in os.environ) or (
            os.environ.get("DJANGO_ENV", "").strip().lower() in ("prod", "production")
        )

    env_admin_password = (os.environ.get("ADMIN_PASSWORD") or "").strip()
    env_staff_password = (os.environ.get("STAFF_PASSWORD") or "").strip()
    env_customer_password = (os.environ.get("DEMO_CUSTOMER_PASSWORD") or "").strip()

    admin_user = None
    if is_render and _is_weak_seed_password(env_admin_password):
        print(
            (
                "⛔ [SECURITY] Chặn tạo/đặt mật khẩu mặc định cho 'admin' trên Render vì thiếu "
                "ADMIN_PASSWORD đủ mạnh (>= 8 ký tự)."
            )
        )
    else:
        admin_password = env_admin_password or "admin123"
        admin_user, admin_created = User.objects.get_or_create(
            username="admin",
            defaults={
                "first_name": "Quản Trị Viên",
                "email": "admin@aquaplant.vn",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if admin_created or env_admin_password:
            admin_user.set_password(admin_password)
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.save()
        else:
            changed = False
            if not admin_user.is_staff:
                admin_user.is_staff = True
                changed = True
            if not admin_user.is_superuser:
                admin_user.is_superuser = True
                changed = True
            if changed:
                admin_user.save(update_fields=["is_staff", "is_superuser"])
        UserProfile.objects.get_or_create(
            user=admin_user,
            defaults={"role": "admin", "phone": "1900-3667", "address": "227 Nguyễn Văn Cừ, Quận 5, TP.HCM"},
        )
        print("✓ Đã đồng bộ tài khoản Admin (admin)")

    staff_user = None
    if is_render and _is_weak_seed_password(env_staff_password):
        print(
            (
                "⛔ [SECURITY] Chặn tạo/đặt mật khẩu mặc định cho 'nhanvien' trên Render vì thiếu "
                "STAFF_PASSWORD đủ mạnh (>= 8 ký tự)."
            )
        )
    else:
        staff_password = env_staff_password or "nhanvien123"
        staff_user, staff_created = User.objects.get_or_create(
            username="nhanvien",
            defaults={
                "first_name": "Trần Nhân Viên",
                "email": "nhanvien@aquaplant.vn",
                "is_staff": True,
            },
        )
        if staff_created or env_staff_password:
            staff_user.set_password(staff_password)
            staff_user.is_staff = True
            staff_user.save()
        else:
            if not staff_user.is_staff:
                staff_user.is_staff = True
                staff_user.save(update_fields=["is_staff"])
        UserProfile.objects.get_or_create(
            user=staff_user,
            defaults={"role": "staff", "phone": "0901234567", "address": "Kho Vận AquaPlant - Thủ Đức"},
        )
        print("✓ Đã đồng bộ tài khoản Nhân viên (nhanvien)")

    customer_user = None
    if is_render and _is_weak_seed_password(env_customer_password):
        print(
            (
                "ℹ [SECURITY] Bỏ qua tạo tài khoản demo 'khachhang' trên Render (không cấu hình "
                "DEMO_CUSTOMER_PASSWORD mạnh)."
            )
        )
    else:
        customer_password = env_customer_password or "123456"
        customer_user, cust_created = User.objects.get_or_create(
            username="khachhang",
            defaults={
                "first_name": "Nguyễn Văn Khách",
                "email": "khachhang@gmail.com",
            },
        )
        if cust_created or env_customer_password:
            customer_user.set_password(customer_password)
            customer_user.save()
        UserProfile.objects.get_or_create(
            user=customer_user,
            defaults={"role": "customer", "phone": "0987654321", "address": "Phường Linh Trung, TP. Thủ Đức, TP.HCM"},
        )
        print("✓ Đã đồng bộ tài khoản Khách hàng (khachhang)")

    return admin_user, staff_user, customer_user


def run_seed():
    print("--- ĐANG KHỞI TẠO DỮ LIỆU MẪU HỆ THỐNG AQUAPLANT SHOP ---")

    # 1. Tạo tài khoản người dùng & UserProfile (ưu tiên biến môi trường bảo mật trên Production)
    _, _, customer_user = sync_seed_users()

    # 2. Tạo danh mục sản phẩm
    categories_data = [
        {
            "name": "Cây Tiền Cảnh (Trải Thảm)",
            "slug": "cay-tien-canh",
            "description": "Các loại cây mọc thấp bò lan mặt đáy hồ thủy sinh tạo thảm cỏ xanh mướt.",
        },
        {
            "name": "Cây Trung Cảnh (Bụi Gốc)",
            "slug": "cay-trung-canh",
            "description": "Các loài cây bụi điểm xuyết quanh chân đá và gốc lũa tự nhiên.",
        },
        {
            "name": "Cây Hậu Cảnh (Cắt Cắm)",
            "slug": "cay-hau-canh",
            "description": "Cây thân đốt cao vươn lên mặt nước, thích hợp trồng phía sau hồ.",
        },
        {
            "name": "Rêu & Dương Xỉ Thủy Sinh",
            "slug": "reu-duong-xi",
            "description": "Các dòng rêu bám đá lũa và dương xỉ bền bỉ, dễ chăm sóc, không cần CO2 gắt.",
        },
        {
            "name": "Cây Thủy Sinh Nổi & Bán Cạn",
            "slug": "cay-noi-ban-can",
            "description": "Thực vật nổi mặt nước hút dinh dưỡng thừa và cây bán cạn cho bể mở.",
        },
        {
            "name": "Phân Nền & Phụ Kiện",
            "slug": "phan-nen-phu-kien",
            "description": "Đất nền dinh dưỡng nhả chậm, đá lũa bố cục và phân nước bổ trợ rễ cây.",
        },
    ]

    cats = {}
    for c_data in categories_data:
        cat, _ = Category.objects.update_or_create(slug=c_data["slug"], defaults=c_data)
        cats[c_data["slug"]] = cat
    print(f"✓ Đã đồng bộ {len(cats)} danh mục sản phẩm")

    # 3. Tạo & cập nhật 5 sản phẩm cây thủy sinh kèm đầy đủ thông số sinh học
    products_data = [
        {
            "name": "Cây Ráy Nana Thủy Sinh",
            "slug": "cay-ray-nana-thuy-sinh",
            "scientific_name": "Anubias barteri var. nana",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("80000"),
            "sale_price": Decimal("65000"),
            "stock_quantity": 45,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 22,
            "temp_max": 28,
            "coverage_area_cm2": 100,
            "image_url": "images/anubias_nana.webp",
            "description": (
                "Dòng cây ráy quốc dân có sức sống mãnh liệt, không cần bình CO2, thích hợp buộc lên đá hoặc "
                "lũa thủy sinh. Lá xanh đậm dày dặn ít bị cá rỉa."
            ),
            "planting_guide": (
                "Không vùi thân rễ (rhizome) trực tiếp xuống phân nền vì rễ sẽ bị úng thối. Dùng chỉ cotton "
                "hoặc keo dán thủy sinh cố định cây lên gốc lũa hoặc đá."
            ),
            "propagation_guide": "Dùng kéo sắc cắt đoạn thân rễ có từ 3 - 5 lá khỏe mạnh và gắn sang giá thể mới.",
        },
        {
            "name": "Cây Trân Châu Ngọc Trai",
            "slug": "cay-tran-chau-ngoc-trai",
            "scientific_name": "Micranthemum Monte Carlo",
            "category": cats["cay-tien-canh"],
            "regular_price": Decimal("95000"),
            "sale_price": Decimal("75000"),
            "stock_quantity": 30,
            "co2_requirement": "yes",
            "light_requirement": "high",
            "placement_position": "tien_canh",
            "care_level": "medium",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.2"),
            "temp_min": 20,
            "temp_max": 26,
            "coverage_area_cm2": 120,
            "image_url": "images/monte_carlo.webp",
            "description": (
                "Cây bò thảm đáy hồ được ưa chuộng nhất thế giới. Tạo thảm xanh mướt mượt mà trong các hồ "
                "phong cách Iwagumi. Cần ánh sáng khá và CO2 nhẹ."
            ),
            "planting_guide": (
                "Tách cốc cây thành từng cụm nhỏ khoảng 4 - 6 ngọn, dùng nhíp cắm sâu vào phân nền nghiêng góc "
                "45 độ, cách nhau 2cm."
            ),
            "propagation_guide": (
                "Cây tự bò lan thành thảm. Dùng kéo lượn sóng tỉa phẳng định kỳ 2 - 3 tuần/lần để kích rễ bám " "chắc."
            ),
        },
        {
            "name": "Cây Tiêu Thảo Nâu",
            "slug": "cay-tieu-thao-nau",
            "scientific_name": "Cryptocoryne Wendtii Brown",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("55000"),
            "sale_price": Decimal("45000"),
            "stock_quantity": 60,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "trung_canh",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.5"),
            "ph_max": Decimal("7.5"),
            "temp_min": 22,
            "temp_max": 28,
            "coverage_area_cm2": 140,
            "image_url": "images/cryptocoryne_brown.webp",
            "description": (
                "Lá cây màu nâu đồng sang trọng tạo điểm nhấn tương phản với các loại cây lá xanh. Dễ trồng, "
                "chịu bóng tốt, phát triển rễ mạnh trong phân nền."
            ),
            "planting_guide": (
                "Cắm rễ sâu vào lớp phân nền giàu dinh dưỡng, hạn chế nhổ lên di dời nhiều lần để tránh rữa lá "
                "thích nghi."
            ),
            "propagation_guide": (
                "Cây tự đẻ cây con từ ngó rễ ngầm dưới nền; chờ cây con cao 5cm thì cắt tách khỏi " "cây mẹ."
            ),
        },
        {
            "name": "Cây Vảy Ốc Siêu Đỏ",
            "slug": "cay-vay-oc-sieu-do",
            "scientific_name": "Rotala H'ra",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("40000"),
            "sale_price": Decimal("35000"),
            "stock_quantity": 80,
            "co2_requirement": "yes",
            "light_requirement": "high",
            "placement_position": "hau_canh",
            "care_level": "medium",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.5"),
            "ph_max": Decimal("7.0"),
            "temp_min": 22,
            "temp_max": 27,
            "coverage_area_cm2": 100,
            "image_url": "images/rotala_hra.webp",
            "description": (
                "Cây hậu cảnh cắt cắm thân đốt cực kỳ rực rỡ. Khi đủ ánh sáng mạnh và CO2 sẽ lên sắc đỏ cam "
                "tuyệt đẹp, tốc độ mọc nhanh."
            ),
            "planting_guide": (
                "Tách từng ngọn cắm cách nhau 1 - 2cm ở khu vực hậu cảnh. Cần đèn WRGB và khí CO2 đều để lá "
                "lên sắc đỏ cam."
            ),
            "propagation_guide": (
                "Cắt ngọn dài 7 - 10cm cắm lại xuống nền; phần gốc cũ sẽ nhảy 2 - 3 chồi ngọn " "mới sum suê."
            ),
        },
        {
            "name": "Phân Nền Thủy Sinh Cao Cấp Bao 9L",
            "slug": "phan-nen-thuy-sinh-cao-cap",
            "scientific_name": "AquaSoil Nutrient Granules",
            "category": cats["phan-nen-phu-kien"],
            "regular_price": Decimal("380000"),
            "sale_price": Decimal("350000"),
            "stock_quantity": 25,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("6.8"),
            "temp_min": 18,
            "temp_max": 30,
            "coverage_area_cm2": 900,
            "image_url": "images/aquasoil.webp",
            "description": (
                "Hạt đất nền tự nhiên giàu khoáng chất vi lượng, giúp rễ cây bám chắc và phát triển ổn định, "
                "không làm đục nước hồ cá."
            ),
            "planting_guide": (
                "Trải nền dày tối thiểu 4 - 6cm từ trước ra sau tạo độ dốc sâu. Không rửa hạt đất nền trước "
                "khi vào nước."
            ),
            "propagation_guide": "Bền hạt từ 2 - 3 năm, có thể châm thêm phân nhét sau 6 tháng sử dụng.",
        },
        # --- 25 SẢN PHẨM BỔ SUNG ĐA DẠNG 6 NHÓM ---
        {
            "name": "Đá Vân Mây Seiryu Set Bố Cục 3Kg",
            "slug": "da-van-may-seiryu",
            "scientific_name": "Seiryu Iwagumi Hardscape 3Kg",
            "category": cats["phan-nen-phu-kien"],
            "regular_price": Decimal("180000"),
            "sale_price": Decimal("145000"),
            "stock_quantity": 35,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("8.0"),
            "temp_min": 15,
            "temp_max": 35,
            "coverage_area_cm2": 500,
            "image_url": "images/plants/da-van-may-seiryu.webp",
            "description": (
                "Bộ đá xám xanh tự nhiên có đường vân trắng sắc nét đã tuyển theo tỷ lệ Oyaishi - Fukuishi chuẩn hồ "
                "35 đến 60cm."
            ),
            "planting_guide": "Xịt rửa sạch bụi đá bằng nước rồi sắp xếp lên lớp nền lót chống trầy đáy kính.",
            "propagation_guide": "Tái sử dụng lâu dài khi thay đổi phong cách bố cục hồ.",
        },
        {
            "name": "Phân Nước Đa Vi Lượng All-In-One 250ml",
            "slug": "phan-nuoc-vi-luong-all-in-one",
            "scientific_name": "AquaPlant Micro & Macro Liquid 250ml",
            "category": cats["phan-nen-phu-kien"],
            "regular_price": Decimal("140000"),
            "sale_price": Decimal("115000"),
            "stock_quantity": 40,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.5"),
            "ph_max": Decimal("7.8"),
            "temp_min": 18,
            "temp_max": 32,
            "coverage_area_cm2": 800,
            "image_url": "images/plants/phan-nuoc-vi-luong-all-in-one.webp",
            "description": (
                "Dung dịch dinh dưỡng tổng hợp chứa sắt, kali và vi lượng dễ hấp thu, an toàn tuyệt đối cho tép cảnh."
            ),
            "planting_guide": "Châm 1ml cho mỗi 20 lít nước bể, dùng 2 - 3 lần mỗi tuần sau khi thay nước.",
            "propagation_guide": "Bảo quản nơi thoáng mát, tránh ánh nắng trực tiếp và đóng kín nắp sau khi dùng.",
        },
        {
            "name": "Cây Ngưu Mao Chiên Lùn Xòe",
            "slug": "nguu-mao-chien-lun-xoe",
            "scientific_name": "Eleocharis acicularis 'Mini'",
            "category": cats["cay-tien-canh"],
            "regular_price": Decimal("75000"),
            "sale_price": Decimal("59000"),
            "stock_quantity": 55,
            "co2_requirement": "yes",
            "light_requirement": "high",
            "placement_position": "tien_canh",
            "care_level": "medium",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.2"),
            "temp_min": 20,
            "temp_max": 27,
            "coverage_area_cm2": 100,
            "image_url": "images/plants/nguu-mao-chien-lun-xoe.webp",
            "description": (
                "Dòng cỏ thảm mảnh mai mọc uốn cong tự nhiên cao 3 - 5cm, cực hợp bố cục đá Iwagumi không cần tỉa "
                "thường xuyên."
            ),
            "planting_guide": "Tách tép nhỏ 8 - 10 cọng cắm sâu 1.5cm vào phân nền hạt mịn cách nhau 2cm.",
            "propagation_guide": "Cây đẻ nhánh bò ngang dưới lớp nền cát sỏi và tự khép thảm sau 3 - 4 tuần.",
        },
        {
            "name": "Cây Trân Châu Cuba Siêu Lùn",
            "slug": "tran-chau-cuba",
            "scientific_name": "Hemianthus callitrichoides 'Cuba'",
            "category": cats["cay-tien-canh"],
            "regular_price": Decimal("90000"),
            "sale_price": Decimal("72000"),
            "stock_quantity": 40,
            "co2_requirement": "yes",
            "light_requirement": "high",
            "placement_position": "tien_canh",
            "care_level": "hard",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.2"),
            "temp_min": 20,
            "temp_max": 26,
            "coverage_area_cm2": 90,
            "image_url": "images/plants/tran-chau-cuba.webp",
            "description": (
                "Loài cây trải thảm lá nhỏ nhất thế giới, tạo lớp thảm dày mịn màng và nhả bọt oxy lấp lánh dưới "
                "đèn mạnh."
            ),
            "planting_guide": "Dùng nhíp mũi cong cắm từng cụm 5mm xuống nền dinh dưỡng ẩm trước khi vào nước.",
            "propagation_guide": "Tỉa mỏng lớp mặt khi thảm dày quá 3cm để tránh lớp dưới bị thiếu sáng.",
        },
        {
            "name": "Cây Cỏ Nhật Thủy Sinh",
            "slug": "co-nhat-thuy-sinh",
            "scientific_name": "Blyxa japonica",
            "category": cats["cay-tien-canh"],
            "regular_price": Decimal("50000"),
            "sale_price": Decimal("39000"),
            "stock_quantity": 65,
            "co2_requirement": "yes",
            "light_requirement": "medium",
            "placement_position": "tien_canh",
            "care_level": "medium",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.2"),
            "temp_min": 22,
            "temp_max": 28,
            "coverage_area_cm2": 110,
            "image_url": "images/plants/co-nhat-thuy-sinh.webp",
            "description": (
                "Bụi cỏ lá kim mềm mại chuyển sắc ánh đồng nhạt khi đủ sáng, rất đẹp để bo chân đá và chuyển tầng "
                "tiền - trung cảnh."
            ),
            "planting_guide": "Cắm ngập cổ rễ vào nền giàu sắt vi lượng, đặt nơi dòng chảy nhẹ.",
            "propagation_guide": "Khi bụi lớn phân nhiều nhánh, nhổ nhẹ tách bụi con trồng sang vị trí khác.",
        },
        {
            "name": "Cây Rau Má Hương Thủy Sinh",
            "slug": "rau-ma-huong-thuy-sinh",
            "scientific_name": "Hydrocotyle tripartita",
            "category": cats["cay-tien-canh"],
            "regular_price": Decimal("45000"),
            "sale_price": Decimal("35000"),
            "stock_quantity": 75,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "tien_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 150,
            "image_url": "images/plants/rau-ma-huong-thuy-sinh.webp",
            "description": (
                "Lá ba thùy nhỏ xinh mọc thành thảm bồng bềnh tự nhiên, dễ trồng ngay cả trong hồ không có CO2."
            ),
            "planting_guide": "Ấn nhẹ các đốt thân xuống mặt nền hoặc kẹp vào kẽ lũa để cây bò lan.",
            "propagation_guide": "Cắt đoạn thân bò có 3 - 4 đốt rễ rồi ghim sang vùng trống khác.",
        },
        {
            "name": "Cây Ráy Nana Petite Lá Siêu Nhỏ",
            "slug": "ray-nana-petite",
            "scientific_name": "Anubias barteri var. nana 'Petite'",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("95000"),
            "sale_price": Decimal("79000"),
            "stock_quantity": 50,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.8"),
            "temp_min": 22,
            "temp_max": 29,
            "coverage_area_cm2": 60,
            "image_url": "images/plants/ray-nana-petite.webp",
            "description": (
                "Phiên bản lá siêu nhỏ của dòng Ráy Nana, cực kỳ lý tưởng cho bể nano để bàn và tiểu cảnh chi tiết."
            ),
            "planting_guide": "Dùng keo dán thủy sinh chấm nhẹ gắn thân rễ lên đá hoặc cành lũa.",
            "propagation_guide": "Tách đoạn thân rễ dài trên 3cm có ít nhất 4 lá nhỏ.",
        },
        {
            "name": "Cây Bucep Ma Dương Đỏ",
            "slug": "bucep-ma-duong-do",
            "scientific_name": "Bucephalandra sp. 'Red'",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("145000"),
            "sale_price": Decimal("119000"),
            "stock_quantity": 35,
            "co2_requirement": "yes",
            "light_requirement": "medium",
            "placement_position": "gia_the",
            "care_level": "medium",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.2"),
            "temp_min": 21,
            "temp_max": 27,
            "coverage_area_cm2": 55,
            "image_url": "images/plants/bucep-ma-duong-do.webp",
            "description": (
                "Dòng Bucephalandra sưu tầm có gân lá ánh kim đỏ tía, mép lá gợn sóng nổi bật khi gắn đá núi."
            ),
            "planting_guide": "Không vùi rễ chính vào nền; buộc nhẹ lên đá trầm tích hoặc lũa chìm.",
            "propagation_guide": "Cắt ngang thân bò khi ngọn nhánh đã ra 4 - 5 lá thuần nước.",
        },
        {
            "name": "Cây Bucep Brownie Ghost Ánh Tím",
            "slug": "bucep-brownie-ghost",
            "scientific_name": "Bucephalandra motleyana 'Brownie'",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("165000"),
            "sale_price": Decimal("139000"),
            "stock_quantity": 28,
            "co2_requirement": "yes",
            "light_requirement": "medium",
            "placement_position": "gia_the",
            "care_level": "medium",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.2"),
            "temp_min": 21,
            "temp_max": 26,
            "coverage_area_cm2": 50,
            "image_url": "images/plants/bucep-brownie-ghost.webp",
            "description": (
                "Lá thon nhỏ màu xanh lam ánh tím độc đáo với các chấm phấn li ti lấp lánh dưới ánh đèn WRGB."
            ),
            "planting_guide": "Cố định vào kẽ đá mát, giữ nước sạch ổn định và tránh nắng gắt trực tiếp.",
            "propagation_guide": "Tách nhánh con dọc thân rễ khi cây bám chắc vào đá.",
        },
        {
            "name": "Cây Tiêu Thảo Xanh Wendtii",
            "slug": "tieu-thao-xanh-wendtii",
            "scientific_name": "Cryptocoryne wendtii 'Green'",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("50000"),
            "sale_price": Decimal("40000"),
            "stock_quantity": 70,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "trung_canh",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.5"),
            "ph_max": Decimal("7.8"),
            "temp_min": 21,
            "temp_max": 28,
            "coverage_area_cm2": 140,
            "image_url": "images/plants/tieu-thao-xanh-wendtii.webp",
            "description": (
                "Bụi tiêu thảo lá xanh ngọc viền lượn sóng tự nhiên, cực kỳ bền bỉ trong mọi loại nền và ánh sáng yếu."
            ),
            "planting_guide": "Cắm sâu phần rễ xuống phân nền ở khu vực trung cảnh hoặc góc bóng râm.",
            "propagation_guide": "Tách cây con mọc từ rễ ngầm khi đạt chiều cao 6 - 8cm.",
        },
        {
            "name": "Cây Dương Xỉ Ấn Độ Lá Xẻ",
            "slug": "duong-xi-an-do",
            "scientific_name": "Hygrophila pinnatifida",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("65000"),
            "sale_price": Decimal("49000"),
            "stock_quantity": 60,
            "co2_requirement": "yes",
            "light_requirement": "high",
            "placement_position": "trung_canh",
            "care_level": "medium",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 21,
            "temp_max": 27,
            "coverage_area_cm2": 110,
            "image_url": "images/plants/duong-xi-an-do.webp",
            "description": (
                "Lá xẻ thùy như lá dương xỉ chuyển sắc nâu đỏ cam rực rỡ ở mặt trên khi bổ sung kali và CO2."
            ),
            "planting_guide": "Có thể cắm trực tiếp xuống nền hoặc buộc vào đá lũa để rễ tự bám.",
            "propagation_guide": "Cắt các chồi nhánh ngang dài 6cm ghim vào kẽ đá mới.",
        },
        {
            "name": "Cây Rau Thơm Thủy Sinh Lùn",
            "slug": "rau-thom-thuy-sinh",
            "scientific_name": "Staurogyne repens",
            "category": cats["cay-trung-canh"],
            "regular_price": Decimal("60000"),
            "sale_price": Decimal("48000"),
            "stock_quantity": 65,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "trung_canh",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 100,
            "image_url": "images/plants/rau-thom-thuy-sinh.webp",
            "description": (
                "Bụi xanh tươi thân thấp đan kín sát đáy hồ, làm dải chuyển tiếp hoàn hảo giữa đá và thảm tiền cảnh."
            ),
            "planting_guide": "Cắt bớt ngọn cao và cắm thành cụm 3 - 4 thân ở chân đá trung cảnh.",
            "propagation_guide": "Ngọn vừa cắt tỉa đem cắm lại xuống nền sẽ mọc rễ rất nhanh.",
        },
        {
            "name": "Cây Diệp Tài Hồng Siêu Đỏ",
            "slug": "diep-tai-hong-sieu-do",
            "scientific_name": "Ludwigia palustris 'Super Red'",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("45000"),
            "sale_price": Decimal("35000"),
            "stock_quantity": 85,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "hau_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 110,
            "image_url": "images/plants/diep-tai-hong-sieu-do.webp",
            "description": (
                "Cây cắt cắm lên màu đỏ thẫm dễ nhất cho người mới chơi, không quá khắt khe về CO2 vẫn lên đỏ đẹp."
            ),
            "planting_guide": "Cắm thành khóm 5 - 7 cành phía hậu cảnh, giữ khoảng cách 1.5cm giữa các thân.",
            "propagation_guide": "Tỉa ngọn cao 10cm cắm lại vào nền để tạo bụi đỏ dày hơn.",
        },
        {
            "name": "Cây Vảy Ốc Xanh Hà Lan",
            "slug": "vay-oc-xanh",
            "scientific_name": "Rotala rotundifolia 'Green'",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("35000"),
            "sale_price": Decimal("28000"),
            "stock_quantity": 90,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "hau_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 120,
            "image_url": "images/plants/vay-oc-xanh.webp",
            "description": (
                "Dòng vảy ốc tán lá xanh tươi vươn cong duyên dáng theo dòng nước, cực kỳ khỏe và lọc nitrat tốt."
            ),
            "planting_guide": "Cắm sâu 2 đốt thân xuống phân nền, định kỳ tỉa ngang để cây đẻ nhiều nhánh.",
            "propagation_guide": "Nhân giống vô hạn bằng cách cắm lại các ngọn vừa cắt tỉa.",
        },
        {
            "name": "Cây Hẹ Nước Xoắn Vallisneria",
            "slug": "he-nuoc-xoan-vallisneria",
            "scientific_name": "Vallisneria spiralis",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("38000"),
            "sale_price": Decimal("29000"),
            "stock_quantity": 75,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "hau_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("8.0"),
            "temp_min": 18,
            "temp_max": 29,
            "coverage_area_cm2": 130,
            "image_url": "images/plants/he-nuoc-xoan-vallisneria.webp",
            "description": (
                "Tán lá dài mềm đung đưa nhịp nhàng theo luồng nước lọc, giúp che ống lọc và sưởi phía sau bể."
            ),
            "planting_guide": "Cắm phần rễ trắng vào nền cát sỏi nhưng để lộ phần cổ ngọn cây.",
            "propagation_guide": "Cây tự phóng ngó ngang trên mặt nền tạo dải rèm xanh tự nhiên.",
        },
        {
            "name": "Cây Thủy Cúc Thủy Sinh",
            "slug": "thuy-cuc-thuy-sinh",
            "scientific_name": "Hygrophila difformis",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("40000"),
            "sale_price": Decimal("32000"),
            "stock_quantity": 80,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "hau_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.8"),
            "temp_min": 21,
            "temp_max": 29,
            "coverage_area_cm2": 150,
            "image_url": "images/plants/thuy-cuc-thuy-sinh.webp",
            "description": (
                "Cây hậu cảnh hấp thụ chất thải cá và nitrat cực mạnh giúp hồ mới cân bằng sinh học nhanh, chống "
                "rêu hại."
            ),
            "planting_guide": "Cắm cành thẳng đứng phía góc bể có ánh sáng trung bình trở lên.",
            "propagation_guide": "Cắt ngang thân và cắm phần ngọn xuống nền sau khi cây cao chạm mặt nước.",
        },
        {
            "name": "Cây Rong La Hán Xanh",
            "slug": "rong-la-han-xanh",
            "scientific_name": "Cabomba caroliniana",
            "category": cats["cay-hau-canh"],
            "regular_price": Decimal("35000"),
            "sale_price": Decimal("25000"),
            "stock_quantity": 85,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "hau_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 120,
            "image_url": "images/plants/rong-la-han-xanh.webp",
            "description": (
                "Tán lá xòe tròn như quạt tơ xanh mướt, là nơi trú ẩn an toàn cho cá bảy màu con và tép cảnh."
            ),
            "planting_guide": "Buộc nhẹ 3 - 4 thân bằng chỉ hoặc cắm xuống sỏi nền dày 3cm.",
            "propagation_guide": "Cắt ngọn khi cây dài trên 25cm và cắm lại xuống nền.",
        },
        {
            "name": "Rêu Java Thủy Sinh Bám Lũa",
            "slug": "reu-java-thuy-sinh",
            "scientific_name": "Taxiphyllum barbieri",
            "category": cats["reu-duong-xi"],
            "regular_price": Decimal("45000"),
            "sale_price": Decimal("35000"),
            "stock_quantity": 70,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.5"),
            "ph_max": Decimal("8.0"),
            "temp_min": 18,
            "temp_max": 29,
            "coverage_area_cm2": 100,
            "image_url": "images/plants/reu-java-thuy-sinh.webp",
            "description": (
                "Dòng rêu quốc dân bền bỉ nhất, sống tốt trong bể nuôi tép không CO2 và chịu được nhiệt độ nước ấm."
            ),
            "planting_guide": "Trải một lớp rêu mỏng lên cành lũa hoặc vỉ inox rồi quấn chỉ cotton mảnh.",
            "propagation_guide": "Tỉa gọn tán rêu bằng kéo bén định kỳ để giữ mặt rêu xanh đều và sạch cặn.",
        },
        {
            "name": "Rêu Mini Taiwan Xanh Mịn",
            "slug": "reu-mini-taiwan",
            "scientific_name": "Taxiphyllum alternans",
            "category": cats["reu-duong-xi"],
            "regular_price": Decimal("65000"),
            "sale_price": Decimal("52000"),
            "stock_quantity": 55,
            "co2_requirement": "yes",
            "light_requirement": "medium",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.2"),
            "temp_min": 20,
            "temp_max": 26,
            "coverage_area_cm2": 90,
            "image_url": "images/plants/reu-mini-taiwan.webp",
            "description": (
                "Tán rêu rũ hình tam giác mềm mại cực kỳ ăn ảnh trên các bộ lũa rừng cổ thụ hoặc làm vỉ thảm đáy."
            ),
            "planting_guide": "Cắt vụn rêu hoặc trải lớp mỏng lên đá lũa rồi cố định bằng cước hoặc keo chuyên dụng.",
            "propagation_guide": "Phần rêu tỉa ra có thể đem buộc tiếp lên vỉ gốm để nhân tán mới.",
        },
        {
            "name": "Rêu Phượng Hoàng Fissidens Mỹ",
            "slug": "reu-phuong-hoang-fissidens",
            "scientific_name": "Fissidens fontanus",
            "category": cats["reu-duong-xi"],
            "regular_price": Decimal("95000"),
            "sale_price": Decimal("78000"),
            "stock_quantity": 40,
            "co2_requirement": "yes",
            "light_requirement": "medium",
            "placement_position": "gia_the",
            "care_level": "medium",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("5.8"),
            "ph_max": Decimal("7.2"),
            "temp_min": 20,
            "temp_max": 26,
            "coverage_area_cm2": 70,
            "image_url": "images/plants/reu-phuong-hoang-fissidens.webp",
            "description": (
                "Rêu Fissidens bám đá xù mịn như lông phượng hoàng, tạo lớp rêu cổ kính cho đá núi Seiryu và Ohko."
            ),
            "planting_guide": "Chấm keo dán thủy sinh hoặc quấn lưới mịn lên đá nham thạch nơi có dòng nước sạch.",
            "propagation_guide": "Tỉa sát 1cm khi bụi rêu phồng dày để kích mầm non bám chắc hơn vào đá.",
        },
        {
            "name": "Cây Dương Xỉ Sừng Hươu Windelov",
            "slug": "duong-xi-sung-huou",
            "scientific_name": "Microsorum pteropus 'Windelov'",
            "category": cats["reu-duong-xi"],
            "regular_price": Decimal("70000"),
            "sale_price": Decimal("55000"),
            "stock_quantity": 50,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 28,
            "coverage_area_cm2": 130,
            "image_url": "images/plants/duong-xi-sung-huou.webp",
            "description": ("Đầu lá chẻ nhánh tua rua đẹp mắt như gạc hươu, cực kỳ khỏe và không cần bổ sung CO2."),
            "planting_guide": "Buộc thân rễ nổi lên gốc lũa hoặc kẹp vào hốc đá, tuyệt đối không chôn rễ xuống nền.",
            "propagation_guide": "Tách cây con mọc ở đầu lá già hoặc chia đoạn thân rễ dài trên 4cm.",
        },
        {
            "name": "Cây Dương Xỉ Châu Phi Bolbitis",
            "slug": "duong-xi-chau-phi-bolbitis",
            "scientific_name": "Bolbitis heudelotii",
            "category": cats["reu-duong-xi"],
            "regular_price": Decimal("110000"),
            "sale_price": Decimal("89000"),
            "stock_quantity": 35,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "slow",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.4"),
            "temp_min": 20,
            "temp_max": 27,
            "coverage_area_cm2": 140,
            "image_url": "images/plants/duong-xi-chau-phi-bolbitis.webp",
            "description": (
                "Dương xỉ lá xanh trong suốt dạng lông chim tuyệt đẹp, giúp bố cục rừng thủy sinh thêm chiều sâu "
                "tự nhiên."
            ),
            "planting_guide": "Buộc lên thân lũa ở vị trí dòng nước chảy qua nhẹ để lá luôn xanh sạch.",
            "propagation_guide": "Cắt đôi thân rễ khi bụi có trên 6 nhánh lá khỏe.",
        },
        {
            "name": "Cây Bèo Nhật Rễ Đỏ Thủy Sinh",
            "slug": "beo-nhat-re-do",
            "scientific_name": "Phyllanthus fluitans",
            "category": cats["cay-noi-ban-can"],
            "regular_price": Decimal("45000"),
            "sale_price": Decimal("35000"),
            "stock_quantity": 60,
            "co2_requirement": "no",
            "light_requirement": "medium",
            "placement_position": "tien_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.5"),
            "temp_min": 20,
            "temp_max": 29,
            "coverage_area_cm2": 120,
            "image_url": "images/plants/beo-nhat-re-do.webp",
            "description": (
                "Cây nổi mặt nước lá tròn ánh đỏ đồng kèm bộ rễ tơ đỏ rũ xuống cực đẹp, hút nitrat giảm rêu hại."
            ),
            "planting_guide": "Thả nhẹ lên mặt nước hồ ở khu vực ít sóng bề mặt, có thể dùng vòng chặn bèo.",
            "propagation_guide": "Cây tự tách nhánh trên mặt nước sau mỗi 5 - 7 ngày.",
        },
        {
            "name": "Cây Bèo Mỹ Rễ Chùm Lọc Nước",
            "slug": "beo-my-thuy-sinh",
            "scientific_name": "Limnobium laevigatum",
            "category": cats["cay-noi-ban-can"],
            "regular_price": Decimal("35000"),
            "sale_price": Decimal("25000"),
            "stock_quantity": 75,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "tien_canh",
            "care_level": "easy",
            "growth_rate": "fast",
            "leaf_state": "submerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.8"),
            "temp_min": 18,
            "temp_max": 30,
            "coverage_area_cm2": 150,
            "image_url": "images/plants/beo-my-thuy-sinh.webp",
            "description": (
                "Bộ rễ trắng dài buông rủ tạo bóng râm tự nhiên cho cá Betta, cá bảy màu và làm sạch nước hồ mới."
            ),
            "planting_guide": "Thả trực tiếp lên mặt nước hồ kính hoặc hồ bán cạn ngoài trời.",
            "propagation_guide": "Bụi mẹ tự đẻ cây con liên tục theo dây nổi trên mặt nước.",
        },
        {
            "name": "Cây Trầu Bà Lá Xẻ Bán Cạn",
            "slug": "trau-ba-la-xe-ban-can",
            "scientific_name": "Epipremnum pinnatum",
            "category": cats["cay-noi-ban-can"],
            "regular_price": Decimal("65000"),
            "sale_price": Decimal("49000"),
            "stock_quantity": 45,
            "co2_requirement": "no",
            "light_requirement": "low",
            "placement_position": "gia_the",
            "care_level": "easy",
            "growth_rate": "medium",
            "leaf_state": "emerged",
            "ph_min": Decimal("6.0"),
            "ph_max": Decimal("7.8"),
            "temp_min": 18,
            "temp_max": 32,
            "coverage_area_cm2": 160,
            "image_url": "images/plants/trau-ba-la-xe-ban-can.webp",
            "description": (
                "Cây bán cạn kẹp thành hồ kính lọc nước siêu khỏe, bộ rễ thủy canh hút độc tố cực nhanh cho bể cá."
            ),
            "planting_guide": "Kẹp phần thân lá phía trên mặt nước, chỉ để phần rễ ngập trong bể.",
            "propagation_guide": "Cắt đốt thân có mắt rễ và ngâm đầu gốc vào nước sạch.",
        },
    ]

    prods = {}
    for p_data in products_data:
        slug = p_data["slug"]
        prod, _ = Product.objects.update_or_create(slug=slug, defaults=p_data)
        prods[slug] = prod
    print(f"✓ Đã đồng bộ {len(prods)} sản phẩm cây cảnh & thông số sinh học")

    # 3.1. Album ảnh chi tiết cho Cây Ráy Nana (nếu tệp ảnh tồn tại trong media/products/gallery/)
    ray_nana = prods["cay-ray-nana-thuy-sinh"]
    gallery_specs = [
        ("products/gallery/ray_nana_detail_1.webp", "Bụi ráy xanh mướt rễ trắng khỏe", 1),
        ("products/gallery/ray_nana_layout_2.webp", "Phối gắn lũa & đá trong hồ tự nhiên", 2),
        ("products/gallery/ray_nana_macro_3.webp", "Cận cảnh lá thuần nước sạch ốc hại", 3),
    ]
    for rel_path, caption, order_num in gallery_specs:
        abs_path = os.path.join(settings.MEDIA_ROOT, rel_path)
        if os.path.exists(abs_path):
            ProductImage.objects.get_or_create(
                product=ray_nana,
                image=rel_path,
                defaults={"caption": caption, "order": order_num},
            )

    # 3.2. Biến thể quy cách & Lô tồn kho FIFO (tổng tồn biến thể = stock_quantity = lô sạch khả dụng)
    for prod in prods.values():
        base_price = prod.current_price
        sub_stock = (prod.stock_quantity * 4) // 10
        inv_stock = (prod.stock_quantity * 4) // 10
        cer_stock = max(0, prod.stock_quantity - sub_stock - inv_stock)

        ProductVariant.objects.update_or_create(
            product=prod,
            name="Bụi lá nước thuần dưỡng (Cắm hồ ngay)",
            defaults={
                "sku_code": f"SKU-{prod.id}-SUBMERGED",
                "price": base_price,
                "stock": sub_stock,
                "is_default": True,
                "is_active": True,
            },
        )
        ProductVariant.objects.update_or_create(
            product=prod,
            name="Cốc cấy mô Invitro (Sạch ốc hại)",
            defaults={
                "sku_code": f"SKU-{prod.id}-INVITRO",
                "price": Decimal(int(base_price * 9 // 10)),
                "stock": inv_stock,
                "is_default": False,
                "is_active": True,
            },
        )
        ProductVariant.objects.update_or_create(
            product=prod,
            name="Chậu gốm / Gắn giá thể sẵn",
            defaults={
                "sku_code": f"SKU-{prod.id}-CERAMIC",
                "price": Decimal(int(base_price * 135 // 100)),
                "stock": cer_stock,
                "is_default": False,
                "is_active": True,
            },
        )

        InventoryLot.objects.update_or_create(
            lot_code=f"LOT-2026-{prod.id}-01",
            defaults={
                "product": prod,
                "quantity_received": prod.stock_quantity + 5,
                "quantity_available": prod.stock_quantity,
                "status": "healthy_submerged",
                "note": "Lô thuần dưỡng lá nước khỏe mạnh, sẵn sàng xuất kho FIFO.",
            },
        )

    InventoryLot.objects.get_or_create(
        lot_code=f"LOT-QUARANTINE-{ray_nana.id}",
        defaults={
            "product": ray_nana,
            "quantity_received": 20,
            "quantity_available": 15,
            "status": "quarantined",
            "note": "Cảnh báo úng rữa lá do sốc nhiệt - Đang cách ly dưỡng lại, KHÔNG bán.",
        },
    )
    print("✓ Đã đồng bộ biến thể quy cách & lô kho FIFO (kèm lô cách ly)")

    # 4. Mã giảm giá (Coupons)
    Coupon.objects.get_or_create(
        code="AQUA2026",
        defaults={
            "discount_type": "percent",
            "discount_value": Decimal("10"),
            "min_order_value": Decimal("100000"),
            "is_active": True,
        },
    )
    Coupon.objects.get_or_create(
        code="FREESHIP",
        defaults={
            "discount_type": "fixed",
            "discount_value": Decimal("30000"),
            "min_order_value": Decimal("200000"),
            "is_active": True,
        },
    )
    print("✓ Đã đồng bộ mã giảm giá (AQUA2026, FREESHIP)")

    # 5. Cơ sở dữ liệu 10 Bố cục hồ mẫu bản quyền mở (CC0 / Public Domain / CC BY / CC BY-SA)
    tran_chau = prods["cay-tran-chau-ngoc-trai"]
    tieu_thao = prods["cay-tieu-thao-nau"]
    vay_oc = prods["cay-vay-oc-sieu-do"]

    preset_catalog = [
        {
            "name": "Bể Bán Cạn Lũa Đá & Dương Xỉ Nano (Hồ 35cm)",
            "tank_size": "Hồ 35 x 25 x 28 cm",
            "tank_width_cm": 35,
            "recommended_space": "nano",
            "style": "Rimless Bán Cạn & Thác Nhỏ",
            "co2_required": "no",
            "light_level": "low",
            "description": (
                "Bể kính siêu trong giấu keo gọn gàng cho góc bàn nhỏ, kết hợp ráy thủy sinh, dương xỉ bám lũa "
                "và thác sương tạo điểm nhấn thư giãn."
            ),
            "total_price": Decimal("175000"),
            "plant_list_text": "- 2 Chậu Ráy Nana (Gắn lũa & tiền cảnh)\n- 1 Bụi Tiêu Thảo Nâu (Điểm góc lũa)",
            "image": "tanks/tank_01_nano_wood.webp",
            "license_name": "CC0 1.0 Public Domain",
            "source_attribution": "Dileepkumardr (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Nature_Aquarium_Aquascape.jpg",
            "items": [
                (ray_nana, 2, "Chính cảnh (Gắn khúc lũa)"),
                (tieu_thao, 1, "Trung cảnh (Chân lũa)"),
            ],
        },
        {
            "name": "Bể Rêu Rừng Xanh & Cá Neon Rimless (Hồ 40cm)",
            "tank_size": "Hồ 40 x 25 x 28 cm",
            "tank_width_cm": 40,
            "recommended_space": "nano",
            "style": "Nature Rừng Rêu Đường Mòn",
            "co2_required": "yes",
            "light_level": "medium",
            "description": (
                "Bể kính không viền phong cách vòm rừng rêu cổ thụ kết hợp đường cát trắng và đàn cá neon, phù "
                "hợp bàn học và bàn làm việc."
            ),
            "total_price": Decimal("260000"),
            "plant_list_text": (
                "- 2 Cốc Trân Châu Ngọc Trai (Thảm xanh hai bên)\n- 1 Chậu Ráy Nana (Bám vòm lũa)\n- 1 Bụi "
                "Tiêu Thảo Nâu (Góc hốc đá)"
            ),
            "image": "tanks/tank_02_nano_neon.webp",
            "license_name": "CC BY-SA 3.0",
            "source_attribution": "Cho Jin-sun / 조진선 (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:90x45x45,_KAPS_%EB%8C%80%EC%83%81.jpg",
            "items": [
                (tran_chau, 2, "Tiền cảnh (Thảm đáy)"),
                (ray_nana, 1, "Trung cảnh (Kẽ đá)"),
                (tieu_thao, 1, "Hậu cảnh góc bể"),
            ],
        },
        {
            "name": "Bể Kính Siêu Trong Lũa Đá Để Bàn (Hồ 45cm)",
            "tank_size": "Hồ 45 x 28 x 30 cm",
            "tank_width_cm": 45,
            "recommended_space": "medium",
            "style": "Nature Lũa Chéo & Thảm Xanh",
            "co2_required": "no",
            "light_level": "medium",
            "description": (
                "Thiết kế bể kính frameless thanh thoát dáng nằm ngang, bố cục lũa vươn nghiêng cùng thảm cây "
                "xanh dịu mắt rất hợp bàn gỗ hoặc tủ văn phòng."
            ),
            "total_price": Decimal("220000"),
            "plant_list_text": "- 2 Chậu Ráy Nana (Gắn thân lũa)\n- 2 Bụi Tiêu Thảo Nâu (Gốc lũa tạo tầng)",
            "image": "tanks/tank_03_office_hood_45.webp",
            "license_name": "CC BY-SA 3.0",
            "source_attribution": "Cho Jaesun (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Cho_Jaesun_2020_AGA_Top_10.jpg",
            "items": [
                (ray_nana, 2, "Trung cảnh (Gắn cụm đá)"),
                (tieu_thao, 2, "Hậu cảnh (Tạo chiều sâu)"),
            ],
        },
        {
            "name": "Set Bố Cục Thảo Nguyên Iwagumi (Hồ 60cm)",
            "tank_size": "Hồ 60 x 40 x 40 cm",
            "tank_width_cm": 60,
            "recommended_space": "medium",
            "style": "Phong cách Iwagumi Nhật Bản",
            "co2_required": "yes",
            "light_level": "high",
            "description": "Bố cục thảm cỏ xanh mướt kết hợp đá tạo chiều sâu thảo nguyên tĩnh tại.",
            "total_price": Decimal("400000"),
            "plant_list_text": (
                "- 3 Cốc Trân Châu Ngọc Trai (Tiền cảnh)\n- 2 Chậu Ráy Nana (Kẽ đá)\n- 1 Bụi Tiêu Thảo Nâu "
                "(Hậu cảnh)"
            ),
            "image": "tanks/tank_04_iwagumi_60.webp",
            "license_name": "CC BY-SA 3.0",
            "source_attribution": "Moritz Holzinger (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Iwagumi_Scape.jpg",
            "items": [
                (tran_chau, 3, "Tiền cảnh (Thảm nền)"),
                (ray_nana, 2, "Trung cảnh (Kẽ đá)"),
                (tieu_thao, 1, "Hậu cảnh (Chân đá)"),
            ],
        },
        {
            "name": "Bố Cục Tam Giác Lũa Đèn Thanh & Cây Bán Cạn (Hồ 60cm)",
            "tank_size": "Hồ 60 x 40 x 40 cm",
            "tank_width_cm": 60,
            "recommended_space": "medium",
            "style": "Tam Giác Đá Lũa Bán Cạn",
            "co2_required": "yes",
            "light_level": "medium",
            "description": (
                "Khối lũa tập trung 2/3 góc trái vươn cành lá vượt mặt nước dưới thanh LED siêu mảnh, chừa bãi "
                "cỏ mở khoáng đạt bên phải."
            ),
            "total_price": Decimal("370000"),
            "plant_list_text": (
                "- 2 Cốc Trân Châu Ngọc Trai (Bãi cỏ phải)\n- 2 Chậu Ráy Nana (Gốc lũa)\n- 2 Bụi Tiêu Thảo "
                "Nâu (Cụm trung cảnh)"
            ),
            "image": "tanks/tank_05_triangle_60.webp",
            "license_name": "CC BY-SA 4.0",
            "source_attribution": "Brudinho5 (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Aquascape_im_Triangel_Design.jpg",
            "items": [
                (tran_chau, 2, "Tiền cảnh (Bãi mở bên phải)"),
                (ray_nana, 2, "Trung cảnh (Gắn khúc lũa chính)"),
                (tieu_thao, 2, "Hậu cảnh (Tán gốc lũa trái)"),
            ],
        },
        {
            "name": "Đỉnh Núi Song Sinh Minilandschaft (Hồ 60cm)",
            "tank_size": "Hồ 60 x 30 x 36 cm",
            "tank_width_cm": 60,
            "recommended_space": "medium",
            "style": "Iwagumi Minilandschaft Thảm Cỏ",
            "co2_required": "yes",
            "light_level": "high",
            "description": (
                "Hai khối đá vươn đỉnh bất đối xứng phủ thảm Trân Châu Ngọc Trai dày mượt, mang nét hùng vĩ mà "
                "vẫn gọn trên mặt bàn dài."
            ),
            "total_price": Decimal("455000"),
            "plant_list_text": (
                "- 4 Cốc Trân Châu Ngọc Trai (Phủ sườn đồi)\n- 1 Chậu Ráy Nana (Chân hẻm đá)\n- 2 Bụi Tiêu "
                "Thảo Nâu (Kẽ núi)"
            ),
            "image": "tanks/tank_06_minilandschaft_60.webp",
            "license_name": "CC BY-SA 4.0",
            "source_attribution": "Lennart Jöhnk (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Aquascaping-minilandschaft-lennart.jpg",
            "items": [
                (tran_chau, 4, "Tiền cảnh (Phủ kín sườn đồi)"),
                (ray_nana, 1, "Trung cảnh (Kẽ chân đá)"),
                (tieu_thao, 2, "Điểm nhấn hẻm đá"),
            ],
        },
        {
            "name": "Hẻm Núi Iwagumi Thảm Ngọc Trai (Hồ 90cm)",
            "tank_size": "Hồ 90 x 45 x 45 cm",
            "tank_width_cm": 90,
            "recommended_space": "large",
            "style": "Sơn Thủy Iwagumi Đá Vách",
            "co2_required": "yes",
            "light_level": "high",
            "description": (
                "Dãy đá tai mèo dựng vách hẻm núi dẫn điểm hút mắt ở trung tâm, bao quanh bởi thảm xanh mịn "
                "cho bàn lớn hoặc tủ phòng khách."
            ),
            "total_price": Decimal("505000"),
            "plant_list_text": "- 5 Cốc Trân Châu Ngọc Trai (Thảm hai sườn núi)\n- 2 Chậu Ráy Nana (Khe đá hẻm núi)",
            "image": "tanks/tank_07_mountain_90.webp",
            "license_name": "CC BY-SA 3.0",
            "source_attribution": "Peter Kirwan (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Peter_Kirwan_Mountainscape.jpg",
            "items": [
                (tran_chau, 5, "Tiền cảnh & Triền núi"),
                (ray_nana, 2, "Trung cảnh (Khe đá hẻm núi)"),
            ],
        },
        {
            "name": "Set Bố Cục Rừng Lũa Thủy Sinh Tự Nhiên (Hồ 90cm)",
            "tank_size": "Hồ 90 x 45 x 45 cm",
            "tank_width_cm": 90,
            "recommended_space": "large",
            "style": "Phong cách Nature Rừng Nhiệt Đới",
            "co2_required": "yes",
            "light_level": "medium",
            "description": "Bố cục lũa tự nhiên kết hợp cây ráy, tiêu thảo và vảy ốc đỏ rực rỡ.",
            "total_price": Decimal("325000"),
            "plant_list_text": (
                "- 2 Chậu Ráy Nana (Gắn thân lũa)\n- 3 Bó Vảy Ốc Siêu Đỏ (Hậu cảnh)\n- 2 Bụi Tiêu Thảo Nâu " "(Gốc lũa)"
            ),
            "image": "tanks/tank_08_jungle_wood_90.webp",
            "license_name": "CC BY-SA 4.0",
            "source_attribution": "George Farmer (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Jungle_style_aquascape.jpg",
            "items": [
                (ray_nana, 2, "Gắn thân lũa"),
                (vay_oc, 3, "Hậu cảnh (Tạo tán đỏ)"),
                (tieu_thao, 2, "Trung cảnh (Gốc lũa)"),
            ],
        },
        {
            "name": "Bể Rừng Già Nền Đèn Backlight Sáng Thoáng (Hồ 90cm)",
            "tank_size": "Hồ 90 x 45 x 45 cm",
            "tank_width_cm": 90,
            "recommended_space": "large",
            "style": "Nature Backlight Rừng Thưa",
            "co2_required": "yes",
            "light_level": "medium",
            "description": (
                "Bố cục đảo cây hai bên chừa khoảng sáng xanh dịu ở giữa, hợp tường sáng màu và văn phòng hiện "
                "đại cần chiều sâu thị giác."
            ),
            "total_price": Decimal("335000"),
            "plant_list_text": (
                "- 2 Chậu Ráy Nana (Bám nhánh lũa)\n- 3 Bụi Tiêu Thảo Nâu (Chân cụm đảo)\n- 2 Bó Vảy Ốc "
                "Siêu Đỏ (Điểm sắc hậu cảnh)"
            ),
            "image": "tanks/tank_09_forest_backlight_90.webp",
            "license_name": "CC BY 3.0",
            "source_attribution": "Georg Pirrung (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:Forests_Underwater_(122868199).jpeg",
            "items": [
                (ray_nana, 2, "Bám cành lũa vươn cao"),
                (tieu_thao, 3, "Trung cảnh hai đảo"),
                (vay_oc, 2, "Hậu cảnh điểm sắc đỏ"),
            ],
        },
        {
            "name": "Vườn Thủy Sinh Hà Lan Vảy Ốc Rực Đỏ (Hồ 120cm)",
            "tank_size": "Hồ 120 x 50 x 50 cm",
            "tank_width_cm": 120,
            "recommended_space": "large",
            "style": "Phong cách Dutch Garden Đa Sắc",
            "co2_required": "yes",
            "light_level": "high",
            "description": (
                "Tầng tán cắt cắm nhiều màu sắc tương phản rực rỡ với bụi Vảy Ốc Siêu Đỏ, phù hợp quầy lễ tân "
                "hoặc tủ kệ rộng chịu tải tốt."
            ),
            "total_price": Decimal("535000"),
            "plant_list_text": (
                "- 5 Bó Vảy Ốc Siêu Đỏ (Cụm đỏ rực trung-hậu cảnh)\n- 3 Cốc Trân Châu Ngọc Trai (Thảm tiền "
                "cảnh)\n- 3 Bụi Tiêu Thảo Nâu (Chân tầng bụi)"
            ),
            "image": "tanks/tank_10_dutch_red_120.webp",
            "license_name": "CC BY-SA 3.0",
            "source_attribution": "Shay Fertig (Wikimedia Commons)",
            "source_url": "https://commons.wikimedia.org/wiki/File:The_Enchanted_Garden_by_Shay_Fertig.jpg",
            "items": [
                (vay_oc, 5, "Hậu cảnh (Khối sắc đỏ chủ đạo)"),
                (tran_chau, 3, "Tiền cảnh (Viền thảm xanh)"),
                (tieu_thao, 3, "Trung cảnh (Chuyển tầng màu nâu đồng)"),
            ],
        },
    ]

    for spec in preset_catalog:
        computed_total = sum((item_prod.current_price * qty for item_prod, qty, _ in spec["items"]), Decimal("0"))
        preset_obj, _ = LayoutPreset.objects.update_or_create(
            name=spec["name"],
            defaults={
                "tank_size": spec["tank_size"],
                "tank_width_cm": spec["tank_width_cm"],
                "recommended_space": spec["recommended_space"],
                "style": spec["style"],
                "co2_required": spec["co2_required"],
                "light_level": spec["light_level"],
                "description": spec["description"],
                "total_price": computed_total,
                "plant_list_text": spec["plant_list_text"],
                "image": spec["image"],
                "license_name": spec["license_name"],
                "source_attribution": spec["source_attribution"],
                "source_url": spec["source_url"],
            },
        )
        for item_prod, qty, role in spec["items"]:
            LayoutPresetItem.objects.update_or_create(
                preset=preset_obj,
                product=item_prod,
                defaults={"quantity": qty, "layer_role": role},
            )
        preset_obj.sync_total_price(save=True)
    print(f"✓ Đã đồng bộ {len(preset_catalog)} Bố cục hồ mẫu kèm ảnh bản quyền mở")

    # 6. Cẩm nang thủy sinh chuyên sâu (8 bài viết dài kèm nguồn tham khảo)
    articles_catalog = [
        {
            "slug": "huong-dan-setup-be-iwagumi-cho-nguoi-moi",
            "title": "Cẩm Nang Setup Bố Cục Thảo Nguyên Đá Iwagumi Chuẩn Tỉ Lệ Vàng",
            "category": "Kỹ thuật bố cục",
            "thumbnail": "images/iwagumi_60cm.webp",
            "source_name": "Aquasabi Aquascaping Wiki",
            "source_url": "https://www.aquasabi.com/aquascaping-wiki",
            "summary": (
                "Chi tiết cách chọn và sắp xếp nhóm đá Oyaishi, Fukuishi, Soeishi theo tỉ lệ 1:1.618, xử lý biến động "
                "độ cứng nước từ đá Seiryu và kỹ thuật cắm cây tiền cảnh giúp thảm bò xanh mượt."
            ),
            "content": (
                "Iwagumi là phong cách bố cục tối giản do cố nghệ nhân Takashi Amano khởi xướng, lấy cảm hứng từ vườn "
                "đá truyền thống Nhật Bản. Đặc trưng của bể Iwagumi là sử dụng hoàn toàn đá làm bố cục cứng (loại bỏ "
                "lũa) kết hợp cùng một hoặc hai loài cây tiền cảnh tạo thành thảm cỏ trải rộng.\n\n"
                "1. Nguyên tắc chọn số lượng và vai trò từng viên đá:\n"
                "Một bố cục Iwagumi chuẩn thường dùng số lẻ các viên đá (3, 5 hoặc 7 viên) để tạo cảm giác tự nhiên, "
                "tránh đối xứng cứng nhắc. Bốn vai trò cơ bản gồm:\n"
                "- Oyaishi (Đá chính): Viên đá lớn nhất, dáng đẹp và sắc nét nhất, đặt tại điểm vàng 1/3 chiều ngang bể "
                "và hơi nghiêng theo hướng dòng chảy để tạo cảm giác chuyển động.\n"
                "- Fukuishi (Đá phụ): Kích thước bằng khoảng 2/3 viên Oyaishi, đặt chếch phía đối diện nhằm cân bằng "
                "thị giác và định hướng bố cục.\n"
                "- Soeishi (Đá phụ trợ): Nhóm đá cỡ trung đặt sát chân Oyaishi để làm bệ đỡ, tạo chiều sâu cho cụm đá chính.\n"
                "- Suteishi (Đá đệm): Các viên đá nhỏ nằm rải rác phía trước hoặc xen kẽ giữa thảm cây để nối liền phần "
                "cứng và phần thảm xanh.\n\n"
                "2. Lưu ý hóa tính nước khi dùng đá kẹp vôi:\n"
                "Đá Seiryu hoặc đá da voi rất được ưa chuộng vì đường vân sắc sảo, nhưng chúng có chứa khoáng canxi "
                "làm tăng nhẹ GH, KH và pH theo thời gian, đặc biệt khi bạn sủi CO2 tạo axit carbonic nhẹ trong nước. "
                "Trong tháng đầu, hãy duy trì thay nước 40% đều đặn hai lần mỗi tuần và ưu tiên phân nền có khả năng "
                "đệm pH ổn định. Nếu không muốn biến động thông số nước, bạn có thể thay bằng đá nham thạch hoặc đá trung tính.\n\n"
                "3. Kỹ thuật trải nền và cắm thảm tiền cảnh:\n"
                "Độ dốc nền là yếu tố sống còn giúp bể Iwagumi có chiều sâu. Nên đổ lớp phân nền phía trước dày khoảng "
                "3-4cm và nâng cao dần về phía sau lên 8-12cm, dùng thanh nhựa chèn giữa lớp nền để giữ dốc không bị "
                "trượt khi vào nước. Với Trân Châu Ngọc Trai hoặc Ngưu Mao Chiên lùn, hãy chia cốc cây thành nhiều cụm "
                "nhỏ (mỗi cụm 5-8 thân), dùng nhíp gắp nghiêng 45 độ cắm sâu khoảng 1.5cm để cây bám chặt và hạn chế nổi.\n\n"
                "4. Vận hành đèn, CO2 và cắt tỉa định kỳ:\n"
                "Hai tuần đầu chỉ nên mở đèn 5-6 giờ/ngày với cường độ trung bình để rễ non kịp bám nền trước khi "
                "đẩy sáng lên 7-8 giờ. Duy trì CO2 ổn định ở mức 20-30 ppm (đo bằng drop checker chuyển màu xanh lá "
                "chuối) và cắt tỉa lớp thảm khi dày trên 2cm để phần gốc không bị thiếu sáng dẫn đến úa vàng hoặc bong mảng."
            ),
        },
        {
            "slug": "cach-phong-ngua-reu-hai-khi-moi-lam-be",
            "title": "Bí Quyết Kiểm Soát Nước & Phòng Ngừa Rêu Hại Tuần Đầu Tiên",
            "category": "Kinh nghiệm dưỡng hồ",
            "thumbnail": "images/anubias_nana.webp",
            "source_name": "The 2Hr Aquarist",
            "source_url": "https://www.2hraquarist.com/",
            "summary": (
                "Phân tích nguyên nhân gốc rễ gây bùng phát tảo nâu, rêu tóc và rêu chùm đen ở bể mới khởi tạo, "
                "cùng lịch thay nước và cân bằng 3 trụ cột ánh sáng, CO2 và dòng chảy."
            ),
            "content": (
                "Phần lớn người mới chơi thủy sinh thường coi rêu hại là kẻ thù cần tiêu diệt bằng hóa chất diệt rêu. "
                "Tuy nhiên, theo triết lý kiểm soát sinh học hiện đại, rêu hại thực chất là dấu hiệu cảnh báo sự mất "
                "cân bằng trong bể, đặc biệt là trong 2 đến 4 tuần đầu khi phân nền mới giải phóng lượng lớn amoniac "
                "và dinh dưỡng vào cột nước.\n\n"
                "1. Hiểu đúng nguyên nhân bùng phát rêu hại:\n"
                "Cây thủy sinh vừa cắm xuống bể cần thời gian phục hồi bộ rễ và thích nghi với môi trường nước mới. "
                "Trong giai đoạn này, khả năng hấp thụ dinh dưỡng của cây còn yếu. Nếu bạn bật đèn quá mạnh hoặc thời "
                "gian chiếu sáng quá dài, ánh sáng đóng vai trò như chất xúc tác đẩy nhu cầu trao đổi chất vượt quá "
                "lượng CO2 hiện có, khiến cây bị stress, rò rỉ dưỡng chất hữu cơ và tạo cơ hội cho bào tử rêu bùng phát.\n\n"
                "2. Lịch thay nước vàng trong 21 ngày đầu:\n"
                "- Tuần 1 (Ngày 1 - 7): Thay 40-50% thể tích nước cách ngày (3 lần/tuần) để rút bớt amoniac dư từ phân "
                "nền mới, đồng thời hút bỏ các lá úa rữa ngay khi phát hiện.\n"
                "- Tuần 2 (Ngày 8 - 14): Giảm tần suất xuống còn 2 lần/tuần (mỗi lần 30-40%), bổ sung vi sinh xử lý nước "
                "sau mỗi lần thay.\n"
                "- Tuần 3 trở đi: Duy trì thay nước 30% mỗi tuần một lần. Khi hệ vi sinh nitrat hóa đã ổn định, bạn có "
                "thể thả thêm tép Red Cherry, tép Yamato hoặc ốc Nerita để dọn sạch phần tảo nâu và rêu tơ mỏng.\n\n"
                "3. Kiểm soát bộ ba Ánh sáng - CO2 - Dòng chảy:\n"
                "Hãy đặt công suất lọc tuần hoàn khoảng 6 đến 10 lần thể tích bể mỗi giờ để đảm bảo dòng nước mang CO2 "
                "và dưỡng chất đi đều tới mọi góc khuất, tránh vùng nước tù dễ sinh rêu chùm đen (BBA). Trong tuần đầu, "
                "chỉ bật đèn 5-6 giờ/ngày và tuyệt đối không bật đèn xuyên đêm. Nếu thấy rêu tóc xanh xuất hiện, đừng vội "
                "đổ thuốc diệt rêu gây sốc cây; hãy nhổ cơ học, kiểm tra lại độ ổn định của van CO2 và cắt bỏ lá già yếu "
                "để tập trung sức cho ngọn non phát triển."
            ),
        },
        {
            "slug": "huong-dan-xu-ly-cay-cay-mo-va-gan-ray-bucep",
            "title": "Hướng Dẫn Rửa Gel Cây Cấy Mô & Kỹ Thuật Gắn Ráy, Bucephalandra Chuẩn Trại",
            "category": "Kỹ thuật trồng cây",
            "thumbnail": "images/plants/ray-nana-petite.webp",
            "source_name": "Tropica Aquarium Plants",
            "source_url": "https://tropica.com/en/guide/",
            "summary": (
                "Quy trình 3 bước rửa sạch thạch dinh dưỡng trên cây cấy mô vô trùng và nguyên tắc vàng để không làm "
                "thối thân rễ khi gắn các dòng cây biểu sinh như Ráy Nana, Bucephalandra, Dương Xỉ."
            ),
            "content": (
                "Cây thủy sinh cấy mô (In-vitro) và nhóm cây biểu sinh (Epiphyte) như Ráy Nana, Bucephalandra hay Dương "
                "Xỉ là lựa chọn hàng đầu giúp người chơi tránh hoàn toàn nguy cơ lây lan ốc hại, sán hay rêu tơ từ bên "
                "ngoài vào bể. Tuy vậy, nếu thao tác cắm hoặc gắn sai kỹ thuật, cây rất dễ bị thối nhũn thân hoặc úng gốc.\n\n"
                "1. Quy trình 3 bước xử lý cốc cây cấy mô:\n"
                "- Bước 1 - Tách và xả sạch gel thạch: Lấy toàn bộ cụm cây ra khỏi cốc nhựa, dùng nước mát nhẹ nhàng "
                "rửa trôi hết phần thạch dinh dưỡng (agar) bám quanh rễ. Không để sót thạch vì khi xuống nước, lớp gel "
                "giàu đường này sẽ phân hủy nhanh, gây đục nước và sinh nấm mốc trắng quanh gốc cây.\n"
                "- Bước 2 - Chia cụm hợp lý: Dùng kéo sắc hoặc tay tách nhẹ khối cây thành 6-10 cụm nhỏ vừa tay. Chia "
                "cụm nhỏ giúp ánh sáng lọt xuống tận gốc và cây nhanh lan đều mặt nền hơn so với việc cắm cả mảng lớn.\n"
                "- Bước 3 - Giữ ẩm khi thao tác: Trong lúc chờ cắm xong toàn bộ bể, hãy đặt các cụm cây vào khay nông "
                "có ít nước sạch hoặc xịt ẩm liên tục để đầu lá non không bị khô héo.\n\n"
                "2. Nguyên tắc vàng khi trồng nhóm cây biểu sinh (Ráy, Bucep, Dương Xỉ):\n"
                "Khác với cây cắt cắm có rễ chùm ăn sâu vào đất, các dòng Ráy và Bucephalandra sở hữu phần thân bò "
                "ngang (rhizome). Quy tắc quan trọng nhất là TUYỆT ĐỐI KHÔNG vùi thân bò xuống dưới lớp phân nền hoặc sỏi. "
                "Việc chôn lấp sẽ làm nghẹt hô hấp ở thân chính, dẫn đến thối rữa toàn bộ bụi cây chỉ sau vài ngày.\n\n"
                "3. Ba cách cố định cây lên lũa và đá:\n"
                "- Buộc chỉ cotton hoặc cước mảnh: Quấn nhẹ vài vòng cố định phần thân bò áp sát vào khe lũa hoặc hốc đá "
                "nham thạch. Chỉ cotton sẽ tự phân hủy sau khi rễ cây bám chắc vào giá thể.\n"
                "- Dùng keo dán thủy sinh (gốc Cyanoacrylate dạng gel): Chấm một giọt keo thật nhỏ lên điểm tiếp xúc "
                "của rễ hoặc mặt dưới thân bò rồi ép giữ 10 giây. Tránh để keo tràn lên chồi non hoặc làm phủ kín quá "
                "nhiều bề mặt thân.\n"
                "- Nhét khe tự nhiên: Với các kẽ đá hẹp, bạn có thể khéo léo cài phần rễ vào khe mà không cần keo hay chỉ, "
                "sau 2-3 tuần rễ mới sẽ tự bện chặt vào bề mặt đá."
            ),
        },
        {
            "slug": "can-bang-anh-sang-co2-va-dinh-duong-thuy-sinh",
            "title": "Nguyên Lý Cân Bằng Ánh Sáng, CO2 Và Dinh Dưỡng Trong Bể Thủy Sinh",
            "category": "Kỹ thuật thủy sinh",
            "thumbnail": "images/rotala_hra.webp",
            "source_name": "The 2Hr Aquarist",
            "source_url": "https://www.2hraquarist.com/",
            "summary": (
                "Giải mã mối quan hệ giữa cường độ đèn LED (PAR), nồng độ CO2 hòa tan (20-30 ppm) và bộ phân nước "
                "đa lượng - vi lượng giúp cây phát triển căng khỏe mà không kích thích rêu hại."
            ),
            "content": (
                "Nhiều người chơi thủy sinh gặp tình trạng càng nâng cấp đèn đắt tiền hoặc tăng liều phân nước thì bể "
                "càng nhanh phủ rêu xanh. Nguyên nhân nằm ở việc bạn chỉ tăng một yếu tố trong khi để thiếu hụt các yếu "
                "tố còn lại. Trong sinh học thủy sinh, tốc độ phát triển của cây luôn bị giới hạn bởi yếu tố thiếu nhất "
                "(Định luật tối thiểu Liebig).\n\n"
                "1. Carbon (CO2) là nút thắt lớn nhất của cây thủy sinh:\n"
                "Khoảng 40-50% khối lượng khô của thực vật thủy sinh được cấu tạo từ carbon. Trong nước máy tự nhiên, "
                "hàm lượng CO2 hòa tan chỉ đạt khoảng 1-3 ppm. Khi bạn bật đèn LED cường độ cao, quá trình quang hợp "
                "được thúc đẩy mạnh mẽ; nếu bể không có hệ thống sủi CO2 ổn định ở mức 20-30 ppm, cây sẽ rơi vào trạng "
                "thái đói carbon, xoắn ngọn, dừng phát triển và rêu hại lập tức chiếm ưu thế.\n\n"
                "2. Lựa chọn cường độ ánh sáng (PAR) phù hợp mục tiêu:\n"
                "- Nhóm bể Low-tech (không CO2): Chỉ cần mức PAR tại đáy khoảng 20-40 µmol/m²/s, phù hợp với Ráy Nana, "
                "Tiêu Thảo, Dương Xỉ và các loại Rêu.\n"
                "- Nhóm bể High-tech (có CO2 ổn định): Cần mức PAR 45-90 µmol/m²/s để nuôi các thảm Trân Châu Cuba, Ngưu "
                "Mao Chiên và nhóm cây cắt cắm lên màu đỏ rực như Diệp Tài Hồng hay Vảy Ốc Đỏ.\n"
                "Nên ưu tiên đèn LED có dimmer điều chỉnh công suất để hạ sáng xuống 60-70% trong giai đoạn đầu mới trồng.\n\n"
                "3. Phối hợp phân nền và phân nước đa lượng - vi lượng:\n"
                "Cây thủy sinh hấp thụ dinh dưỡng qua cả bộ rễ lẫn lá. Phân nền cung cấp nguồn dinh dưỡng gốc lâu dài "
                "cho các loài rễ khỏe như Tiêu Thảo, Súng Thủy Sinh; trong khi cây cắt cắm, rêu và cây biểu sinh phụ "
                "thuộc nhiều vào phân nước chứa Đa lượng (Nitơ N, Phốt pho P, Kali K) và Vi lượng (Sắt Fe, Mangan, Magie). "
                "Thay vì châm dồn một lần mỗi tuần gây sốc nồng độ, hãy chia nhỏ liều phân nước thành 2-3 lần/tuần và "
                "thay nước 30-50% vào cuối tuần để thiết lập lại mức dinh dưỡng sạch sẽ cho chu kỳ mới."
            ),
        },
        {
            "slug": "setup-be-thuy-sinh-khong-co2-low-tech-cho-nguoi-moi",
            "title": "Cẩm Nang Setup Bể Thủy Sinh Không CO2 (Low-Tech) Bền Đẹp Cho Bàn Làm Việc",
            "category": "Kinh nghiệm dưỡng hồ",
            "thumbnail": "images/cryptocoryne_brown.webp",
            "source_name": "The 2Hr Aquarist",
            "source_url": "https://www.2hraquarist.com/",
            "summary": (
                "Cách lựa chọn phân nền giàu hữu cơ, lọc thác êm ái, đèn quang phổ vừa phải và danh sách loài cây "
                "sống khỏe không cần bình CO2 cho bể để bàn 30-45cm."
            ),
            "content": (
                "Không phải ai cũng có không gian hoặc ngân sách để lắp đặt bình khí CO2 nén, van điện từ và bộ đếm "
                "giọt phức tạp ngay từ bể đầu tiên. Một bể thủy sinh Low-tech (không sủi CO2) đặt trên bàn làm việc "
                "hoàn toàn có thể xanh mướt, ít công cắt tỉa và duy trì vẻ đẹp hàng năm nếu được thiết kế đúng ngay từ đầu.\n\n"
                "1. Tại sao phân nền tốt cực kỳ quan trọng với bể không CO2?\n"
                "Khi không bơm khí CO2 trực tiếp, cây phụ thuộc vào lượng CO2 khuếch tán từ không khí, hô hấp của cá "
                "tép và đặc biệt là quá trình phân giải hữu cơ của vi sinh vật trong lớp phân nền. Sử dụng phân nền "
                "chuyên dụng (aquasoil) thay vì sỏi trơ giúp tạo ra nguồn carbon hữu cơ tự nhiên tại vùng rễ và giữ pH "
                "nước ổn định quanh ngưỡng 6.2-6.8, giúp cây dễ hấp thu khoáng chất hơn.\n\n"
                "2. Danh sách nhóm cây chân ái cho bể Low-tech:\n"
                "- Tiền cảnh & thảm thấp: Cỏ Nhật, Tiêu Thảo Parva hoặc Trân Châu Lớn (tốc độ bò chậm hơn nhưng bền).\n"
                "- Trung cảnh & bám giá thể: Ráy Nana Petite, Tiêu Thảo Nâu Wendtii, Dương Xỉ Java, Dương Xỉ Sừng Hươu, "
                "Rêu Java và Rêu Mini Taiwan.\n"
                "- Hậu cảnh tạo phông: Rong La Hán Xanh, Hẹ Nước Xoắn (Vallisneria) hoặc Thủy Cúc.\n\n"
                "3. Quy tắc vận hành bể để bàn không bị rêu:\n"
                "Với bể Low-tech, chậm mà chắc là chìa khóa thành công. Chỉ chiếu sáng 6 giờ/ngày với cường độ dịu mắt "
                "(đủ đọc rõ màu xanh của lá, không chói gắt), hẹn giờ bằng ổ cắm tự động để duy trì nhịp sinh học cố "
                "định. Đặt bể tránh ánh nắng mặt trời chiếu trực tiếp qua cửa sổ vì nắng gắt chỉ trong 1 giờ cũng đủ "
                "gây bùng phát tảo xanh lơ. Thả mật độ cá vừa phải (ví dụ 6-8 con cá Neon hoặc 10 chú tép cảnh cho bể "
                "35-40cm) và thay 30% nước mỗi tuần để giữ môi trường trong vắt."
            ),
        },
        {
            "slug": "ky-thuat-trong-reu-thuy-sinh-va-khoi-tao-kho-dsm",
            "title": "Kỹ Thuật Gắn Rêu Thủy Sinh & Phương Pháp Khởi Tạo Khô (Dry Start Method)",
            "category": "Kỹ thuật bố cục",
            "thumbnail": "images/plants/reu-mini-taiwan.webp",
            "source_name": "Aquasabi Aquascaping Wiki",
            "source_url": "https://www.aquasabi.com/aquascaping-wiki",
            "summary": (
                "So sánh phương pháp buộc rêu truyền thống, bôi keo dán ẩm và kỹ thuật ươm khô DSM giúp rêu bám "
                "chặt vào thân lũa cổ thụ như cây rừng tự nhiên."
            ),
            "content": (
                "Rêu thủy sinh (như Rêu Mini Taiwan, Rêu Java hay Rêu Phượng Hoàng Fissidens) mang lại vẻ đẹp rêu phong "
                "cổ kính cho những khúc lũa và ghềnh đá. Tuy nhiên, nếu buộc quá dày hoặc dán sai cách, lớp rêu bên "
                "trong sẽ bị ngạt sáng, chuyển màu nâu úa rồi bong từng mảng trôi khắp bể.\n\n"
                "1. Kỹ thuật buộc và cắt tỉa rêu thành từng lớp mỏng:\n"
                "Dù dùng chỉ cotton hay cước mảnh, bạn tuyệt đối không nên gom một cục rêu dày cộp ép lên lũa. Hãy "
                "tách rêu thành từng tép mỏng phủ đều một lớp thưa lên bề mặt gỗ, sau đó quấn chỉ xoắn ốc với khoảng "
                "cách giữa các vòng khoảng 0.5-1cm. Khi rêu mọc dài ra 2-3cm, hãy dùng kéo tỉa cong cắt gọn nhẹ để ánh "
                "sáng xuyên tới phần thân rêu sát gốc, đồng thời tắt lọc trong 15 phút lúc tỉa để vớt sạch vụn rêu, "
                "tránh rêu rơi xuống bám vào các cây tiền cảnh.\n\n"
                "2. Phương pháp khởi tạo khô (Dry Start Method - DSM) cho rêu và cây thảm:\n"
                "Dry Start Method là kỹ thuật ươm ẩm cây trong bể chưa đổ đầy nước trong khoảng 3-5 tuần đầu. Lợi ích "
                "lớn nhất của DSM là cây tiếp xúc trực tiếp với nguồn CO2 dồi dào từ không khí (gấp hàng trăm lần trong "
                "nước), đồng thời không gặp bất kỳ trở ngại nào từ rêu hại dưới nước.\n\n"
                "3. Các bước thực hiện DSM chuẩn kỹ thuật:\n"
                "- Băm nhỏ rêu hoặc tách cụm cây thảm rải lên bề mặt lũa ẩm, đá nham thạch hoặc nền đã xịt ướt (chỉ "
                "đủ ẩm ở lớp đáy nền, không để nước ngập mặt đất).\n"
                "- Bọc kín miệng bể bằng màng bọc thực phẩm để giữ độ ẩm 90-95%, chừa lại một khe hở nhỏ 2-3cm ở góc "
                "để trao đổi không khí và mở hé màng bọc 15 phút mỗi ngày nhằm tránh nấm mốc.\n"
                "- Bật đèn 8-10 giờ/ngày và phun sương 1-2 lần/ngày bằng nước sạch.\n"
                "- Sau 3-4 tuần khi rễ đã đan dày và rêu bám chặt vào gỗ, nhẹ nhàng châm nước từ từ qua tờ giấy ăn "
                "hoặc túi nilon để tránh xói nền và bật sủi CO2 ngay lập tức nhằm giúp cây chuyển sang lá nước mượt mà."
            ),
        },
        {
            "slug": "bi-quyet-len-mau-do-ruc-cho-cay-cat-cam",
            "title": "Bí Quyết Giúp Cây Cắt Cắm Lên Màu Đỏ Rực Rỡ (Rotala, Diệp Tài Hồng)",
            "category": "Kỹ thuật trồng cây",
            "thumbnail": "images/plants/diep-tai-hong-sieu-do.webp",
            "source_name": "The 2Hr Aquarist",
            "source_url": "https://www.2hraquarist.com/",
            "summary": (
                "Hiểu cơ chế tạo sắc tố Anthocyanin ở nhóm cây cắt cắm lá đỏ thông qua điều chỉnh phổ sáng WRGB, "
                "giới hạn Nitrat hợp lý và cắt tỉa tạo tán dày đều."
            ),
            "content": (
                "Các dòng cây hậu cảnh màu đỏ như Vảy Ốc Đỏ (Rotala H'ra) hay Diệp Tài Hồng Siêu Đỏ luôn là điểm nhấn "
                "nổi bật giữa nền xanh thẳm của bể thủy sinh. Tuy nhiên, nhiều người mua cây đỏ rực từ trại về trồng "
                "vài tuần lại thấy ngọn non nhạt dần sang màu vàng cam hoặc xanh lục. Để kích hoạt sắc tố đỏ "
                "(Anthocyanin) bền vững, cần phối hợp đồng bộ 4 yếu tố kỹ thuật.\n\n"
                "1. Cường độ ánh sáng và phổ màu WRGB:\n"
                "Cây tạo sắc tố đỏ như một cơ chế bảo vệ lá trước ánh sáng cường độ cao. Nếu đèn quá yếu, cây buộc "
                "phải tăng sinh diệp lục màu xanh để thu gom ánh sáng thay vì giữ sắc tố đỏ. Hãy cung cấp mức sáng "
                "trung bình-cao (PAR 60-90 µmol/m²/s ở tầng ngọn) kết hợp đèn LED có dải quang phổ WRGB (tăng cường "
                "bước sóng đỏ và xanh dương) để lá vừa lên màu sâu vừa giữ được vẻ rực rỡ tự nhiên khi nhìn bằng mắt thường.\n\n"
                "2. Kiểm soát hàm lượng Nitrat (NO3) không quá cao:\n"
                "Đây là bí quyết quan trọng nhất nhưng thường bị bỏ qua. Với nhiều loài Rotala, khi nồng độ Nitrat "
                "trong cột nước quá dồi dào (trên 20-30 ppm) hoặc phân nền mới xả quá nhiều đạm, cây ưu tiên phát triển "
                "nhanh và tổng hợp nhiều diệp lục xanh. Khi duy trì NO3 ở mức vừa phải (khoảng 5-15 ppm) kết hợp đầy đủ "
                "Kali, Phốt pho, Sắt và CO2 ổn định 25-30 ppm, màu đỏ trên ngọn sẽ đậm lên rõ rệt.\n\n"
                "3. Cắt tỉa và cắm dặm để tạo bụi dày:\n"
                "Đừng ngại cắt ngang thân cây cắt cắm khi chúng vươn cao hơn một nửa chiều cao bể. Mỗi vết cắt sẽ kích "
                "thích 2 đến 3 chồi nách mới đâm lên; bạn lấy phần ngọn vừa cắt cắm xen vào khoảng trống xung quanh. "
                "Sau 2-3 chu kỳ cắt tỉa theo đường vòm, bụi cây sẽ tạo thành thảm dày đặc với hàng trăm ngọn đỏ đồng "
                "đều và gọn gàng."
            ),
        },
        {
            "slug": "bo-cuc-nature-aquarium-phan-tang-tien-trung-hau-canh",
            "title": "Thiết Kế Bố Cục Nature Aquarium: Nghệ Thuật Phân Tầng Tiền - Trung - Hậu Cảnh",
            "category": "Kỹ thuật bố cục",
            "thumbnail": "images/nature_wood_90cm.webp",
            "source_name": "Aquasabi Aquascaping Wiki",
            "source_url": "https://www.aquasabi.com/aquascaping-wiki",
            "summary": (
                "Hướng dẫn chia lớp không gian ba chiều bằng lũa gỗ và cây thủy sinh theo 3 tầng Tiền cảnh, Trung cảnh "
                "và Hậu cảnh, tạo chiều sâu tự nhiên cho mọi kích thước bể."
            ),
            "content": (
                "Phong cách Nature Aquarium hướng tới việc tái hiện một lát cắt thiên nhiên thu nhỏ như thung lũng núi "
                "đá, con suối rừng hay gốc cổ thụ dưới lòng nước. Khác với vẻ tối giản của Iwagumi, Nature Aquarium kết "
                "hợp hài hòa giữa lũa gỗ, đá và sự đa dạng về hình thái lá của nhiều loài cây thủy sinh.\n\n"
                "1. Lựa chọn hình khối bố cục (Tam giác, Chữ U hoặc Đảo giữa):\n"
                "Trước khi mua cây, hãy xác định khung xương bố cục cứng (hardscape). Bố cục chữ L hoặc tam giác lệch "
                "rất hợp với bể 45-60cm đặt góc phòng; bố cục đảo (Island) đặt cụm lũa đá ở tâm bể phù hợp với bể vuông "
                "hoặc bể nhìn nhiều mặt; còn bố cục chữ U (hai cụm cao hai bên, khoảng trống ở giữa) tạo hiệu ứng "
                "đường dẫn sâu hút mắt cho các bể dài từ 80cm trở lên.\n\n"
                "2. Nguyên tắc phân tầng thực vật theo chiều sâu:\n"
                "- Tiền cảnh (Foreground): Chiếm 1/3 phía trước bể, ưu tiên cây thấp bò nền như Trân Châu Cuba, Trân Châu "
                "Ngọc Trai hoặc Cỏ Nhật để mở rộng tầm nhìn.\n"
                "- Trung cảnh (Midground): Khu vực chuyển tiếp quanh chân lũa và khe đá, dùng các cây lá bản vừa hoặc "
                "cây bụi thấp như Ráy Nana, Bucephalandra, Tiêu Thảo Nâu, Dương Xỉ Sừng Hươu để làm mềm các góc cạnh "
                "cứng của gỗ đá.\n"
                "- Hậu cảnh (Background): Chiếm phần nền phía sau, dùng các cây cắt cắm vươn cao như Vảy Ốc Xanh, "
                "Rotala H'ra, Diệp Tài Hồng hoặc Hẹ Nước Xoắn để tạo phông nền dày và che đi ống lọc.\n\n"
                "3. Phối hợp kích thước lá để tăng ảo giác chiều sâu:\n"
                "Một mẹo nhỏ của các nghệ nhân bố cục là đặt những loài cây có kích thước lá to hơn ở phía trước hoặc "
                "điểm gần mắt nhìn, và chọn cây lá kim nhỏ mịn ở phía xa phía sau. Sự tương phản giữa lá tròn bản rộng "
                "của Ráy Nana với lá mảnh của Rong La Hán hoặc Rêu sẽ giúp chiếc bể 60cm trông rộng và sâu hơn thực tế "
                "rất nhiều."
            ),
        },
    ]

    for art_data in articles_catalog:
        Article.objects.update_or_create(
            slug=art_data["slug"],
            defaults={
                "title": art_data["title"],
                "category": art_data["category"],
                "summary": art_data["summary"],
                "thumbnail": art_data["thumbnail"],
                "content": art_data["content"],
                "source_name": art_data["source_name"],
                "source_url": art_data["source_url"],
            },
        )
    print(f"✓ Đã đồng bộ {len(articles_catalog)} bài viết Cẩm nang thủy sinh (kèm nguồn tham khảo)")

    # 7. Đánh giá mẫu & Đơn hàng mẫu
    ProductReview.objects.get_or_create(
        product=ray_nana,
        reviewer_name="Anh Hoàng Long",
        defaults={
            "rating": 5,
            "comment": "Cây nhận về rất tươi, rễ trắng khỏe mạnh, bọc ẩm cẩn thận. Rất hài lòng!",
        },
    )
    ProductReview.objects.get_or_create(
        product=ray_nana,
        reviewer_name="Bạn Minh Thư",
        defaults={
            "rating": 5,
            "comment": "Lá xanh mướt không bị dập, buộc lên lũa sau 3 ngày đã bắn rễ mới.",
        },
    )

    order_code = "HD-20261108-8888"
    if customer_user is not None and not Order.objects.filter(order_code=order_code).exists():
        demo_order = Order.objects.create(
            order_code=order_code,
            user=customer_user,
            customer_name="Nguyễn Văn Khách",
            email="khachhang@gmail.com",
            phone="0901234567",
            shipping_address="123 Nguyễn Thị Minh Khai, Phường Bến Nghé, Quận 1, TP.HCM",
            customer_note="Giao hàng giờ hành chính, gọi trước 15 phút giúp mình.",
            subtotal_amount=Decimal("165000"),
            discount_amount=Decimal("0"),
            shipping_fee=Decimal("0"),
            total_amount=Decimal("165000"),
            status="confirmed",
            tracking_note="Đơn hàng đã được kiểm duyệt sinh học và đang bọc ẩm túi khí.",
        )
        OrderItem.objects.create(
            order=demo_order,
            product=ray_nana,
            variant_name="Bụi lá nước thuần dưỡng (Cắm hồ ngay)",
            quantity=2,
            unit_price=Decimal("65000"),
        )
        OrderItem.objects.create(
            order=demo_order,
            product=vay_oc,
            variant_name="Bụi lá nước thuần dưỡng (Cắm hồ ngay)",
            quantity=1,
            unit_price=Decimal("35000"),
        )
        print("✓ Đã tạo 1 đơn hàng mẫu có sẵn (Mã: HD-20261108-8888)")

    print("--- NẠP DỮ LIỆU HOÀN TẤT THÀNH CÔNG 100%! ---")


if __name__ == "__main__":
    run_seed()

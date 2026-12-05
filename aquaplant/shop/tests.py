# -*- coding: utf-8 -*-
"""
Bộ kiểm thử tự động các chức năng cơ bản của website AquaPlant (shop/tests.py)
Bao gồm 6 TestCase chuẩn của Django:
1. TestAuth: Đăng ký & đăng nhập tài khoản khách hàng.
2. TestCatalog: Trang chủ, hiển thị danh mục và tìm kiếm cây cảnh.
3. TestProductDetail: Chi tiết cây cảnh và gửi nhận xét đánh giá.
4. TestCart: Thêm vào giỏ hàng session, tăng giảm số lượng.
5. TestCheckout: Đặt hàng thanh toán COD, trừ tồn kho an toàn.
6. TestOrderTracking: Tra cứu hành trình đơn hàng theo mã hóa đơn.
"""

import io
import re
from decimal import Decimal
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from shop.models import (
    Article,
    Category,
    Coupon,
    InventoryLot,
    LayoutPreset,
    LayoutPresetItem,
    Order,
    OrderItem,
    Product,
    ProductReview,
    ProductVariant,
    UserProfile,
)


class AquaPlantShopTest(TestCase):
    def setUp(self):
        """Khởi tạo dữ liệu mẫu trước mỗi kịch bản kiểm thử"""
        cache.clear()
        self.client = Client()
        self.category = Category.objects.create(
            name="Cây Tiền Cảnh", slug="cay-tien-canh", description="Cây trồng tiền cảnh trải thảm"
        )
        self.product = Product.objects.create(
            name="Cây Ráy Nana Thủy Sinh",
            slug="cay-ray-nana-thuy-sinh",
            scientific_name="Anubias barteri var. nana",
            category=self.category,
            regular_price=Decimal("80000"),
            sale_price=Decimal("65000"),
            stock_quantity=20,
            description="Cây thủy sinh khỏe mạnh, dễ chăm sóc.",
            is_active=True,
        )

    def test_01_user_register_and_login(self):
        """TC01: Đăng ký tài khoản mới và đăng nhập vào hệ thống"""
        reg_resp = self.client.post(
            "/dang-ky/",
            {
                "username": "student_test",
                "first_name": "Sinh Viên",
                "email": "student@example.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow=True,
        )
        self.assertEqual(reg_resp.status_code, 200)
        self.assertTrue(User.objects.filter(username="student_test").exists())

        login_resp = self.client.post(
            "/dang-nhap/",
            {
                "username": "student_test",
                "password": "Password123!",
            },
            follow=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_02_homepage_and_catalog(self):
        """TC02: Truy cập trang chủ, tìm kiếm và lọc danh mục cây cảnh"""
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Cây Ráy Nana Thủy Sinh")

        # Tìm kiếm theo từ khóa
        search_resp = self.client.get("/?q=Nana")
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, "Cây Ráy Nana Thủy Sinh")

        # Lọc theo danh mục
        cat_resp = self.client.get(f"/?category={self.category.slug}")
        self.assertEqual(cat_resp.status_code, 200)
        self.assertContains(cat_resp, "Cây Ráy Nana Thủy Sinh")

    def test_03_product_detail_and_review(self):
        """TC03: Xem trang chi tiết cây cảnh và gửi đánh giá"""
        detail_resp = self.client.get(f"/san-pham/{self.product.slug}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "65000")

        # Gửi đánh giá cho cây cảnh
        rev_resp = self.client.post(
            f"/san-pham/{self.product.slug}/",
            {
                "reviewer_name": "Khách Trải Nghiệm",
                "rating": 5,
                "comment": "Cây rất tươi và rễ khỏe mạnh!",
            },
            follow=True,
        )
        self.assertEqual(rev_resp.status_code, 200)
        self.assertEqual(ProductReview.objects.filter(product=self.product).count(), 1)

    def test_04_session_cart(self):
        """TC04: Thêm cây vào giỏ hàng session và tăng số lượng"""
        add_resp = self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 2}, follow=True)
        self.assertEqual(add_resp.status_code, 200)
        cart = self.client.session.get("cart", {})
        self.assertEqual(cart.get(str(self.product.id)), 2)

        # Chặn GET đổi trạng thái giỏ (phải trả 405), và tăng số lượng bằng POST
        get_up_resp = self.client.get(f"/update-cart/{self.product.id}/increase/")
        self.assertEqual(get_up_resp.status_code, 405)

        up_resp = self.client.post(f"/update-cart/{self.product.id}/increase/", follow=True)
        self.assertEqual(up_resp.status_code, 200)
        cart = self.client.session.get("cart", {})
        self.assertEqual(cart.get(str(self.product.id)), 3)

    def test_05_checkout_cod_and_stock_deduction(self):
        """TC05: Đặt hàng thanh toán COD và trừ tồn kho tự động"""
        # Thêm 2 cây vào giỏ
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 2}, follow=True)

        # Thực hiện thanh toán
        order_resp = self.client.post(
            "/checkout/",
            {
                "customer_name": "Nguyễn Văn Khách",
                "phone": "0908889999",
                "email": "khach@example.com",
                "shipping_address": "227 Nguyễn Văn Cừ, Quận 5, TP.HCM",
                "customer_note": "Giao cây vào buổi sáng.",
            },
            follow=True,
        )
        self.assertEqual(order_resp.status_code, 200)

        # Kiểm tra đơn hàng được tạo trong CSDL
        order = Order.objects.filter(phone="0908889999").first()
        self.assertIsNotNone(order)
        self.assertEqual(order.total_amount, Decimal("130000"))  # 65000 x 2

        # Kiểm tra số lượng tồn kho bị trừ: 20 - 2 = 18
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 18)

    def test_06_order_tracking(self):
        """TC06: Tra cứu đơn hàng phân quyền nghiêm ngặt — chỉ Admin/Staff và người đặt đơn được xem"""
        owner = User.objects.create_user(username="order_owner_06", password="Password123!")
        order = Order.objects.create(
            order_code="HD-TEST-1234",
            user=owner,
            customer_name="Trần Thử Nghiệm",
            phone="0911222333",
            email="test@example.com",
            shipping_address="Hồ Chí Minh",
            total_amount=Decimal("65000"),
            status="confirmed",
        )
        OrderItem.objects.create(order=order, product=self.product, unit_price=Decimal("65000"), quantity=1)

        # 1. Khách vãng lai dùng link trực tiếp / nhập mã đơn -> KHÔNG được xem thông tin đơn của người khác
        track_resp = self.client.get("/tra-cuu-don-hang/?keyword=HD-TEST-1234")
        self.assertEqual(track_resp.status_code, 200)
        self.assertEqual(track_resp.context["found_orders"], [])
        self.assertNotContains(track_resp, order.masked_customer_name)
        self.assertNotContains(track_resp, order.masked_phone)
        self.assertNotContains(track_resp, "65000₫")
        self.assertContains(track_resp, "Không tìm thấy đơn hàng thuộc quyền truy cập của bạn")

        # 2. Khách vãng lai gõ số điện thoại -> Bị chặn
        guest_phone_resp = self.client.get("/tra-cuu-don-hang/?keyword=0911222333")
        self.assertEqual(guest_phone_resp.status_code, 200)
        self.assertEqual(guest_phone_resp.context["found_orders"], [])
        self.assertContains(guest_phone_resp, "Để bảo vệ quyền riêng tư")

        # 3. Tài khoản người thường khác truy cập thẳng bằng link mã đơn hoặc SĐT -> KHÔNG được xem
        other_user = User.objects.create_user(username="other_user_06", password="Password123!")
        self.client.force_login(other_user)
        spy_code_resp = self.client.get("/tra-cuu-don-hang/?keyword=HD-TEST-1234")
        self.assertEqual(spy_code_resp.status_code, 200)
        self.assertEqual(spy_code_resp.context["found_orders"], [])
        self.assertNotContains(spy_code_resp, "Trần Thử Nghiệm")
        self.assertNotContains(spy_code_resp, order.masked_customer_name)
        self.assertNotContains(spy_code_resp, "65000₫")
        self.assertContains(spy_code_resp, "Không tìm thấy đơn hàng thuộc tài khoản của bạn")

        spy_alias_resp = self.client.get("/tra-cuu-don/?keyword=HD-TEST-1234")
        self.assertEqual(spy_alias_resp.status_code, 200)
        self.assertEqual(spy_alias_resp.context["found_orders"], [])

        spy_phone_resp = self.client.get("/tra-cuu-don-hang/?keyword=0911222333")
        self.assertEqual(spy_phone_resp.status_code, 200)
        self.assertEqual(spy_phone_resp.context["found_orders"], [])
        self.assertNotContains(spy_phone_resp, "số điện thoại khác")
        self.assertContains(spy_phone_resp, "Không tìm thấy đơn hàng thuộc tài khoản của bạn")

        # 4. Chính chủ đơn hàng đăng nhập -> Xem được đầy đủ đơn của mình
        self.client.force_login(owner)
        owner_resp = self.client.get("/tra-cuu-don-hang/?keyword=HD-TEST-1234")
        self.assertEqual(owner_resp.status_code, 200)
        self.assertEqual(len(owner_resp.context["found_orders"]), 1)
        self.assertContains(owner_resp, "Trần Thử Nghiệm")
        self.assertContains(owner_resp, "0911222333")

        # 5. Admin & Staff -> Có quyền xem đơn bất kỳ theo mã đơn hoặc SĐT
        admin_user = User.objects.create_superuser(username="admin_06", email="adm06@test.vn", password="Password123!")
        self.client.force_login(admin_user)
        admin_resp = self.client.get("/tra-cuu-don-hang/?keyword=HD-TEST-1234")
        self.assertEqual(admin_resp.status_code, 200)
        self.assertEqual(len(admin_resp.context["found_orders"]), 1)
        self.assertContains(admin_resp, "Trần Thử Nghiệm")

        staff_user = User.objects.create_user(username="staff_06", password="Password123!")
        UserProfile.objects.create(user=staff_user, role="staff")
        self.client.force_login(staff_user)
        staff_phone_resp = self.client.get("/tra-cuu-don-hang/?keyword=0911222333")
        self.assertEqual(staff_phone_resp.status_code, 200)
        self.assertEqual(len(staff_phone_resp.context["found_orders"]), 1)
        self.assertContains(staff_phone_resp, "HD-TEST-1234")

        # 6. Khách đặt đơn không đăng nhập chỉ xem được đơn vừa đặt trong đúng phiên trình duyệt đó
        guest_client = Client()
        guest_client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 1})
        chk_resp = guest_client.post(
            "/checkout/",
            {
                "customer_name": "Khách Vãng Lai 06",
                "phone": "0933444555",
                "email": "guest06@example.com",
                "shipping_address": "227 Nguyễn Văn Cừ, Quận 5",
            },
        )
        self.assertEqual(chk_resp.status_code, 200)
        guest_order = Order.objects.get(email="guest06@example.com")

        same_session_resp = guest_client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}")
        self.assertEqual(same_session_resp.status_code, 200)
        self.assertEqual(len(same_session_resp.context["found_orders"]), 1)
        self.assertContains(same_session_resp, "Khách Vãng Lai 06")

        stranger_client = Client()
        stranger_resp = stranger_client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}")
        self.assertEqual(stranger_resp.status_code, 200)
        self.assertEqual(stranger_resp.context["found_orders"], [])
        self.assertNotContains(stranger_resp, "Khách Vãng Lai 06")

        stranger_client.force_login(other_user)
        other_acc_resp = stranger_client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}")
        self.assertEqual(other_acc_resp.status_code, 200)
        self.assertEqual(other_acc_resp.context["found_orders"], [])

    def test_07_forgot_password(self):
        """TC07: Khôi phục mật khẩu 2 bước qua token email, chống liệt kê & chặn tài khoản Admin/Staff"""
        User.objects.create_user(username="user_reset_test", email="reset@example.com", password="OldPassword123!")
        User.objects.create_user(
            username="staff_reset_blocked", email="staff@aquaplant.vn", password="StaffPassword123!", is_staff=True
        )

        # 1. Truy cập trang quên mật khẩu (GET) — không còn gợi ý email/tài khoản demo
        resp = self.client.get("/quen-mat-khau/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Khôi Phục Mật Khẩu")
        self.assertNotContains(resp, "khachhang@gmail.com")

        # 2. Email sai vẫn trả thông báo chung, không gửi email
        mail.outbox.clear()
        fail_resp = self.client.post(
            "/quen-mat-khau/",
            {
                "username": "user_reset_test",
                "email": "wrong_email@example.com",
            },
        )
        self.assertEqual(fail_resp.status_code, 200)
        self.assertContains(fail_resp, "Nếu thông tin tài khoản và email trùng khớp")
        self.assertEqual(len(mail.outbox), 0)

        # 3. Tài khoản Staff/Admin bị chặn đặt lại tự động
        staff_resp = self.client.post(
            "/quen-mat-khau/",
            {
                "username": "staff_reset_blocked",
                "email": "staff@aquaplant.vn",
            },
        )
        self.assertEqual(staff_resp.status_code, 200)
        self.assertContains(staff_resp, "Nếu thông tin tài khoản và email trùng khớp")
        self.assertEqual(len(mail.outbox), 0)

        # 4. Gửi đúng thông tin khách hàng -> sinh token email
        success_resp = self.client.post(
            "/quen-mat-khau/",
            {
                "username": "user_reset_test",
                "email": "reset@example.com",
            },
        )
        self.assertEqual(success_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"(/quen-mat-khau/xac-nhan/[^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        reset_path = match.group(1)

        # 5. Mở liên kết token, thử mật khẩu yếu -> từ chối; đặt mật khẩu mạnh -> thành công & vô hiệu token
        confirm_get = self.client.get(reset_path)
        self.assertEqual(confirm_get.status_code, 200)
        self.assertContains(confirm_get, "Xác Nhận Đổi Mật Khẩu")

        weak_post = self.client.post(
            reset_path,
            {
                "new_password": "123",
                "confirm_new_password": "123",
            },
        )
        self.assertEqual(weak_post.status_code, 200)

        ok_post = self.client.post(
            reset_path,
            {
                "new_password": "NewStrongPassword123!",
                "confirm_new_password": "NewStrongPassword123!",
            },
            follow=True,
        )
        self.assertEqual(ok_post.status_code, 200)
        self.assertTrue(self.client.login(username="user_reset_test", password="NewStrongPassword123!"))

        # Token chỉ dùng 1 lần
        self.client.logout()
        reuse_resp = self.client.get(reset_path)
        self.assertContains(reuse_resp, "Liên kết không hợp lệ hoặc đã hết hạn")

    def test_08_plant_assistant_and_quantity_calculator(self):
        """TC08: Trợ lý chọn cây theo hồ & Công cụ tính số cốc theo diện tích (kèm chặn input âm)"""
        resp = self.client.get("/tro-ly-chon-cay/?co2=no&light=low&care=easy&submit=1")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Cây Ráy Nana Thủy Sinh")

        # Tính số cốc hợp lệ: 40 x 25 = 1000 cm2 / 100 = 10 cốc -> 650,000đ
        calc_resp = self.client.post(
            "/tinh-so-luong-cay/",
            {
                "product_id": self.product.id,
                "length": 40,
                "width": 25,
            },
        )
        self.assertEqual(calc_resp.status_code, 200)
        self.assertContains(calc_resp, "10 cốc")
        self.assertContains(calc_resp, "650000")

        # Chặn kích thước âm
        bad_calc = self.client.post(
            "/tinh-so-luong-cay/",
            {
                "product_id": self.product.id,
                "length": -10,
                "width": 20,
            },
        )
        self.assertEqual(bad_calc.status_code, 200)
        self.assertContains(bad_calc, "phải lớn hơn 0")

    def test_09_layout_presets_and_combo_cart(self):
        """TC09: Xem Combo Bố Cục Hồ Mẫu và thêm nhiều cây vào giỏ hàng"""
        preset = LayoutPreset.objects.create(
            name="Set Iwagumi Test 60cm",
            tank_size="60x40x40cm",
            style="Iwagumi",
            description="Bố cục thử nghiệm",
            total_price=Decimal("130000"),
            plant_list_text="2x Ráy Nana",
        )
        LayoutPresetItem.objects.create(preset=preset, product=self.product, quantity=2, layer_role="Trung cảnh")

        page = self.client.get("/bo-cuc-mau/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Set Iwagumi Test 60cm")

        combo_resp = self.client.post(
            "/bo-cuc-mau/add-combo/",
            {
                "selected_products": [str(self.product.id)],
                f"qty_{self.product.id}": "3",
            },
            follow=True,
        )
        self.assertEqual(combo_resp.status_code, 200)
        self.assertEqual(self.client.session.get("cart", {}).get(str(self.product.id)), 3)

    def test_10_variants_coupon_and_fifo_checkout(self):
        """TC10: Biến thể quy cách, mã giảm giá AQUA2026 & khấu trừ kho FIFO bỏ qua lô cách ly"""
        variant = ProductVariant.objects.create(
            product=self.product,
            name="Cốc Invitro Test",
            sku_code="TEST-INV",
            price=Decimal("100000"),
            stock=10,
            is_active=True,
        )
        quarantined_lot = InventoryLot.objects.create(
            lot_code="LOT-BAD-01",
            product=self.product,
            quantity_received=15,
            quantity_available=15,
            status="quarantined",
            note="Úng rễ cách ly",
        )
        healthy_lot = InventoryLot.objects.create(
            lot_code="LOT-GOOD-01",
            product=self.product,
            quantity_received=10,
            quantity_available=10,
            status="healthy_submerged",
        )
        Coupon.objects.create(
            code="AQUA2026",
            discount_type="percent",
            discount_value=Decimal("10"),
            min_order_value=Decimal("100000"),
            is_active=True,
        )

        # Thêm 2 phần biến thể (2 x 100,000 = 200,000)
        self.client.post(
            f"/add-to-cart/{self.product.id}/",
            {
                "variant_id": variant.id,
                "quantity": 2,
            },
            follow=True,
        )
        self.assertEqual(self.client.session.get("cart", {}).get(f"{self.product.id}:{variant.id}"), 2)

        # Áp mã AQUA2026 (giảm 10% = 20,000 -> còn 180,000)
        coupon_resp = self.client.post("/apply-coupon/", {"coupon_code": "AQUA2026"}, follow=True)
        self.assertEqual(coupon_resp.status_code, 200)
        self.assertEqual(self.client.session.get("applied_coupon_code"), "AQUA2026")

        # Thanh toán
        chk_resp = self.client.post(
            "/checkout/",
            {
                "customer_name": "Khách FIFO",
                "phone": "0912345678",
                "email": "fifo@example.com",
                "shipping_address": "227 Nguyễn Văn Cừ, Q5",
                "customer_note": "Bọc ẩm kỹ",
            },
            follow=True,
        )
        self.assertEqual(chk_resp.status_code, 200)

        order = Order.objects.filter(email="fifo@example.com").first()
        self.assertIsNotNone(order)
        self.assertEqual(order.subtotal_amount, Decimal("200000"))
        self.assertEqual(order.discount_amount, Decimal("20000"))
        self.assertEqual(order.total_amount, Decimal("180000"))

        variant.refresh_from_db()
        healthy_lot.refresh_from_db()
        quarantined_lot.refresh_from_db()
        self.assertEqual(variant.stock, 8)
        self.assertEqual(healthy_lot.quantity_available, 8)
        self.assertEqual(quarantined_lot.quantity_available, 15)  # Lô cách ly không bị đụng tới

    def test_11_articles_faq_and_policies(self):
        """TC11: Cẩm nang thủy sinh (kèm nguồn), gỡ bỏ FAQ và 4 trang chính sách"""
        art = Article.objects.create(
            title="Kỹ Thuật Trồng Ráy",
            slug="ky-thuat-trong-ray",
            category="Kỹ thuật",
            summary="Tóm tắt trồng ráy",
            content="Chi tiết kỹ thuật trồng ráy.",
            source_name="Tropica Aquarium Plants",
            source_url="https://tropica.com/en/guide/",
        )

        Article.objects.create(
            title="Kỹ Thuật Trồng Bucep",
            slug="ky-thuat-trong-bucep",
            category="Kỹ thuật",
            summary="Tóm tắt trồng bucep",
            content="Chi tiết kỹ thuật trồng bucep.",
        )
        list_resp = self.client.get("/cam-nang/")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.context["categories"]), 1)
        detail_resp = self.client.get(f"/cam-nang/{art.slug}/")
        self.assertContains(detail_resp, "Kỹ Thuật Trồng Ráy")
        self.assertContains(detail_resp, "Tropica Aquarium Plants")
        self.assertContains(detail_resp, "https://tropica.com/en/guide/")
        self.assertEqual(self.client.get("/hoi-dap-faq/").status_code, 404)
        self.assertEqual(self.client.get("/faq/").status_code, 404)
        self.assertEqual(self.client.get("/hoi-dap/").status_code, 404)
        self.assertEqual(self.client.get("/chinh-sach/chinh-sach-bao-hiem-dap-nat-1-doi-1/").status_code, 200)

    def test_12_account_dropdown_rbac_and_staff_dashboard(self):
        """TC12: Tách biệt tuyệt đối web khách hàng khỏi cổng Admin & bảo vệ Staff/Admin Dashboard"""
        normal_user = User.objects.create_user(username="normal_u", password="Password123!")
        UserProfile.objects.create(user=normal_user, role="customer")

        admin_user = User.objects.create_superuser(username="admin_u", email="a@test.vn", password="Password123!")
        UserProfile.objects.create(user=admin_user, role="admin")

        # 1. Tài khoản thường: thấy dropdown tài khoản, KHÔNG thấy link Admin / Staff Dashboard
        self.client.force_login(normal_user)
        home_normal = self.client.get("/")
        self.assertContains(home_normal, 'id="account-dropdown-menu"')
        self.assertNotContains(home_normal, 'href="/admin/"')
        self.assertNotContains(home_normal, "/staff/dashboard/")
        self.assertNotContains(home_normal, "/admin/dashboard/")

        # Tài khoản thường vào /staff/dashboard/ hoặc /admin/dashboard/ phải bị chặn
        dash_denied = self.client.get("/staff/dashboard/")
        self.assertEqual(dash_denied.status_code, 302)
        self.assertEqual(self.client.get("/admin/dashboard/").status_code, 302)

        # 2. Tài khoản Admin trên storefront khách: tuyệt đối KHÔNG hiện dropdown hay liên kết Admin
        self.client.force_login(admin_user)
        home_admin = self.client.get("/")
        self.assertNotContains(home_admin, 'id="account-dropdown-menu"')
        self.assertNotContains(home_admin, "/staff/dashboard/")
        self.assertNotContains(home_admin, 'href="/admin/"')

        # Admin truy cập được cổng Admin Dashboard (/admin/, /admin/dashboard/, /staff/dashboard/ & Print Slip)
        order = Order.objects.create(
            order_code="HD-SLIP-01",
            customer_name="Khách In Phiếu",
            email="slip@test.vn",
            phone="0900111222",
            shipping_address="HCM",
            total_amount=Decimal("65000"),
        )
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/staff/dashboard/").status_code, 200)
        self.assertEqual(self.client.get(f"/staff/order/{order.id}/print-slip/").status_code, 200)

    def test_13_profile_update_my_orders_and_change_password(self):
        """TC13: Cập nhật hồ sơ, đổi mật khẩu và lọc đơn hàng của tôi"""
        u = User.objects.create_user(username="profile_u", email="p@test.vn", password="OldPassword123!")
        Order.objects.create(
            order_code="HD-MY-01",
            user=u,
            customer_name="Chủ Đơn",
            email="p@test.vn",
            phone="0909000111",
            shipping_address="Q5, HCM",
            total_amount=Decimal("65000"),
            status="completed",
        )
        self.client.force_login(u)

        prof_resp = self.client.post(
            "/tai-khoan/",
            {
                "full_name": "Nguyễn Minh",
                "email": "p@test.vn",
                "phone": "0909888777",
                "address": "10 Lý Thường Kiệt, Q10",
            },
            follow=True,
        )
        self.assertEqual(prof_resp.status_code, 200)
        self.assertEqual(u.profile.phone, "0909888777")

        my_orders_resp = self.client.get("/don-hang-cua-toi/?status=completed")
        self.assertContains(my_orders_resp, "HD-MY-01")

        pwd_resp = self.client.post(
            "/tai-khoan/doi-mat-khau/",
            {
                "old_password": "OldPassword123!",
                "new_password": "NewPassword456!",
                "confirm_password": "NewPassword456!",
            },
            follow=True,
        )
        self.assertEqual(pwd_resp.status_code, 200)
        self.assertTrue(self.client.login(username="profile_u", password="NewPassword456!"))

    def test_14_security_hardening_checks(self):
        """TC14: Chống Open Redirect, ép GET->POST CSRF, chặn ảnh giả mạo, mật khẩu yếu, oversell và CSPRNG"""
        from shop.security import validate_image_file

        User.objects.create_user(username="sec_user", password="Password123!")

        # 1. Chặn Open Redirect ra tên miền ngoài
        login_resp = self.client.post(
            "/dang-nhap/?next=https://evil.example/phish",
            {
                "username": "sec_user",
                "password": "Password123!",
            },
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertEqual(login_resp["Location"], "/")

        # 2. Mọi endpoint làm thay đổi trạng thái phải chặn GET (405 Method Not Allowed)
        for path in [
            f"/add-to-cart/{self.product.id}/",
            f"/update-cart/{self.product.id}/increase/",
            f"/remove-from-cart/{self.product.id}/",
            "/remove-coupon/",
            f"/san-pham/{self.product.slug}/danh-gia/",
            "/bo-cuc-mau/add-combo/",
            "/staff/order/1/update-status/",
        ]:
            self.assertEqual(self.client.get(path).status_code, 405, f"GET {path} phải trả 405")

        # 2b. Chặn đọc tệp không phải ảnh từ /media/
        self.assertEqual(self.client.get("/media/config/settings.py").status_code, 404)

        # 3. Chặn số lượng âm khi thêm vào giỏ (ép thành tối thiểu 1)
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": -99}, follow=True)
        self.assertEqual(self.client.session.get("cart", {}).get(str(self.product.id)), 1)

        # 4. Chặn đặt hàng vượt tồn kho thực tế sau lock
        self.product.stock_quantity = 0
        self.product.save(update_fields=["stock_quantity"])
        oversell_resp = self.client.post(
            "/checkout/",
            {
                "customer_name": "Oversell Tester",
                "phone": "0901112223",
                "email": "oversell@example.com",
                "shipping_address": "TP.HCM",
            },
        )
        self.assertEqual(oversell_resp.status_code, 302)
        self.assertEqual(Order.objects.filter(phone="0901112223").count(), 0)

        # 5. Kiểm tra định dạng mã đơn CSPRNG HD-YYYYMMDD-XXXXXXXX (8 ký tự hex)
        self.product.stock_quantity = 5
        self.product.save(update_fields=["stock_quantity"])
        ok_checkout = self.client.post(
            "/checkout/",
            {
                "customer_name": "CSPRNG Tester",
                "phone": "0901112224",
                "email": "csprng@example.com",
                "shipping_address": "TP.HCM",
            },
        )
        self.assertEqual(ok_checkout.status_code, 200)
        created_order = Order.objects.get(phone="0901112224")
        self.assertRegex(created_order.order_code, r"^HD-\d{8}-[0-9A-F]{8}$")

        # 6. Chặn upload tệp giả mạo ảnh (.jpg chứa script)
        fake_img = SimpleUploadedFile("evil.jpg", b"<script>alert(1)</script>", content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image_file(fake_img)

        # 7. Chặn đăng ký mật khẩu yếu / toàn số (đăng xuất trước khi truy cập trang đăng ký)
        self.client.logout()
        weak_reg = self.client.post(
            "/dang-ky/",
            {
                "username": "weak_pw_user",
                "first_name": "Weak Pw",
                "email": "weak@example.com",
                "password": "12345678",
                "confirm_password": "12345678",
            },
        )
        self.assertEqual(weak_reg.status_code, 200)
        self.assertFalse(User.objects.filter(username="weak_pw_user").exists())

    def test_15_security_rate_limiting_and_headers(self):
        """TC15: Kiểm tra Security Headers, chống vét cạn (429) và ẩn Phone Enumeration"""
        User.objects.create_user(username="rl_user", email="rl@example.com", password="StrongPassword123!")

        # 1. Security Headers trên phản hồi
        home_resp = self.client.get("/")
        self.assertIn("Content-Security-Policy", home_resp)
        self.assertIn("object-src 'none'", home_resp["Content-Security-Policy"])
        self.assertEqual(home_resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(home_resp["X-Frame-Options"], "DENY")
        self.assertEqual(home_resp["Referrer-Policy"], "strict-origin-when-cross-origin")

        # 2. Chặn vét cạn đăng nhập (5 lần sai -> lần 6 trả HTTP 429)
        for _ in range(5):
            r = self.client.post("/dang-nhap/", {"username": "rl_user", "password": "WrongPassword!"})
            self.assertEqual(r.status_code, 200)
        blocked_login = self.client.post("/dang-nhap/", {"username": "rl_user", "password": "WrongPassword!"})
        self.assertEqual(blocked_login.status_code, 429)

        # 3. Chặn dò trạng thái tồn tại SĐT người khác (neutral message) & Rate limit tra cứu
        cache.clear()
        owner = User.objects.create_user(username="track_owner", password="Password123!")
        spy = User.objects.create_user(username="track_spy", password="Password123!")
        Order.objects.create(
            order_code="HD-20261120-AAAABBBB",
            user=owner,
            customer_name="Chủ Đơn",
            phone="0988777666",
            email="o@test.vn",
            shipping_address="Q1",
            total_amount=Decimal("65000"),
        )
        self.client.force_login(spy)
        spy_resp = self.client.get("/tra-cuu-don-hang/?keyword=0988777666")
        self.assertEqual(spy_resp.status_code, 200)
        self.assertNotContains(spy_resp, "số điện thoại khác")
        self.assertContains(spy_resp, "Không tìm thấy đơn hàng thuộc tài khoản của bạn")

        for _ in range(19):
            self.assertEqual(self.client.get("/tra-cuu-don-hang/?keyword=0988777666").status_code, 200)
        self.assertEqual(self.client.get("/tra-cuu-don-hang/?keyword=0988777666").status_code, 429)

    def test_16_ai_desk_assistant_and_quota_caps(self):
        """TC16: Trợ lý AI quét góc bàn (3.8-flash -> fallback 3.5-flash-lite) & phối cảnh Nano Banana 2.1"""
        import base64
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.test import override_settings
        from PIL import Image
        from shop.models import AIUsageLog

        def make_valid_jpeg_file(name="desk.jpg"):
            buf = io.BytesIO()
            Image.new("RGB", (160, 120), color=(110, 155, 125)).save(buf, format="JPEG")
            return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

        # 1. Trang trợ lý có cả 2 tab AI và Bộ lọc cổ điển, mục cây đề xuất nằm TRÊN nút dựng phối cảnh
        page_resp = self.client.get("/tro-ly-chon-cay/")
        self.assertEqual(page_resp.status_code, 200)
        self.assertContains(page_resp, "Quét Góc Bàn Bằng AI")
        self.assertContains(page_resp, "Lọc Theo Thông Số Hồ")
        page_html = page_resp.content.decode("utf-8")
        self.assertIn('id="btn-render-mode-plants"', page_html)
        self.assertIn('id="btn-render-mode-preset"', page_html)
        self.assertLess(page_html.index('id="ai-products-list"'), page_html.index("Dựng Ảnh Phối Cảnh Bể Lên Bàn"))

        # 2. GET vào 2 endpoint POST phải trả 405
        self.assertEqual(self.client.get("/tro-ly-chon-cay/ai-scan/").status_code, 405)
        self.assertEqual(self.client.get("/tro-ly-chon-cay/ai-render-preview/").status_code, 405)

        # 3. Thiếu GEMINI_API_KEY -> trả 503 JSON sạch sẽ
        with override_settings(GEMINI_API_KEY=""):
            no_key_resp = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": make_valid_jpeg_file()})
            self.assertEqual(no_key_resp.status_code, 503)
            self.assertEqual(no_key_resp.json()["code"], "NOT_CONFIGURED")

        # 4. Chặn file giả mạo trước khi gọi Gemini API
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            bad_img = SimpleUploadedFile("evil.jpg", b"<script>alert(1)</script>", content_type="image/jpeg")
            bad_resp = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": bad_img})
            self.assertEqual(bad_resp.status_code, 400)
            mock_client_cls.assert_not_called()

        mock_scan_payload = {
            "space_summary": "Bàn gỗ rộng rãi gần cửa sổ ánh sáng tán xạ nhẹ.",
            "lighting_assessment": "Ánh sáng gián tiếp tốt, chỉ cần đèn LED thủy sinh công suất vừa.",
            "detected_style": "Tối giản hiện đại",
            "estimated_free_width_cm": "Khoảng 40 cm",
            "recommended_tank": {
                "size_cm": "35x22x26 cm",
                "shape": "Chữ nhật siêu trong rimless",
                "volume_liters": "20 Lít",
                "style_name": "Nature đá lũa kết hợp Ráy",
                "placement_reason": "Vừa khít góc phải mặt bàn, không che màn hình.",
            },
            "placement_box": [280, 520, 760, 910],
            "placement_tips": ["Lót thảm cao su chống trượt dưới đáy bể", "Đặt gần ổ cắm điện có công tắc riêng"],
            "suggested_co2": "no",
            "suggested_light": "low",
            "recommended_plants": [
                {"product_id": self.product.id, "layer_role": "Trung cảnh", "reason": "Sống khỏe không cần bình CO2"},
                {"product_id": 999999, "layer_role": "Ảo giác", "reason": "ID không tồn tại sẽ bị loại"},
            ],
            "recommended_preset_id": None,
            "render_scene_prompt": (
                "35cm rimless planted aquarium tank with Anubias nana on dark aquasoil " "and driftwood"
            ),
        }

        # 5. Quét bàn thành công với gemini-3.8-flash (thinking_level='low', resolution='medium', timeout) & lọc
        # bỏ ID ảo
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.return_value = SimpleNamespace(
                output_text=json.dumps(mock_scan_payload, ensure_ascii=False)
            )

            scan_resp = self.client.post(
                "/tro-ly-chon-cay/ai-scan/",
                {
                    "desk_image": make_valid_jpeg_file(),
                    "desk_width_cm": "40",
                    "user_note": "Bàn văn phòng ít nắng",
                },
            )
            self.assertEqual(scan_resp.status_code, 200)
            scan_data = scan_resp.json()
            self.assertTrue(scan_data["success"])
            self.assertEqual(scan_data["model_used"], "gemini-4-hydrogen")
            self.assertEqual([p["id"] for p in scan_data["recommended_products"]], [self.product.id])
            self.assertEqual(scan_data["analysis"]["placement_box"], [280, 520, 760, 910])

            call_kwargs = mock_client.interactions.create.call_args.kwargs
            self.assertEqual(call_kwargs["generation_config"], {"thinking_level": "low", "max_output_tokens": 1400})
            self.assertEqual(call_kwargs["input"][1]["resolution"], "high")
            self.assertGreater(call_kwargs["timeout"], 0)

            token = scan_data["render_context_token"]
            self.assertTrue(token)
            self.assertEqual(AIUsageLog.objects.filter(action_type="scan", status="success").count(), 1)

        # 6. Fallback sang gemini-3.8-flash khi gemini-4-hydrogen gặp lỗi
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.side_effect = [
                RuntimeError("Primary model temporary error"),
                SimpleNamespace(output_text=json.dumps(mock_scan_payload, ensure_ascii=False)),
            ]
            fb_resp = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": make_valid_jpeg_file("desk2.jpg")})
            self.assertEqual(fb_resp.status_code, 200)
            self.assertEqual(fb_resp.json()["model_used"], "gemini-3.8-flash")
            fb_kwargs = mock_client.interactions.create.call_args_list[1].kwargs
            self.assertEqual(fb_kwargs["generation_config"], {"thinking_level": "low", "max_output_tokens": 1400})

        # 7. Vẽ phối cảnh Nano Banana 2.1: chặn khách vãng lai (401), cho phép user đăng nhập & khóa trần
        with override_settings(GEMINI_API_KEY="test-key-only"):
            anon_render = self.client.post("/tro-ly-chon-cay/ai-render-preview/", {"render_context_token": token})
            self.assertEqual(anon_render.status_code, 401)
            self.assertTrue(anon_render.json()["login_required"])

        render_user = User.objects.create_user(username="ai_render_user", password="Password123!")
        self.client.force_login(render_user)

        # Quét lại dưới session đã đăng nhập để lấy token hợp lệ thuộc session này
        cache.clear()
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.return_value = SimpleNamespace(
                output_text=json.dumps(mock_scan_payload, ensure_ascii=False)
            )
            user_scan = self.client.post(
                "/tro-ly-chon-cay/ai-scan/", {"desk_image": make_valid_jpeg_file("user_desk.jpg")}
            )
            self.assertEqual(user_scan.status_code, 200)
            user_token = user_scan.json()["render_context_token"]

        fake_rendered_b64 = base64.b64encode(make_valid_jpeg_file("rendered.jpg").read()).decode("utf-8")
        with (
            override_settings(
                GEMINI_API_KEY="test-key-only",
                AGNES_API_KEY="",
                AI_IMAGE_PROVIDER="auto",
                AI_RENDER_PER_USER_DAILY=1,
                AI_RENDER_MONTHLY_CAP=1,
            ),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.return_value = SimpleNamespace(
                output_image=SimpleNamespace(data=fake_rendered_b64, mime_type="image/jpeg")
            )

            render_ok = self.client.post(
                "/tro-ly-chon-cay/ai-render-preview/",
                {
                    "render_context_token": user_token,
                    "custom_placement_box": "[180, 300, 620, 720]",
                },
            )
            self.assertEqual(render_ok.status_code, 200)
            self.assertTrue(render_ok.json()["image_data_url"].startswith("data:image/jpeg;base64,"))
            self.assertEqual(AIUsageLog.objects.filter(action_type="render", status="success").count(), 1)

            # Kiểm tra hậu kiểm khung quét theo hình học mặt bàn & prompt ghép không sinh lót đen
            from shop.ai_assistant import _build_tank_edit_prompt, sanitize_placement_box

            clamped = sanitize_placement_box(
                [500, 620, 560, 740],
                tabletop_box=[510, 150, 575, 820],
                zone="center",
                tank_size_cm="45 x 28 x 30 cm",
            )
            self.assertGreaterEqual(clamped[2], 510)
            self.assertLessEqual(clamped[2], 575)
            self.assertLess(clamped[0], 510)
            self.assertGreaterEqual(clamped[3] - clamped[1], 200)

            prompt_text = _build_tank_edit_prompt(
                tank_info={"size_cm": "45x28x30 cm", "style_name": "Nature Lũa"},
                plant_names=["Ráy Nana"],
                placement_box=clamped,
                has_tank_template=True,
                lighting_assessment="Phòng gỗ đèn vàng ấm áp, ánh sáng cửa sổ bên trái.",
            )
            self.assertNotIn("matte black", prompt_text.lower())
            self.assertNotIn("leveling mat", prompt_text.lower())
            self.assertNotIn("bright daylight room", prompt_text.lower())
            self.assertIn("NO black mat", prompt_text)
            self.assertIn("Phòng gỗ đèn vàng ấm áp", prompt_text)

            # Lần thứ 2 trong ngày phải bị chặn (429) bảo vệ credit $10/tháng
            render_capped = self.client.post(
                "/tro-ly-chon-cay/ai-render-preview/", {"render_context_token": user_token}
            )
            self.assertEqual(render_capped.status_code, 429)

    def test_17_agnes_free_image_compositing_and_fallback(self):
        """TC17: Ghép đa ảnh Agnes AI (ảnh bàn + ảnh mẫu bể thật CSDL) & fallback 2.1-flash"""
        import base64
        import json
        import tempfile
        from decimal import Decimal
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.test import override_settings
        from PIL import Image
        from shop.ai_assistant import get_active_image_provider_and_model, render_tank_preview_with_agnes
        from shop.models import AIUsageLog, LayoutPreset

        def make_jpeg_bytes(color=(90, 140, 110)):
            buf = io.BytesIO()
            Image.new("RGB", (200, 150), color=color).save(buf, format="JPEG")
            return buf.getvalue()

        # 1. Auto ưu tiên Agnes miễn phí khi có AGNES_API_KEY
        with override_settings(GEMINI_API_KEY="gk", AGNES_API_KEY="ak", AI_IMAGE_PROVIDER="auto"):
            provider, model = get_active_image_provider_and_model()
            self.assertEqual((provider, model), ("agnes", "agnes-image-2.5-flash"))

        desk_bytes = make_jpeg_bytes((90, 140, 110))
        tank_bytes = make_jpeg_bytes((40, 110, 160))
        fake_b64 = base64.b64encode(desk_bytes).decode("utf-8")

        # 2. Quét bàn + Ghép đa ảnh thật từ LayoutPreset qua endpoint
        agnes_user = User.objects.create_user(username="agnes_tester", password="Password123!")
        self.client.force_login(agnes_user)

        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            preset = LayoutPreset.objects.create(
                name="Bể Nano Cube Test (30cm)",
                tank_size="Hồ 30 x 30 x 30 cm",
                tank_width_cm=35,
                recommended_space="nano",
                style="Minimalist Nano",
                co2_required="no",
                light_level="low",
                description="Mẫu thử nghiệm CSDL.",
                total_price=Decimal("240000"),
                plant_list_text="- 2 Chậu Ráy Nana",
                image=SimpleUploadedFile("tank_tpl.jpg", tank_bytes, content_type="image/jpeg"),
                license_name="CC0 1.0 Public Domain",
                source_attribution="Tdwittt (Wikimedia Commons)",
                source_url="https://commons.wikimedia.org/wiki/File:Planted_Nano_Aquarium.JPG",
            )

            mock_scan_payload = {
                "space_summary": "Bàn học gỗ gọn gàng.",
                "lighting_assessment": "Ánh sáng phòng vừa phải.",
                "detected_style": "Tối giản",
                "estimated_free_width_cm": "Khoảng 35 cm",
                "recommended_tank": {
                    "size_cm": "30x20x25 cm",
                    "shape": "Cube siêu trong",
                    "volume_liters": "15 Lít",
                    "style_name": "Ráy & đá nhỏ",
                    "placement_reason": "Vừa góc phải bàn.",
                },
                "placement_box": [300, 500, 750, 900],
                "placement_tips": ["Lót thảm cao su"],
                "suggested_co2": "no",
                "suggested_light": "low",
                "recommended_plants": [
                    {"product_id": self.product.id, "layer_role": "Trung cảnh", "reason": "Dễ sống"},
                ],
                "recommended_preset_id": preset.id,
                "alternative_preset_ids": [preset.id],
                "render_scene_prompt": "30cm rimless nano planted tank",
            }

            with (
                override_settings(GEMINI_API_KEY="gk", AGNES_API_KEY="ak"),
                patch("shop.ai_assistant.genai.Client") as mock_genai,
            ):
                mock_genai.return_value.interactions.create.return_value = SimpleNamespace(
                    output_text=json.dumps(mock_scan_payload, ensure_ascii=False)
                )
                scan_resp = self.client.post(
                    "/tro-ly-chon-cay/ai-scan/",
                    {
                        "desk_image": SimpleUploadedFile("desk.jpg", desk_bytes, content_type="image/jpeg"),
                    },
                )
                self.assertEqual(scan_resp.status_code, 200)
                scan_json = scan_resp.json()
                ctx_token = scan_json["render_context_token"]
                self.assertTrue(any(p["id"] == preset.id for p in scan_json["candidate_presets"]))
                self.assertEqual(scan_json["candidate_presets"][0]["license_name"], "CC0 1.0 Public Domain")

            with (
                override_settings(GEMINI_API_KEY="gk", AGNES_API_KEY="ak", AI_IMAGE_PROVIDER="auto"),
                patch("shop.ai_assistant.requests.post") as mock_post,
            ):
                mock_post.return_value = SimpleNamespace(
                    status_code=200,
                    json=lambda: {"data": [{"b64_json": f"data:image/jpeg;base64,{fake_b64}"}]},
                    text="OK",
                )
                render_resp = self.client.post(
                    "/tro-ly-chon-cay/ai-render-preview/",
                    {
                        "render_context_token": ctx_token,
                        "preset_id": preset.id,
                        "placement_position": "center",
                        "tank_scale": "compact",
                    },
                )
                self.assertEqual(render_resp.status_code, 200)
                res_json = render_resp.json()
                self.assertEqual(res_json["model_used"], "agnes-image-2.5-flash")
                self.assertTrue(res_json["multi_image_composite"])
                self.assertEqual(res_json["used_preset"]["id"], preset.id)
                self.assertTrue(res_json["image_data_url"].startswith("data:image/jpeg;base64,"))

                sent_payload = mock_post.call_args.kwargs["json"]
                self.assertEqual(sent_payload["extra_body"]["response_format"], "b64_json")
                self.assertEqual(len(sent_payload["extra_body"]["image"]), 2)
                self.assertTrue(
                    all(img.startswith("data:image/jpeg;base64,") for img in sent_payload["extra_body"]["image"])
                )
                self.assertIn("Hồ 30 x 30 x 30 cm", sent_payload["prompt"])
                self.assertIn("centered symmetrically on the clear flat tabletop surface", sent_payload["prompt"])
                self.assertIn("35% to 45%", sent_payload["prompt"])
                self.assertIn("ADA-style frameless ultra-clear low-iron glass aquarium", sent_payload["prompt"])
                self.assertNotIn("[ymin=", sent_payload["prompt"])
                self.assertTrue(
                    AIUsageLog.objects.filter(
                        action_type="render", model_used="agnes-image-2.5-flash", status="success"
                    ).exists()
                )

                # 2b. Chế độ dựng bể theo danh sách cây tự chọn (không dùng ảnh preset combo)
                cache.clear()
                cache.set(
                    f"ai_desk_ctx:{ctx_token}",
                    {
                        "user_id": agnes_user.id,
                        "session_key": self.client.session.session_key,
                        "image_bytes": desk_bytes,
                        "recommended_tank": mock_scan_payload["recommended_tank"],
                        "placement_box": [300, 500, 750, 900],
                        "lighting_assessment": "Ánh sáng phòng vừa phải.",
                        "plant_names": [self.product.name],
                        "plant_specs": [
                            {
                                "id": self.product.id,
                                "name": self.product.name,
                                "scientific_name": self.product.scientific_name,
                                "layer_role": "Trung cảnh",
                            }
                        ],
                        "render_scene_prompt": "",
                        "default_preset_id": preset.id,
                    },
                    timeout=900,
                )
                custom_resp = self.client.post(
                    "/tro-ly-chon-cay/ai-render-preview/",
                    {
                        "render_context_token": ctx_token,
                        "render_mode": "custom_plants",
                        "selected_plant_ids": f"[{self.product.id}]",
                    },
                )
                self.assertEqual(custom_resp.status_code, 200)
                custom_json = custom_resp.json()
                self.assertEqual(custom_json["render_mode"], "custom_plants")
                self.assertFalse(custom_json["multi_image_composite"])
                self.assertIsNone(custom_json["used_preset"])
                custom_payload = mock_post.call_args.kwargs["json"]
                self.assertEqual(len(custom_payload["extra_body"]["image"]), 1)
                self.assertIn(self.product.name, custom_payload["prompt"])
                self.assertIn("Trung cảnh", custom_payload["prompt"])

        # 3. Fallback sang agnes-image-2.1-flash (kèm hỗ trợ trả về URL HTTPS)
        with (
            override_settings(AGNES_API_KEY="ak"),
            patch("shop.ai_assistant.requests.post") as mock_post,
            patch("shop.ai_assistant.requests.get") as mock_get,
        ):
            mock_post.side_effect = [
                SimpleNamespace(status_code=503, text="Busy"),
                SimpleNamespace(
                    status_code=200, json=lambda: {"data": [{"url": "https://cdn.agnes-ai.com/out.png"}]}, text="OK"
                ),
            ]
            mock_get.return_value = SimpleNamespace(
                status_code=200,
                headers={"Content-Type": "image/png"},
                content=desk_bytes,
            )
            out_b64, out_mime, used_model = render_tank_preview_with_agnes(
                desk_image_bytes=desk_bytes,
                tank_info=mock_scan_payload["recommended_tank"],
                plant_names=["Ráy Nana"],
                placement_box=[300, 500, 750, 900],
            )
            self.assertEqual(used_model, "agnes-image-2.1-flash")
            self.assertEqual(out_mime, "image/png")
            self.assertEqual(out_b64, fake_b64)

    def test_18_p0_cache_xff_email_hijack_and_seed_security(self):
        """TC18 (P0): INF-01 DatabaseCache, SEC-01 XFF, SEC-02 Email Pre-Hijack, SEC-03 chặn seed yếu"""
        import os
        from unittest.mock import patch
        from django.conf import settings
        from django.core.cache.backends.db import BaseDatabaseCache
        from django.core.cache import caches
        from django.test import RequestFactory, override_settings
        from shop.security import check_rate_limit, get_client_ip, record_rate_limit_hit
        import seed_data

        # 1. INF-01: Cache mặc định dùng DatabaseCache (không còn LocMemCache cô lập theo worker)
        self.assertIsInstance(caches["default"], BaseDatabaseCache)
        self.assertNotIn("LocMemCache", settings.CACHES["default"]["BACKEND"])
        cache.set("inf01_bin_test", {"blob": b"\x89PNG\r\n\x1a\n", "n": 1}, timeout=60)
        self.assertEqual(cache.get("inf01_bin_test")["blob"], b"\x89PNG\r\n\x1a\n")
        for _ in range(3):
            record_rate_limit_hit("inf01_rl", "203.0.113.10", 600)
        self.assertTrue(check_rate_limit("inf01_rl", "203.0.113.10", limit=3))

        # 2. SEC-01: Chống giả mạo X-Forwarded-For & CF-Connecting-IP
        rf = RequestFactory()
        req_xff = rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.50")
        self.assertEqual(get_client_ip(req_xff), "203.0.113.50")

        req_xff_hop = rf.get("/", REMOTE_ADDR="10.0.0.5", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.50, 100.64.1.2")
        self.assertEqual(get_client_ip(req_xff_hop), "203.0.113.50")

        req_direct = rf.get("/", REMOTE_ADDR="198.51.100.77", HTTP_X_FORWARDED_FOR="1.2.3.4")
        self.assertEqual(get_client_ip(req_direct), "198.51.100.77")

        with override_settings(TRUST_CF_CONNECTING_IP=False):
            req_cf_spoof = rf.get(
                "/", REMOTE_ADDR="127.0.0.1", HTTP_CF_CONNECTING_IP="9.9.9.9", HTTP_X_FORWARDED_FOR="198.51.100.11"
            )
            self.assertEqual(get_client_ip(req_cf_spoof), "198.51.100.11")

        with override_settings(TRUST_CF_CONNECTING_IP=True):
            req_cf_ok = rf.get(
                "/", REMOTE_ADDR="127.0.0.1", HTTP_CF_CONNECTING_IP="198.51.100.88", HTTP_X_FORWARDED_FOR="1.2.3.4"
            )
            self.assertEqual(get_client_ip(req_cf_ok), "198.51.100.88")

        # Giả mạo IP bên trái XFF liên tục vẫn bị chặn 429 tại /dang-nhap/
        User.objects.create_user(username="xff_victim", password="StrongPassword123!")
        for idx in range(5):
            r = self.client.post(
                "/dang-nhap/",
                {"username": "xff_victim", "password": "WrongPassword!"},
                REMOTE_ADDR="127.0.0.1",
                HTTP_X_FORWARDED_FOR=f"9.9.9.{idx + 1}, 203.0.113.99",
            )
            self.assertEqual(r.status_code, 200)
        blocked_xff = self.client.post(
            "/dang-nhap/",
            {"username": "xff_victim", "password": "WrongPassword!"},
            REMOTE_ADDR="127.0.0.1",
            HTTP_X_FORWARDED_FOR="9.9.9.200, 203.0.113.99",
        )
        self.assertEqual(blocked_xff.status_code, 429)

        # 3. SEC-02: Email duy nhất (case-insensitive) & chặn Email Pre-Hijack IDOR khi tra cứu đơn
        User.objects.create_user(username="existing_email_u", email="UniqueOwner@Example.com", password="Password123!")
        dup_email_resp = self.client.post(
            "/dang-ky/",
            {
                "username": "another_user_99",
                "first_name": "Tester",
                "email": "uniqueowner@example.com",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        self.assertEqual(dup_email_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="another_user_99").exists())

        guest_order = Order.objects.create(
            order_code="HD-20261121-PREHIJAK",
            user=None,
            customer_name="Nạn Nhân Đơn Khách",
            phone="0912999888",
            email="guest.victim@example.com",
            shipping_address="99 Lê Lợi, Quận 1, TP.HCM",
            total_amount=Decimal("65000"),
        )
        # Kẻ xấu đăng ký bằng email của đơn khách (chưa xác thực email)
        prehijack_resp = self.client.post(
            "/dang-ky/",
            {
                "username": "prehijack_attacker",
                "first_name": "Attacker",
                "email": "guest.victim@example.com",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
            follow=True,
        )
        self.assertEqual(prehijack_resp.status_code, 200)
        track_unverified = self.client.get("/tra-cuu-don-hang/?keyword=HD-20261121-PREHIJAK")
        self.assertEqual(track_unverified.status_code, 200)
        self.assertEqual(track_unverified.context["found_orders"], [])
        self.assertNotContains(track_unverified, "0912999888")
        self.assertNotContains(track_unverified, "99 Lê Lợi")
        self.assertNotContains(track_unverified, guest_order.masked_phone)

        # Chỉ khi email_verified=True (và đơn chưa gắn user khác) mới mở khóa chi tiết
        attacker_profile = User.objects.get(username="prehijack_attacker").profile
        attacker_profile.email_verified = True
        attacker_profile.save(update_fields=["email_verified"])
        track_verified = self.client.get("/tra-cuu-don-hang/?keyword=HD-20261121-PREHIJAK")
        self.assertContains(track_verified, "0912999888")
        self.assertContains(track_verified, "99 Lê Lợi")

        # 4. SEC-03: Chặn seed tài khoản admin/nhanvien/khachhang với mật khẩu yếu trên Render
        with patch.dict(os.environ, {"RENDER": "true"}, clear=False):
            os.environ.pop("ADMIN_PASSWORD", None)
            os.environ.pop("STAFF_PASSWORD", None)
            os.environ.pop("DEMO_CUSTOMER_PASSWORD", None)
            adm, stf, cust = seed_data.sync_seed_users(is_render=True)
            self.assertIsNone(adm)
            self.assertIsNone(stf)
            self.assertIsNone(cust)
            self.assertFalse(User.objects.filter(username="admin").exists())
            self.assertFalse(User.objects.filter(username="nhanvien").exists())

        with patch.dict(
            os.environ,
            {
                "RENDER": "true",
                "ADMIN_PASSWORD": "admin123",
                "STAFF_PASSWORD": "StrongStaffPassword!2026",
            },
            clear=False,
        ):
            adm2, stf2, _ = seed_data.sync_seed_users(is_render=True)
            self.assertIsNone(adm2)
            self.assertIsNotNone(stf2)
            self.assertTrue(stf2.check_password("StrongStaffPassword!2026"))

    def test_19_p0_ai_quota_atomic_reservation_and_token_across_login(self):
        """TC19 (P0): INF-03 khóa nguyên tử slot pending + nhả slot khi fail & BIZ-04 giữ token quét AI qua login()"""
        import base64
        import json
        from datetime import timedelta
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.test import override_settings
        from django.utils import timezone
        from PIL import Image
        from shop.ai_assistant import finalize_ai_usage_log, reserve_ai_action_slot
        from shop.models import AIUsageLog

        def make_jpeg_file(name="desk.jpg"):
            buf = io.BytesIO()
            Image.new("RGB", (160, 120), color=(95, 145, 115)).save(buf, format="JPEG")
            return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

        mock_scan_payload = {
            "space_summary": "Bàn gỗ gọn gàng.",
            "lighting_assessment": "Ánh sáng tán xạ nhẹ.",
            "detected_style": "Tối giản",
            "estimated_free_width_cm": "Khoảng 40 cm",
            "recommended_tank": {
                "size_cm": "35x22x26 cm",
                "shape": "Rimless",
                "volume_liters": "20 Lít",
                "style_name": "Nature Ráy Nana",
                "placement_reason": "Vừa khít góc phải mặt bàn.",
            },
            "placement_box": [280, 520, 760, 910],
            "placement_tips": ["Lót thảm cao su"],
            "suggested_co2": "no",
            "suggested_light": "low",
            "recommended_plants": [
                {"product_id": self.product.id, "layer_role": "Trung cảnh", "reason": "Dễ sống"},
            ],
            "recommended_preset_id": None,
            "render_scene_prompt": "35cm rimless planted tank",
        }

        # 1. BIZ-04: Khách vãng lai quét bàn -> nhận token -> 401 khi chưa đăng nhập -> đăng nhập (xoay
        # session_key) -> Render thành công
        User.objects.create_user(username="biz04_user", email="biz04@example.com", password="StrongPassword123!")
        with override_settings(GEMINI_API_KEY="gk"), patch("shop.ai_assistant.genai.Client") as mock_genai:
            mock_genai.return_value.interactions.create.return_value = SimpleNamespace(
                output_text=json.dumps(mock_scan_payload, ensure_ascii=False)
            )
            scan_resp = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": make_jpeg_file()})
            self.assertEqual(scan_resp.status_code, 200)
            anon_token = scan_resp.json()["render_context_token"]
            self.assertTrue(anon_token)

        old_session_key = self.client.session.session_key
        anon_render_resp = self.client.post("/tro-ly-chon-cay/ai-render-preview/", {"render_context_token": anon_token})
        self.assertEqual(anon_render_resp.status_code, 401)
        self.assertTrue(anon_render_resp.json()["login_required"])

        # Đăng nhập thực tế qua /dang-nhap/ (kích hoạt login() xoay session_key)
        login_resp = self.client.post(
            "/dang-nhap/",
            {
                "username": "biz04_user",
                "password": "StrongPassword123!",
            },
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertNotEqual(self.client.session.session_key, old_session_key)

        fake_b64 = base64.b64encode(make_jpeg_file("out.jpg").read()).decode("utf-8")
        with (
            override_settings(
                GEMINI_API_KEY="gk",
                AGNES_API_KEY="",
                AI_IMAGE_PROVIDER="auto",
                AI_RENDER_PER_USER_DAILY=2,
            ),
            patch("shop.ai_assistant.genai.Client") as mock_genai,
        ):
            mock_genai.return_value.interactions.create.return_value = SimpleNamespace(
                output_image=SimpleNamespace(data=fake_b64, mime_type="image/jpeg")
            )
            render_after_login = self.client.post(
                "/tro-ly-chon-cay/ai-render-preview/",
                {"render_context_token": anon_token},
            )
            self.assertEqual(render_after_login.status_code, 200)
            self.assertTrue(render_after_login.json()["image_data_url"].startswith("data:image/jpeg;base64,"))

        # Tài khoản khác không thể dùng lại token đã gắn với biz04_user
        other_client = Client()
        other_user = User.objects.create_user(
            username="biz04_other", email="other04@example.com", password="StrongPassword123!"
        )
        other_client.force_login(other_user)
        with override_settings(GEMINI_API_KEY="gk", AGNES_API_KEY=""):
            hijack_render = other_client.post(
                "/tro-ly-chon-cay/ai-render-preview/",
                {"render_context_token": anon_token},
            )
            self.assertEqual(hijack_render.status_code, 400)

        # 2. INF-03: Giữ chỗ nguyên tử (pending) chặn vượt trần trước khi API xong, và nhả slot khi API fail
        quota_user = User.objects.create_user(
            username="inf03_user", email="inf03@example.com", password="StrongPassword123!"
        )
        with override_settings(AI_RENDER_PER_USER_DAILY=1, AI_RENDER_DAILY_CAP=10, AI_RENDER_MONTHLY_CAP=50):
            ok1, _, _, slot1 = reserve_ai_action_slot("render", user=quota_user, ip_hash="h1", model_used="m1")
            self.assertTrue(ok1)
            self.assertEqual(slot1.status, "pending")

            # Yêu cầu thứ 2 khi slot1 còn đang pending phải bị chặn ngay!
            ok2, _, _, slot2 = reserve_ai_action_slot("render", user=quota_user, ip_hash="h1", model_used="m1")
            self.assertFalse(ok2)
            self.assertIsNone(slot2)

            # Nếu API ngoài lỗi -> đánh dấu failed -> slot được giải phóng cho lần thử lại
            finalize_ai_usage_log(slot1, "failed")
            ok3, _, _, slot3 = reserve_ai_action_slot("render", user=quota_user, ip_hash="h1", model_used="m1")
            self.assertTrue(ok3)
            self.assertIsNotNone(slot3)

            # Pending quá 5 phút (worker crash) không khóa vĩnh viễn user
            AIUsageLog.objects.filter(pk=slot3.pk).update(created_at=timezone.now() - timedelta(minutes=10))
            ok4, _, _, slot4 = reserve_ai_action_slot("render", user=quota_user, ip_hash="h1", model_used="m1")
            self.assertTrue(ok4)
            self.assertIsNotNone(slot4)

    def test_20_p1_inventory_cancel_restore_and_coupon_limits(self):
        """TC20 (P1): BIZ-02 hoàn kho & chặn chuyển ngược, BIZ-03 FIFO/hết hạn/top_plants, SEC-05 Coupon"""
        from datetime import timedelta
        from django.utils import timezone
        import seed_data

        # 1. BIZ-03 & BIZ-01: Kiểm chứng seed_data đồng bộ tồn biến thể = stock_quantity = lô sạch & giá 10
        # preset khớp item
        seed_data.run_seed()
        for prod in Product.objects.all():
            variant_sum = sum(v.stock for v in prod.variants.filter(is_active=True))
            healthy_sum = sum(
                lot.quantity_available
                for lot in prod.inventory_lots.filter(status__in=["healthy_submerged", "healthy_emerged"])
            )
            self.assertEqual(variant_sum, prod.stock_quantity, f"Lệch tổng tồn biến thể cho {prod.slug}")
            self.assertEqual(healthy_sum, prod.stock_quantity, f"Lệch tổng lô sạch cho {prod.slug}")

        for preset in LayoutPreset.objects.prefetch_related("preset_items__product"):
            items_sum = sum(item.subtotal for item in preset.preset_items.all())
            self.assertEqual(preset.total_price, items_sum, f"Lệch total_price trên preset {preset.name}")
            self.assertEqual(preset.calculated_total_price, items_sum)

        # 2. BIZ-03: Kiểm tra InventoryLot hết hạn & thiếu lô sạch chặn checkout
        p = Product.objects.create(
            name="Cây Test FIFO P1",
            slug="cay-test-fifo-p1",
            category=self.category,
            regular_price=Decimal("100000"),
            stock_quantity=20,
            is_active=True,
        )
        var = ProductVariant.objects.create(
            product=p,
            name="Cốc chuẩn",
            price=Decimal("100000"),
            stock=20,
            is_active=True,
        )
        expired_lot = InventoryLot.objects.create(
            lot_code="LOT-EXPIRED-P1",
            product=p,
            quantity_received=10,
            quantity_available=10,
            expiry_date=timezone.localdate() - timedelta(days=1),
            status="healthy_submerged",
        )
        valid_lot = InventoryLot.objects.create(
            lot_code="LOT-VALID-P1",
            product=p,
            quantity_received=5,
            quantity_available=5,
            expiry_date=timezone.localdate() + timedelta(days=30),
            status="healthy_submerged",
        )

        # Đặt 6 phần trong khi lô hợp lệ còn hạn chỉ có 5 -> phải chặn checkout
        self.client.post(f"/add-to-cart/{p.id}/", {"variant_id": var.id, "quantity": 6})
        blocked_chk = self.client.post(
            "/checkout/",
            {
                "customer_name": "Khách Thiếu Lô",
                "phone": "0901111222",
                "email": "lotcheck@example.com",
                "shipping_address": "Q5, HCM",
            },
        )
        self.assertEqual(blocked_chk.status_code, 302)
        self.assertEqual(Order.objects.filter(email="lotcheck@example.com").count(), 0)

        # Giảm xuống còn 4 phần + áp dụng Coupon giới hạn max_uses=1, per_user_limit=1 -> thành công
        self.client.post(f"/update-cart/{p.id}/decrease/")
        self.client.post(f"/update-cart/{p.id}/decrease/")
        limited_coupon = Coupon.objects.create(
            code="LIMIT1P1",
            discount_type="fixed",
            discount_value=Decimal("20000"),
            min_order_value=Decimal("100000"),
            max_uses=1,
            per_user_limit=1,
            is_active=True,
        )
        apply_ok = self.client.post("/apply-coupon/", {"coupon_code": "LIMIT1P1"})
        self.assertEqual(apply_ok.status_code, 302)
        self.assertEqual(self.client.session.get("applied_coupon_code"), "LIMIT1P1")

        user1 = User.objects.create_user(username="p1_buyer1", email="b1@example.com", password="StrongPassword123!")
        self.client.force_login(user1)
        ok_chk = self.client.post(
            "/checkout/",
            {
                "customer_name": "Người Mua 1",
                "phone": "0902222333",
                "email": "b1@example.com",
                "shipping_address": "Q1, HCM",
            },
        )
        self.assertEqual(ok_chk.status_code, 200)
        order = Order.objects.get(email="b1@example.com")

        p.refresh_from_db()
        var.refresh_from_db()
        valid_lot.refresh_from_db()
        expired_lot.refresh_from_db()
        limited_coupon.refresh_from_db()
        self.assertEqual(p.stock_quantity, 16)
        self.assertEqual(var.stock, 16)
        self.assertEqual(valid_lot.quantity_available, 1)
        self.assertEqual(expired_lot.quantity_available, 10)  # Lô hết hạn không bị trừ
        self.assertEqual(limited_coupon.used_count, 1)

        # SEC-05: User thứ 2 áp dụng LIMIT1P1 (đã hết max_uses=1) phải bị từ chối (AJAX trả 400)
        c2 = Client()
        user2 = User.objects.create_user(username="p1_buyer2", email="b2@example.com", password="StrongPassword123!")
        c2.force_login(user2)
        c2.post(f"/add-to-cart/{p.id}/", {"quantity": 2})
        rej_coupon = c2.post(
            "/apply-coupon/",
            {"coupon_code": "LIMIT1P1"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(rej_coupon.status_code, 400)

        # SEC-05: Coupon hẹn lịch tương lai chưa tới valid_from bị từ chối
        Coupon.objects.create(
            code="FUTURE2026",
            discount_type="percent",
            discount_value=Decimal("15"),
            valid_from=timezone.localdate() + timedelta(days=2),
            is_active=True,
        )
        fut_resp = c2.post("/apply-coupon/", {"coupon_code": "FUTURE2026"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(fut_resp.status_code, 400)

        # 3. BIZ-02 & BIZ-03: Staff hủy đơn -> hoàn tồn kho + hoàn lượt coupon + chặn chuyển ngược + loại khỏi
        # top_plants
        staff_u = User.objects.create_user(username="p1_staff", password="StrongPassword123!", is_staff=False)
        UserProfile.objects.create(user=staff_u, role="staff")
        staff_client = Client()
        staff_client.force_login(staff_u)

        cancel_resp = staff_client.post(f"/staff/order/{order.id}/update-status/", {"status": "cancelled"}, follow=True)
        self.assertEqual(cancel_resp.status_code, 200)
        order.refresh_from_db()
        p.refresh_from_db()
        var.refresh_from_db()
        valid_lot.refresh_from_db()
        limited_coupon.refresh_from_db()
        self.assertEqual(order.status, "cancelled")
        self.assertEqual(p.stock_quantity, 20)
        self.assertEqual(var.stock, 20)
        self.assertEqual(valid_lot.quantity_available, 5)
        self.assertEqual(limited_coupon.used_count, 0)

        # Chặn chuyển ngược từ cancelled sang confirmed
        reopen_resp = staff_client.post(f"/staff/order/{order.id}/update-status/", {"status": "confirmed"}, follow=True)
        self.assertEqual(reopen_resp.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, "cancelled")

        # Staff dashboard không tính đơn hủy vào top_plants
        dash_resp = staff_client.get("/staff/dashboard/")
        self.assertEqual(dash_resp.status_code, 200)
        top_plants = list(dash_resp.context["top_plants"])
        for tp in top_plants:
            if tp.id == p.id:
                self.assertFalse(getattr(tp, "total_sold", 0) and tp.total_sold > 0)

        # Admin action mark_as_cancelled & chặn chuyển ngược qua OrderAdmin
        admin_u = User.objects.create_superuser(
            username="p1_admin", email="p1adm@example.com", password="StrongPassword123!"
        )
        admin_client = Client()
        admin_client.force_login(admin_u)
        self.client.post(f"/add-to-cart/{p.id}/", {"quantity": 2})
        self.client.post(
            "/checkout/",
            {
                "customer_name": "Khách Admin Cancel",
                "phone": "0903333444",
                "email": "adm_cancel@example.com",
                "shipping_address": "Q3, HCM",
            },
        )
        ord2 = Order.objects.get(email="adm_cancel@example.com")
        p.refresh_from_db()
        self.assertEqual(p.stock_quantity, 18)

        admin_cancel = admin_client.post(
            "/admin/shop/order/",
            {
                "action": "mark_as_cancelled",
                "_selected_action": [str(ord2.id)],
            },
            follow=True,
        )
        self.assertEqual(admin_cancel.status_code, 200)
        ord2.refresh_from_db()
        p.refresh_from_db()
        self.assertEqual(ord2.status, "cancelled")
        self.assertEqual(p.stock_quantity, 20)

        admin_reopen = admin_client.post(
            "/admin/shop/order/",
            {
                "action": "mark_as_confirmed",
                "_selected_action": [str(ord2.id)],
            },
            follow=True,
        )
        self.assertEqual(admin_reopen.status_code, 200)
        ord2.refresh_from_db()
        self.assertEqual(ord2.status, "cancelled")

    def test_21_p1_cart_edge_cases_quantity_presets_and_mobile_ui(self):
        """TC21 (P1): BIZ-05 inf/nan, BIZ-06 giỏ/biến thể/coupon/sort giá KM, UI-02/UI-03 Mobile UX"""
        # 1. BIZ-05: Chặn inf, -inf, nan, vượt trần 1000cm (không 500 OverflowError)
        for bad_val in ("inf", "-inf", "nan", "1e308", "1500"):
            resp = self.client.post(
                "/tinh-so-luong-cay/",
                {
                    "product_id": self.product.id,
                    "length": bad_val,
                    "width": "40",
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIsNone(resp.context["result"])

        # 2. BIZ-06: Biến thể tắt không fallback về sản phẩm cha; sản phẩm tắt bị xóa khỏi session & badge về 0
        inactive_var = ProductVariant.objects.create(
            product=self.product,
            name="Biến thể ẩn",
            price=Decimal("120000"),
            stock=5,
            is_active=False,
        )
        add_bad_var = self.client.post(
            f"/add-to-cart/{self.product.id}/",
            {
                "variant_id": inactive_var.id,
                "quantity": 1,
            },
            follow=True,
        )
        self.assertEqual(add_bad_var.status_code, 200)
        self.assertEqual(self.client.session.get("cart", {}), {})

        # Cộng dồn prod_id + prod_id:var_id không được vượt quá product.stock_quantity (20)
        active_var = ProductVariant.objects.create(
            product=self.product,
            name="Cốc Invitro",
            price=Decimal("90000"),
            stock=15,
            is_active=True,
        )
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 15})
        self.client.post(f"/add-to-cart/{self.product.id}/", {"variant_id": active_var.id, "quantity": 10})
        cart = self.client.session.get("cart", {})
        self.assertEqual(cart.get(str(self.product.id)), 15)
        self.assertEqual(cart.get(f"{self.product.id}:{active_var.id}"), 5)

        # Tăng thêm qua update-cart phải bị chặn vì tổng đã chạm 20
        self.client.post(f"/update-cart/{self.product.id}:{active_var.id}/increase/")
        self.assertEqual(self.client.session.get("cart", {}).get(f"{self.product.id}:{active_var.id}"), 5)

        # Khi active_var bị tắt (is_active=False), vào giỏ hàng phải xóa key biến thể thay vì rơi về giá gốc
        active_var.is_active = False
        active_var.save(update_fields=["is_active"])
        cart_page = self.client.get("/cart/")
        self.assertEqual(cart_page.status_code, 200)
        self.assertNotIn(f"{self.product.id}:{active_var.id}", self.client.session.get("cart", {}))

        # Khi sản phẩm bị tắt (is_active=False), giỏ & badge tự về 0
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])
        cart_after_deact = self.client.get("/cart/")
        self.assertEqual(cart_after_deact.context["cart_count"], 0)
        self.assertEqual(self.client.session.get("cart", {}), {})

        # Bật lại sản phẩm & kiểm tra coupon tự gỡ khỏi session khi giỏ giảm xuống dưới min_order_value
        self.product.is_active = True
        self.product.save(update_fields=["is_active"])
        Coupon.objects.create(
            code="MIN150K",
            discount_type="fixed",
            discount_value=Decimal("20000"),
            min_order_value=Decimal("150000"),
            is_active=True,
        )
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 3})  # 3 * 65k = 195k
        self.client.post("/apply-coupon/", {"coupon_code": "MIN150K"})
        self.assertEqual(self.client.session.get("applied_coupon_code"), "MIN150K")

        # Giảm xuống 2 cây (130k < 150k) -> vào /cart/ tự gỡ applied_coupon_id
        self.client.post(f"/update-cart/{self.product.id}/decrease/")
        self.client.get("/cart/")
        self.assertIsNone(self.client.session.get("applied_coupon_id"))
        self.assertIsNone(self.client.session.get("applied_coupon_code"))

        # 3. BIZ-06: home_view sắp xếp theo current_price (sale_price), không theo regular_price
        p_high_reg_low_sale = Product.objects.create(
            name="Cây KM Sâu",
            slug="cay-km-sau",
            category=self.category,
            regular_price=Decimal("200000"),
            sale_price=Decimal("40000"),
            stock_quantity=10,
            is_active=True,
        )
        sorted_asc = self.client.get("/?sort=price_asc")
        ordered_ids = [p.id for p in sorted_asc.context["products"]]
        self.assertEqual(ordered_ids[0], p_high_reg_low_sale.id)

        # 4. UI-02 & UI-03: Kiểm tra cấu trúc Mobile UX & Tap Target trên HTML trang chủ
        self.assertContains(sorted_asc, 'id="mobile-filter-toggle"')
        self.assertContains(sorted_asc, 'id="home-sidebar-filters"')
        self.assertContains(sorted_asc, 'id="subnav-scroll-hint"')
        self.assertContains(sorted_asc, "min-h-[44px]")

    def test_22_p2_csp_static_tailwind_webp_and_seo_a11y(self):
        """Kiểm thử Phase P2: Tailwind tĩnh, CSP không 'unsafe-inline', ảnh WebP, SEO & WCAG AA."""
        from django.conf import settings as dj_settings
        from pathlib import Path

        base_dir = Path(dj_settings.BASE_DIR)
        self.assertTrue((base_dir / "static" / "css" / "tailwind.css").is_file())
        self.assertTrue((base_dir / "static" / "js" / "app.js").is_file())
        self.assertTrue((base_dir / "static" / "js" / "plant_assistant.js").is_file())

        css_text = (base_dir / "static" / "css" / "tailwind.css").read_text(encoding="utf-8")
        self.assertIn("aspect-video", css_text)
        self.assertIn("backdrop-blur-sm", css_text)

        # Mọi ảnh sản phẩm & tank WebP đều tồn tại và gọn (< 250 KB/ảnh)
        webp_files = list((base_dir / "static" / "images").rglob("*.webp")) + list((base_dir / "media").rglob("*.webp"))
        self.assertGreaterEqual(len(webp_files), 5)
        for wf in webp_files:
            self.assertLess(wf.stat().st_size, 250 * 1024, msg=f"Ảnh WebP quá lớn: {wf}")

        # Kiểm tra Product default fallback dùng .webp
        self.assertTrue(self.product.display_image_url.endswith(".webp"))

        # Kiểm tra CSP & HTML trên các route chính
        for url in ["/", f"/san-pham/{self.product.slug}/", "/tro-ly-chon-cay/", "/cam-nang/", "/chatbot/", "/cart/"]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, msg=f"Lỗi tải {url}")
            csp = resp.get("Content-Security-Policy", "")
            self.assertNotIn("'unsafe-inline'", csp, msg=f"CSP còn unsafe-inline tại {url}")
            self.assertNotIn("cdn.tailwindcss.com", csp, msg=f"CSP còn Play CDN tại {url}")

            html = resp.content.decode("utf-8")
            self.assertNotIn("cdn.tailwindcss.com", html)
            self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)[^>]*>")
            self.assertNotRegex(html, r"\son(?:click|change|submit|input)=")
            self.assertNotIn("<style", html)
            self.assertNotIn("aspect-4/3", html)
            self.assertNotIn("aspect-16/9", html)
            self.assertNotIn("backdrop-blur-xs", html)
            self.assertNotIn("shadow-2xs", html)
            self.assertNotIn("#7AA88B", html)
            self.assertNotIn("text-slate-400", html)
            self.assertIn('<meta name="description"', html)
            self.assertIn('href="#main-content"', html)
            self.assertIn('id="main-content"', html)
            self.assertIn("<h1", html)
            self.assertRegex(html, r"/static/css/tailwind(?:\.[0-9a-f]+)?\.css")
            self.assertRegex(html, r"/static/js/app(?:\.[0-9a-f]+)?\.js")

        # Trang /admin/login/ vẫn giữ 'unsafe-inline' cho Django Admin widgets
        admin_login = self.client.get("/admin/login/")
        self.assertEqual(admin_login.status_code, 200)
        self.assertIn("'unsafe-inline'", admin_login.get("Content-Security-Policy", ""))

    def test_23_p2_query_optimization_and_indexes(self):
        """Kiểm thử Phase P2: Chỉ mục DB (CODE-02) và chặn suy thoái truy vấn N+1 (CODE-01)."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        # 1. Xác minh db_index=True trên các cột trọng yếu (CODE-02)
        expected_indexes = {
            Product: [
                "regular_price",
                "co2_requirement",
                "light_requirement",
                "placement_position",
                "care_level",
                "is_active",
            ],
            InventoryLot: ["received_date", "status"],
            Order: ["phone", "status", "created_at"],
            Article: ["category"],
        }
        for model_cls, fields in expected_indexes.items():
            for fname in fields:
                self.assertTrue(
                    model_cls._meta.get_field(fname).db_index,
                    msg=f"{model_cls.__name__}.{fname} thiếu db_index=True",
                )

        # 2. Tạo thêm dữ liệu nhiều danh mục, sản phẩm, biến thể, đánh giá, đơn hàng để đo truy vấn thực tế
        extra_cats = [Category.objects.create(name=f"Nhóm {i}", slug=f"nhom-{i}") for i in range(1, 5)]
        extra_products = []
        for i in range(1, 9):
            cat = extra_cats[i % len(extra_cats)]
            p = Product.objects.create(
                name=f"Cây Test N1 {i}",
                slug=f"cay-test-n1-{i}",
                category=cat,
                regular_price=Decimal("50000") + Decimal(i * 5000),
                stock_quantity=20,
                is_active=True,
            )
            extra_products.append(p)
            ProductReview.objects.create(
                product=p,
                reviewer_name=f"Khách {i}",
                rating=(i % 5) + 1,
                comment="Cây rất khỏe.",
            )

        for star in range(1, 6):
            ProductReview.objects.create(
                product=self.product,
                reviewer_name=f"Tester {star}",
                rating=star,
                comment=f"Đánh giá {star} sao",
            )

        # home_view: bất chấp 5 danh mục + 9 sản phẩm, không phát sinh N+1 query (<= 8 queries)
        with CaptureQueriesContext(connection) as home_ctx:
            r_home = self.client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertLessEqual(len(home_ctx), 8)

        # product_detail_view: 1 aggregate sao thay vì 7 query count/avg (<= 10 queries)
        with CaptureQueriesContext(connection) as detail_ctx:
            r_detail = self.client.get(f"/san-pham/{self.product.slug}/")
        self.assertEqual(r_detail.status_code, 200)
        self.assertLessEqual(len(detail_ctx), 10)

        # get_cart_items trên /cart/: với 6 sản phẩm trong giỏ, chỉ dùng in_bulk thay vì N query (<= 10 queries)
        for ep in extra_products[:6]:
            self.client.post(f"/add-to-cart/{ep.id}/", {"quantity": 1})
        with CaptureQueriesContext(connection) as cart_ctx:
            r_cart = self.client.get("/cart/")
        self.assertEqual(r_cart.status_code, 200)
        self.assertLessEqual(len(cart_ctx), 10)

        # my_orders_view (tài khoản khách) & staff_dashboard_view (tài khoản staff): gộp status counts bằng 1 aggregate
        cust_user = User.objects.create_user(username="p2cust", password="StrongPassword123")
        staff_user = User.objects.create_user(username="p2staff", password="StrongPassword123", is_staff=True)
        for i in range(4):
            ord_obj = Order.objects.create(
                user=cust_user,
                order_code=f"HD-P2TEST-{i}",
                customer_name="Khách P2",
                phone="0909123456",
                email="p2@example.com",
                shipping_address="227 Nguyễn Văn Cừ",
                total_amount=Decimal("100000"),
                status=["pending", "confirmed", "shipping", "completed"][i],
            )
            OrderItem.objects.create(
                order=ord_obj,
                product=self.product,
                quantity=1,
                unit_price=Decimal("100000"),
            )

        self.client.force_login(cust_user)
        with CaptureQueriesContext(connection) as my_ord_ctx:
            r_my = self.client.get("/my-orders/")
        self.assertEqual(r_my.status_code, 200)
        self.assertLessEqual(len(my_ord_ctx), 10)

        self.client.force_login(staff_user)

        with CaptureQueriesContext(connection) as staff_ctx:
            r_staff = self.client.get("/staff/dashboard/")
        self.assertEqual(r_staff.status_code, 200)
        self.assertLessEqual(len(staff_ctx), 14)

        r_slip = self.client.get(f"/staff/order/{ord_obj.id}/print-slip/")
        self.assertEqual(r_slip.status_code, 200)
        slip_html = r_slip.content.decode("utf-8")
        self.assertIn('<main id="main-content"', slip_html)
        self.assertNotIn("cdn.tailwindcss.com", slip_html)
        self.assertNotRegex(slip_html, r"\son(?:click|change|submit|input)=")
        self.assertNotIn("<style", slip_html)

    def test_24_p3_timezone_copy_routes_and_errors(self):
        """TC24 (P3): BIZ-07 localtime, BIZ-08 copy/đơn vị/hotline, UI-04..07 routes/404/500, A11Y-05 noopener"""
        import os
        from datetime import datetime as dt, timezone as dt_timezone
        from unittest.mock import patch
        from django.conf import settings as dj_settings
        from django.template.loader import render_to_string
        from django.test import override_settings
        from django.utils import timezone

        # 1. BIZ-07: Boundary UTC 18:30 = 01:30 ngày hôm sau ở Asia/Ho_Chi_Minh (UTC+7)
        staff_user = User.objects.create_user(username="p3_staff_tz", password="StrongPassword123!")
        UserProfile.objects.create(user=staff_user, role="staff")
        self.client.force_login(staff_user)

        utc_boundary = dt(2026, 11, 22, 18, 30, 0, tzinfo=dt_timezone.utc)
        with patch.object(timezone, "now", return_value=utc_boundary):
            tz_order = Order.objects.create(
                customer_name="Khách Múi Giờ",
                phone="0909888777",
                email="tz@example.com",
                shipping_address="Quận 5, TP.HCM",
                total_amount=Decimal("65000"),
                status="confirmed",
            )
            self.assertTrue(tz_order.order_code.startswith("HD-20261123-"))

            slip_resp = self.client.get(f"/staff/order/{tz_order.id}/print-slip/")
            self.assertEqual(slip_resp.status_code, 200)
            slip_html = slip_resp.content.decode("utf-8")
            self.assertEqual(
                timezone.localtime(slip_resp.context["print_timestamp"]).strftime("%Y-%m-%d %H:%M"),
                "2026-11-23 01:30",
            )
            self.assertIn("23/11/2026", slip_html)
            self.assertIn("01:30", slip_html)
            self.assertIn("1900-3667", slip_html)

        self.client.logout()

        # 2. BIZ-08 & UI-05: Không còn chữ "Sensei" ở trang trợ lý / JS; không có <img src=""> trên /tro-ly-chon-cay/
        pa_resp = self.client.get("/tro-ly-chon-cay/")
        self.assertEqual(pa_resp.status_code, 200)
        pa_html = pa_resp.content.decode("utf-8")
        self.assertNotIn("Sensei", pa_html)
        self.assertNotRegex(pa_html, r'<img\b[^>]*\bsrc=["\']\s*["\']')
        self.assertIn("placeholder_blank.", pa_html)
        self.assertNotIn("ở cột bên trái", pa_html)

        js_path = os.path.join(dj_settings.BASE_DIR, "static", "js", "plant_assistant.js")
        with open(js_path, "r", encoding="utf-8") as f:
            self.assertNotIn("Sensei", f.read())

        # BIZ-08: Đơn vị "bao" cho danh mục phan-nen-phu-kien
        substrate_cat = Category.objects.create(
            name="Phân Nền & Phụ Kiện",
            slug="phan-nen-phu-kien",
        )
        substrate_prod = Product.objects.create(
            name="Phân Nền Thủy Sinh Cao Cấp Bao 9L",
            slug="phan-nen-cao-cap-9l",
            category=substrate_cat,
            regular_price=Decimal("450000"),
            stock_quantity=10,
            is_active=True,
        )
        qty_resp = self.client.post(
            "/tinh-so-luong-cay/",
            {
                "product_id": substrate_prod.id,
                "length": 60,
                "width": 30,
            },
        )
        self.assertEqual(qty_resp.status_code, 200)
        self.assertEqual(qty_resp.context["result"]["unit_label"], "bao")
        self.assertContains(qty_resp, "bao")

        # BIZ-08 & UI-07: Copy đồng bộ hotline, freeship ở header/cart/checkout & placeholder order tracking
        home_html = self.client.get("/").content.decode("utf-8")
        self.assertIn("1900-3667", home_html)
        self.assertNotIn("1900.xxx.xxx", home_html)

        track_html = self.client.get("/tra-cuu-don-hang/").content.decode("utf-8")
        self.assertIn("Nhập mã đơn HD-... hoặc SĐT", track_html)

        # 3. UI-04 & A11Y-05: Breadcrumb/Tab wrapping & rel="noopener noreferrer" trên target="_blank"
        detail_html = self.client.get(f"/san-pham/{self.product.slug}/").content.decode("utf-8")
        self.assertIn("flex-wrap sm:flex-nowrap", detail_html)

        self.client.force_login(staff_user)
        staff_dash_html = self.client.get("/staff/dashboard/").content.decode("utf-8")
        self.assertRegex(staff_dash_html, r'target="_blank"[^>]*rel="noopener noreferrer"')
        for tag in re.findall(r'<a\b[^>]*target=["\']_blank["\'][^>]*>', staff_dash_html):
            self.assertIn("noopener noreferrer", tag)
        self.client.logout()

        # 4. UI-06: Alias routes, policy redirect & 404/500 templates (FAQ đã gỡ -> trả 404)
        self.assertEqual(self.client.get("/hoi-dap/").status_code, 404)
        self.assertEqual(self.client.get("/tra-cuu-don/").status_code, 200)

        alias_policy = self.client.get("/chinh-sach/bao-hanh-24h/")
        self.assertEqual(alias_policy.status_code, 301)
        self.assertIn("/chinh-sach/chinh-sach-bao-hiem-dap-nat-1-doi-1/", alias_policy["Location"])

        with override_settings(DEBUG=False):
            unknown_policy = self.client.get("/chinh-sach/slug-khong-ton-tai-p3/")
            self.assertEqual(unknown_policy.status_code, 404)
            not_found_resp = self.client.get("/duong-dan-khong-ton-tai-p3/")
            self.assertEqual(not_found_resp.status_code, 404)
            nf_html = not_found_resp.content.decode("utf-8")
            self.assertIn("404", nf_html)
            self.assertIn("AquaPlant", nf_html)

        err500_html = render_to_string("500.html", {})
        self.assertIn("500", err500_html)
        self.assertNotIn("cdn.tailwindcss.com", err500_html)

    def test_25_p3_edge_cases_staff_fifo_ai_and_security(self):
        """TC25 (P3): INF-05 DJANGO_ENV, SEC-06 RBAC reset, SEC-07 sanitizer, CODE-04 edge cases"""
        import os
        import subprocess
        import sys
        from datetime import timedelta
        from django.conf import settings as dj_settings
        from django.contrib.auth.tokens import default_token_generator
        from django.test import override_settings
        from django.utils import timezone
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        from shop.security import sanitize_policy_html

        # 1. INF-05: DJANGO_ENV=production bắt buộc SECRET_KEY và đặt DEBUG=False
        env_no_key = os.environ.copy()
        env_no_key["DJANGO_ENV"] = "production"
        env_no_key.pop("SECRET_KEY", None)
        env_no_key.pop("RENDER", None)
        proc_fail = subprocess.run(
            [sys.executable, "-c", "import config.settings"],
            cwd=dj_settings.BASE_DIR,
            env=env_no_key,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc_fail.returncode, 0)

        env_with_key = os.environ.copy()
        env_with_key["DJANGO_ENV"] = "production"
        env_with_key["SECRET_KEY"] = "p3-prod-test-secret-key-at-least-32-chars"
        env_with_key.pop("DEBUG", None)
        proc_ok = subprocess.run(
            [sys.executable, "-c", "import config.settings as s; print(s.IS_PRODUCTION, s.DEBUG)"],
            cwd=dj_settings.BASE_DIR,
            env=env_with_key,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
        self.assertEqual(proc_ok.stdout.strip(), "True False")

        # 2. SEC-06: User có UserProfile(role='staff') dù is_staff=False vẫn bị chặn forgot_password &
        # reset_password_confirm
        role_staff = User.objects.create_user(
            username="p3_role_staff",
            email="rolestaff@aquaplant.vn",
            password="StrongPassword123!",
            is_staff=False,
        )
        UserProfile.objects.create(user=role_staff, role="staff")

        mail.outbox.clear()
        forgot_resp = self.client.post(
            "/quen-mat-khau/",
            {
                "username": "p3_role_staff",
                "email": "rolestaff@aquaplant.vn",
            },
        )
        self.assertEqual(forgot_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

        uidb64 = urlsafe_base64_encode(force_bytes(role_staff.pk))
        token = default_token_generator.make_token(role_staff)
        reset_get = self.client.get(f"/quen-mat-khau/xac-nhan/{uidb64}/{token}/")
        self.assertContains(reset_get, "Liên kết không hợp lệ hoặc đã hết hạn")

        # SEC-07: sanitize_policy_html gọt thẻ script và attribute độc hại, giữ tag hợp lệ
        dirty_html = (
            '<p>An toàn</p><strong onclick="alert(1)">Đậm</strong><script>alert(1)</script><img src=x '
            "onerror=alert(2)><code>CO2</code>"
        )
        clean_html = sanitize_policy_html(dirty_html)
        self.assertIn("<strong>Đậm</strong>", clean_html)
        self.assertIn("<code>CO2</code>", clean_html)
        self.assertNotIn("<script", clean_html)
        self.assertNotIn("onclick", clean_html)
        self.assertNotIn("onerror", clean_html)

        # 3. CODE-04: Coupon hết hạn & AJAX JSON 200/400
        self.product.stock_quantity = 3
        self.product.save(update_fields=["stock_quantity"])
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 2})

        Coupon.objects.create(
            code="EXPIRED_P3",
            discount_type="fixed",
            discount_value=Decimal("10000"),
            valid_to=timezone.localdate() - timedelta(days=1),
            is_active=True,
        )
        Coupon.objects.create(
            code="VALID_P3",
            discount_type="fixed",
            discount_value=Decimal("15000"),
            valid_to=timezone.localdate() + timedelta(days=5),
            is_active=True,
        )

        ajax_bad = self.client.post(
            "/apply-coupon/",
            {"coupon_code": "EXPIRED_P3"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(ajax_bad.status_code, 400)
        self.assertFalse(ajax_bad.json()["success"])

        ajax_ok = self.client.post(
            "/apply-coupon/",
            {"coupon_code": "VALID_P3"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(ajax_ok.status_code, 200)
        ok_data = ajax_ok.json()
        self.assertTrue(ok_data["success"])
        self.assertEqual(ok_data["coupon_code"], "VALID_P3")
        self.assertEqual(ok_data["discount"], 15000.0)

        # 4. CODE-04: update_cart_view chặn tăng quá tồn kho & giảm 1 -> 0 tự xóa key
        cart_key = str(self.product.id)
        self.client.post(f"/update-cart/{cart_key}/increase/")
        self.assertEqual(self.client.session["cart"][cart_key], 3)
        self.client.post(f"/update-cart/{cart_key}/increase/")
        self.assertEqual(self.client.session["cart"][cart_key], 3)  # Không vượt quá stock=3

        self.client.post(f"/update-cart/{cart_key}/decrease/")
        self.client.post(f"/update-cart/{cart_key}/decrease/")
        self.assertEqual(self.client.session["cart"][cart_key], 1)
        self.client.post(f"/update-cart/{cart_key}/decrease/")
        self.assertNotIn(cart_key, self.client.session.get("cart", {}))

        # 5. CODE-04: UserProfile(role='staff', is_staff=False) vào dashboard, cập nhật trạng thái & in phiếu
        fifo_prod = Product.objects.create(
            name="Cây Multi FIFO P3",
            slug="cay-multi-fifo-p3",
            category=self.category,
            regular_price=Decimal("50000"),
            stock_quantity=5,
            is_active=True,
        )
        today = timezone.localdate()
        lot_newer_id1 = InventoryLot.objects.create(
            lot_code="FIFO-NEWER-ID1",
            product=fifo_prod,
            quantity_received=3,
            quantity_available=3,
            status="healthy_emerged",
        )
        lot_older_id2 = InventoryLot.objects.create(
            lot_code="FIFO-OLDER-ID2",
            product=fifo_prod,
            quantity_received=2,
            quantity_available=2,
            status="healthy_submerged",
        )
        # Đặt ngày nhập cũ hơn cho lô có id lớn hơn để chứng minh sắp theo received_date chứ không phải id
        InventoryLot.objects.filter(pk=lot_newer_id1.pk).update(received_date=today - timedelta(days=1))
        InventoryLot.objects.filter(pk=lot_older_id2.pk).update(received_date=today - timedelta(days=5))

        self.client.post(f"/add-to-cart/{fifo_prod.id}/", {"quantity": 4})
        chk = self.client.post(
            "/checkout/",
            {
                "customer_name": "Khách FIFO P3",
                "phone": "0904444555",
                "email": "fifo_p3@example.com",
                "shipping_address": "227 Nguyễn Văn Cừ",
            },
        )
        self.assertEqual(chk.status_code, 200)
        lot_older_id2.refresh_from_db()
        lot_newer_id1.refresh_from_db()
        self.assertEqual(lot_older_id2.quantity_available, 0)  # Lô nhập cũ hơn (id=2) trừ hết trước
        self.assertEqual(lot_newer_id1.quantity_available, 1)  # Lô mới hơn (id=1) trừ 2 -> còn 1

        fifo_order = Order.objects.get(email="fifo_p3@example.com")
        staff_c = Client()
        staff_c.force_login(role_staff)
        self.assertEqual(staff_c.get("/staff/dashboard/").status_code, 200)
        self.assertEqual(staff_c.get(f"/staff/order/{fifo_order.id}/print-slip/").status_code, 200)
        staff_c.post(f"/staff/order/{fifo_order.id}/update-status/", {"status": "confirmed"}, follow=True)
        fifo_order.refresh_from_db()
        self.assertEqual(fifo_order.status, "confirmed")

        # 6. CODE-04: plant_quantity_view chặn 'nan', 'abc', '1001'
        for bad_len in ("nan", "abc", "1001"):
            r_qty = self.client.post(
                "/tinh-so-luong-cay/",
                {
                    "product_id": self.product.id,
                    "length": bad_len,
                    "width": "30",
                },
            )
            self.assertEqual(r_qty.status_code, 200)
            self.assertIsNone(r_qty.context["result"])

        # 7. CODE-04: ai_desk_render_view từ chối token thiếu/hết hạn và token của phiên người dùng khác
        from django.core.cache import cache as dj_cache

        buyer_a = User.objects.create_user(username="ai_owner_a", password="StrongPassword123!")
        buyer_b = User.objects.create_user(username="ai_other_b", password="StrongPassword123!")
        dj_cache.set(
            "ai_desk_ctx:valid_token_a",
            {
                "user_id": buyer_a.id,
                "session_key": "sess-a",
                "image_bytes": b"fake",
                "recommended_tank": {},
            },
            timeout=300,
        )

        client_b = Client()
        client_b.force_login(buyer_b)
        with override_settings(AGNES_API_KEY="test-agnes-key"):
            no_tok = client_b.post("/tro-ly-chon-cay/ai-render-preview/", {})
            self.assertEqual(no_tok.status_code, 400)

            stolen_tok = client_b.post("/tro-ly-chon-cay/ai-render-preview/", {"render_context_token": "valid_token_a"})
            self.assertEqual(stolen_tok.status_code, 400)
        dj_cache.delete("ai_desk_ctx:valid_token_a")

    def test_26_ai_interactions_and_httpx_error_handling(self):
        """TC26 (Hotfix): Bắt đầy đủ lỗi google.genai._interactions & httpx để fallback và trả JSON thay vì 500 HTML"""
        import json
        from types import SimpleNamespace
        from unittest.mock import patch

        import httpx
        from django.core.cache import cache as dj_cache
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from google.genai._interactions import APIConnectionError, APITimeoutError, NotFoundError
        from PIL import Image

        def _make_jpeg(name="desk_hotfix.jpg"):
            buf = io.BytesIO()
            Image.new("RGB", (200, 150), color=(110, 150, 120)).save(buf, format="JPEG")
            return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

        ok_payload = {
            "space_summary": "Mặt bàn gỗ có khoảng trống bên phải.",
            "lighting_assessment": "Ánh sáng phòng dịu nhẹ.",
            "detected_style": "Gỗ ấm cúng",
            "estimated_free_width_cm": "35 - 40 cm",
            "recommended_tank": {
                "size_cm": "35x22x25 cm",
                "shape": "Chữ nhật rimless",
                "volume_liters": "19 Lít",
                "style_name": "Rừng ráy tối giản",
                "placement_reason": "Gọn gàng trên góc bàn.",
            },
            "placement_box": [250, 500, 750, 900],
            "placement_tips": ["Tránh để sát ổ điện.", "Lót thảm chống rung."],
            "suggested_co2": "no",
            "suggested_light": "low",
            "recommended_plants": [
                {"product_id": self.product.id, "layer_role": "Trung cảnh", "reason": "Dễ chăm."},
            ],
            "recommended_preset_id": None,
            "render_scene_prompt": "35cm rimless planted tank on wooden desk",
        }

        dj_cache.clear()
        fake_req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/interactions")
        fake_resp_404 = httpx.Response(404, request=fake_req)

        # 1. Model chính ném NotFoundError (_interactions) + httpx.ReadTimeout -> fallback sang model thứ 3 thành công
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.side_effect = [
                NotFoundError("Model not found", response=fake_resp_404, body=None),
                httpx.ReadTimeout("Timed out waiting for response"),
                SimpleNamespace(output_text=json.dumps(ok_payload, ensure_ascii=False)),
            ]
            resp = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": _make_jpeg("fb.jpg")})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["model_used"], "gemini-3.5-flash-lite")

        # 2. Toàn bộ model đều ném APITimeoutError (_interactions) -> trả JSON 504, không văng 500 HTML
        dj_cache.clear()
        with (
            override_settings(GEMINI_API_KEY="test-key-only"),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.side_effect = APITimeoutError(request=fake_req)
            resp_timeout = self.client.post("/tro-ly-chon-cay/ai-scan/", {"desk_image": _make_jpeg("to.jpg")})
            self.assertEqual(resp_timeout.status_code, 504)
            self.assertIn("application/json", resp_timeout["Content-Type"])
            self.assertFalse(resp_timeout.json()["success"])

        # 3. ai_desk_render_view khi Gemini Nano Banana gặp APIConnectionError -> trả JSON 502, không văng 500 HTML
        dj_cache.clear()
        owner = User.objects.create_user(username="ai_render_err_user", password="StrongPassword123!")
        self.client.force_login(owner)
        dj_cache.set(
            "ai_desk_ctx:err_ctx_token",
            {
                "user_id": owner.id,
                "session_key": self.client.session.session_key or "sess-err",
                "image_bytes": _make_jpeg("base.jpg").read(),
                "recommended_tank": ok_payload["recommended_tank"],
                "placement_box": ok_payload["placement_box"],
                "plant_names": [self.product.name],
                "render_scene_prompt": ok_payload["render_scene_prompt"],
            },
            timeout=300,
        )
        with (
            override_settings(
                GEMINI_API_KEY="test-key-only",
                AGNES_API_KEY="",
                AI_IMAGE_PROVIDER="gemini",
            ),
            patch("shop.ai_assistant.genai.Client") as mock_client_cls,
        ):
            mock_client = mock_client_cls.return_value
            mock_client.interactions.create.side_effect = APIConnectionError(
                message="Connection dropped", request=fake_req
            )
            render_err = self.client.post(
                "/tro-ly-chon-cay/ai-render-preview/", {"render_context_token": "err_ctx_token"}
            )
            self.assertEqual(render_err.status_code, 502)
            self.assertIn("application/json", render_err["Content-Type"])
            self.assertFalse(render_err.json()["success"])
        dj_cache.delete("ai_desk_ctx:err_ctx_token")

    def test_27_password_reset_otp_and_mailer(self):
        """TC27: Quên mật khẩu gửi mã OTP 6 số về email, xác thực 1 lần, khóa sai 5 lần & Resend/SMTP"""
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.core.cache import cache as dj_cache
        from django.test import override_settings
        from shop.mailer import is_email_delivery_configured, send_shop_email
        from shop.views import _otp_cache_key

        customer = User.objects.create_user(
            username="otp_customer_27",
            email="otp27@example.com",
            password="OldPassword123!",
        )
        staff_user = User.objects.create_user(
            username="otp_staff_27",
            email="staff27@example.com",
            password="StaffPassword123!",
            is_staff=False,
        )
        UserProfile.objects.create(user=staff_user, role="staff")

        # 1. Yêu cầu quên mật khẩu chỉ bằng email (không nhập username) -> gửi OTP 6 số + link 1 chạm
        mail.outbox.clear()
        req_resp = self.client.post("/quen-mat-khau/", {"email": "otp27@example.com"})
        self.assertEqual(req_resp.status_code, 200)
        self.assertContains(req_resp, "Nhập mã đặt lại mật khẩu")
        self.assertEqual(len(mail.outbox), 1)

        sent_mail = mail.outbox[0]
        otp_match = re.search(r"MÃ XÁC NHẬN 6 SỐ CỦA BẠN[^:]*:\s*(\d{6})", sent_mail.body)
        self.assertIsNotNone(otp_match)
        otp_code = otp_match.group(1)
        self.assertIn("/quen-mat-khau/xac-nhan/", sent_mail.body)

        # OTP trong cache phải được băm (không lưu plaintext)
        cached_payload = dj_cache.get(_otp_cache_key("otp27@example.com"))
        self.assertIsInstance(cached_payload, dict)
        self.assertNotIn(otp_code, str(cached_payload))

        # 2. Mở trang nhập mã OTP (GET) -> điền sẵn email từ session
        otp_get = self.client.get("/quen-mat-khau/nhap-ma/")
        self.assertEqual(otp_get.status_code, 200)
        self.assertContains(otp_get, "otp27@example.com")

        # 3. Nhập sai OTP 5 lần -> tự hủy mã trong cache, lần 6 nhập mã đúng cũng bị từ chối
        for _ in range(5):
            wrong_post = self.client.post(
                "/quen-mat-khau/nhap-ma/",
                {
                    "email": "otp27@example.com",
                    "otp_code": "000000" if otp_code != "000000" else "111111",
                    "new_password": "NewStrongPassword27!",
                    "confirm_new_password": "NewStrongPassword27!",
                },
            )
            self.assertEqual(wrong_post.status_code, 200)
        self.assertIsNone(dj_cache.get(_otp_cache_key("otp27@example.com")))

        stale_post = self.client.post(
            "/quen-mat-khau/nhap-ma/",
            {
                "email": "otp27@example.com",
                "otp_code": otp_code,
                "new_password": "NewStrongPassword27!",
                "confirm_new_password": "NewStrongPassword27!",
            },
        )
        self.assertEqual(stale_post.status_code, 200)
        self.assertFalse(self.client.login(username="otp_customer_27", password="NewStrongPassword27!"))

        # 4. Yêu cầu lại mã mới và đổi mật khẩu thành công bằng OTP -> mã chỉ dùng 1 lần
        mail.outbox.clear()
        self.client.post("/quen-mat-khau/", {"email": "otp27@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        new_otp = re.search(r"MÃ XÁC NHẬN 6 SỐ CỦA BẠN[^:]*:\s*(\d{6})", mail.outbox[0].body).group(1)

        ok_post = self.client.post(
            "/quen-mat-khau/nhap-ma/",
            {
                "email": "otp27@example.com",
                "otp_code": new_otp,
                "new_password": "NewStrongPassword27!",
                "confirm_new_password": "NewStrongPassword27!",
            },
            follow=True,
        )
        self.assertEqual(ok_post.status_code, 200)
        self.assertIsNone(dj_cache.get(_otp_cache_key("otp27@example.com")))
        self.assertTrue(self.client.login(username="otp_customer_27", password="NewStrongPassword27!"))
        self.client.logout()

        reuse_post = self.client.post(
            "/quen-mat-khau/nhap-ma/",
            {
                "email": "otp27@example.com",
                "otp_code": new_otp,
                "new_password": "AnotherPassword27!",
                "confirm_new_password": "AnotherPassword27!",
            },
        )
        self.assertEqual(reuse_post.status_code, 200)
        self.assertFalse(self.client.login(username="otp_customer_27", password="AnotherPassword27!"))

        # 5. Tài khoản Staff bị chặn tạo OTP qua email
        mail.outbox.clear()
        self.client.post("/quen-mat-khau/", {"email": "staff27@example.com"})
        self.assertEqual(len(mail.outbox), 0)
        self.assertIsNone(dj_cache.get(_otp_cache_key("staff27@example.com")))

        # 6. Tầng mailer: ưu tiên HTTPS Webhook (Google Apps Script), Resend API & chặn console ở Production
        with (
            override_settings(
                DEBUG=False,
                EMAIL_WEBHOOK_URL="https://script.google.com/macros/s/demo/exec",
                EMAIL_WEBHOOK_SECRET="sec-27",
                RESEND_API_KEY="",
            ),
            patch("shop.mailer.requests.post") as mock_hook,
        ):
            mock_hook.return_value = SimpleNamespace(status_code=200, json=lambda: {"ok": True})
            self.assertTrue(is_email_delivery_configured())
            self.assertTrue(send_shop_email("Chủ đề", "Nội dung", customer.email, "<p>OTP</p>"))
            hook_kwargs = mock_hook.call_args.kwargs
            self.assertEqual(hook_kwargs["json"]["secret"], "sec-27")
            self.assertEqual(hook_kwargs["json"]["to"], customer.email)

            mock_hook.return_value = SimpleNamespace(
                status_code=200,
                json=lambda: (_ for _ in ()).throw(ValueError("Not JSON")),
            )
            self.assertFalse(send_shop_email("Chủ đề", "Nội dung", customer.email))

            mock_hook.return_value = SimpleNamespace(status_code=200, json=lambda: {"ok": False})
            self.assertFalse(send_shop_email("Chủ đề", "Nội dung", customer.email))

        with override_settings(
            DEBUG=False,
            EMAIL_WEBHOOK_URL="http://insecure.example.com/hook",
            EMAIL_WEBHOOK_SECRET="sec-27",
        ):
            self.assertFalse(send_shop_email("Chủ đề", "Nội dung", customer.email))

        with (
            override_settings(
                EMAIL_WEBHOOK_URL="",
                RESEND_API_KEY="re_test_key_123",
                DEFAULT_FROM_EMAIL="AquaPlant <no-reply@test.vn>",
            ),
            patch("shop.mailer.requests.post") as mock_resend,
        ):
            mock_resend.return_value = SimpleNamespace(status_code=200)
            self.assertTrue(is_email_delivery_configured())
            self.assertTrue(send_shop_email("Chủ đề", "Nội dung", customer.email, "<p>OTP</p>"))
            mock_resend.assert_called_once()
            call_kwargs = mock_resend.call_args.kwargs
            self.assertEqual(call_kwargs["json"]["to"], [customer.email])
            self.assertEqual(call_kwargs["headers"]["Authorization"], "Bearer re_test_key_123")

        with override_settings(
            DEBUG=False,
            EMAIL_WEBHOOK_URL="",
            RESEND_API_KEY="",
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        ):
            self.assertFalse(is_email_delivery_configured())
            self.assertFalse(send_shop_email("Chủ đề", "Nội dung", customer.email))

    def test_28_floating_zalo_hotline_and_optional_email_vietqr_checkout(self):
        """TC28: Nút nổi Zalo/Hotline, checkout bỏ qua email và thanh toán VietQR MB Bank"""
        with override_settings(
            SHOP_ZALO_URL="https://zalo.me/0909111222",
            SHOP_HOTLINE="1900-3667",
            SHOP_HOTLINE_TEL="19003667",
        ):
            home_resp = self.client.get("/")
            self.assertEqual(home_resp.status_code, 200)
            self.assertContains(home_resp, "https://zalo.me/0909111222")
            self.assertContains(home_resp, "tel:19003667")
            self.assertContains(home_resp, "không kinh doanh thương mại")

        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 2})
        with override_settings(
            VIETQR_BANK_ID="MB",
            VIETQR_ACCOUNT_NO="0123456789",
            VIETQR_ACCOUNT_NAME="TEST ACCOUNT NAME",
            VIETQR_TEMPLATE="qr_only",
        ):
            resp = self.client.post(
                "/checkout/",
                {
                    "customer_name": "Khách Nhanh",
                    "email": "",
                    "phone": "0905 123 456",
                    "shipping_address": "123 Lê Lợi, Q.1, TP.HCM",
                    "customer_note": "",
                    "payment_method": "vietqr",
                },
            )
            self.assertEqual(resp.status_code, 200)
            order = Order.objects.filter(phone="0905123456").first()
            self.assertIsNotNone(order)
            self.assertEqual(order.email, "")
            self.assertEqual(order.payment_method, "vietqr")
            self.assertIn("https://img.vietqr.io/image/MB-0123456789-qr_only.png", order.vietqr_image_url)
            self.assertIn(f"amount={int(order.total_amount)}", order.vietqr_image_url)
            self.assertNotIn("accountName=", order.vietqr_image_url)
            self.assertContains(resp, "Quét Mã VietQR Thanh Toán Đơn Hàng")
            self.assertContains(resp, "không bấm xác nhận chuyển tiền thật")
            self.assertNotContains(resp, "TEST ACCOUNT NAME")
            self.assertNotContains(resp, "Số tài khoản")
            self.assertNotContains(resp, "Chủ tài khoản")
            self.assertContains(resp, order.order_code)

    def test_29_guest_two_factor_order_tracking(self):
        """TC29: Tra cứu 2 yếu tố (Mã đơn + SĐT) cho khách vãng lai trên thiết bị khác, vẫn chặn đơn tài khoản"""
        guest_order = Order.objects.create(
            order_code="HD-GUEST-2FA-01",
            user=None,
            customer_name="Khách Vãng Lai",
            email="",
            phone="0912345678",
            shipping_address="Quận 5, TP.HCM",
            total_amount=Decimal("100000"),
            payment_method="cod",
        )
        reg_user = User.objects.create_user(username="reg_29", password="StrongPassword29!")
        user_order = Order.objects.create(
            order_code="HD-USER-2FA-02",
            user=reg_user,
            customer_name="Khách Có Tài Khoản",
            email="reg29@example.com",
            phone="0987654321",
            shipping_address="Quận 1, TP.HCM",
            total_amount=Decimal("120000"),
            payment_method="cod",
        )

        # 1. Chỉ nhập mã đơn ở trình duyệt khác -> bị chặn
        r1 = self.client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.context["found_orders"], [])

        # 2. Nhập sai SĐT -> bị chặn
        r2 = self.client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}&phone=0999999999")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.context["found_orders"], [])

        # 3. Nhập đúng Mã đơn + đúng SĐT (hỗ trợ +84/khoảng trắng) -> được xem đầy đủ
        r3 = self.client.get(f"/tra-cuu-don-hang/?keyword={guest_order.order_code}&phone=%2B84%20912-345-678")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(len(r3.context["found_orders"]), 1)
        self.assertContains(r3, "Khách Vãng Lai")

        # 4. Đơn của tài khoản đã đăng ký vẫn không thể mở bằng chế độ khách
        r4 = self.client.get(f"/tra-cuu-don-hang/?keyword={user_order.order_code}&phone=0987654321")
        self.assertEqual(r4.status_code, 200)
        self.assertEqual(r4.context["found_orders"], [])

    def test_30_otp_ttl_no_refresh_and_rate_limits(self):
        """TC30: Sai OTP không gia hạn TTL, đổi mật khẩu xóa OTP & rate limit register/checkout/change_pwd"""
        from django.core.cache import cache as dj_cache
        from shop.views import _generate_and_store_reset_otp, _otp_cache_key, _verify_reset_otp

        user = User.objects.create_user(username="sec_user_30", email="sec30@example.com", password="OldPassword30!")
        UserProfile.objects.create(user=user, role="customer")

        otp = _generate_and_store_reset_otp(user)
        key = _otp_cache_key(user.email)
        initial_exp = dj_cache.get(key)["expires_at"]
        wrong_otp = "000000" if otp != "000000" else "111111"

        _, err = _verify_reset_otp(user.email, wrong_otp)
        self.assertIsNotNone(err)
        after_exp = dj_cache.get(key)["expires_at"]
        self.assertEqual(initial_exp, after_exp)

        # Đổi mật khẩu thành công phải xóa OTP đang tồn tại
        self.client.force_login(user)
        ch_resp = self.client.post(
            "/tai-khoan/doi-mat-khau/",
            {
                "old_password": "OldPassword30!",
                "new_password": "NewStrongPassword30!",
                "confirm_password": "NewStrongPassword30!",
            },
        )
        self.assertEqual(ch_resp.status_code, 302)
        self.assertIsNone(dj_cache.get(key))

        # Rate limit change_password khi nhập sai 5 lần
        dj_cache.clear()
        for _ in range(5):
            r = self.client.post(
                "/tai-khoan/doi-mat-khau/",
                {
                    "old_password": "WrongOldPassword!",
                    "new_password": "NewStrongPassword30!",
                    "confirm_password": "NewStrongPassword30!",
                },
            )
            self.assertEqual(r.status_code, 200)
        r_blocked = self.client.post(
            "/tai-khoan/doi-mat-khau/",
            {
                "old_password": "WrongOldPassword!",
                "new_password": "NewStrongPassword30!",
                "confirm_password": "NewStrongPassword30!",
            },
        )
        self.assertEqual(r_blocked.status_code, 429)

        # Rate limit register_view (5 lần)
        self.client.logout()
        dj_cache.clear()
        for idx in range(5):
            r = self.client.post("/dang-ky/", {"username": f"bad_{idx}", "email": "bad", "password": "123"})
            self.assertEqual(r.status_code, 200)
        r_reg_429 = self.client.post("/dang-ky/", {"username": "bad_5", "email": "bad", "password": "123"})
        self.assertEqual(r_reg_429.status_code, 429)

        # Rate limit checkout_view (10 lần)
        dj_cache.clear()
        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 1})
        for _ in range(10):
            r = self.client.post("/checkout/", {"customer_name": "", "phone": "123"})
            self.assertEqual(r.status_code, 200)
        r_chk_429 = self.client.post("/checkout/", {"customer_name": "", "phone": "123"})
        self.assertEqual(r_chk_429.status_code, 429)

    def test_31_wide_layout_30_plants_and_admin_portal_separation(self):
        """TC31: Kiểm chứng 30 cây + 6 danh mục, lọc giá, tách đăng nhập Admin/Customer & UI Xanh Trắng"""
        from pathlib import Path
        from django.conf import settings as dj_settings
        import seed_data

        seed_data.run_seed()
        self.assertGreaterEqual(Category.objects.count(), 6)
        self.assertGreaterEqual(Product.objects.filter(is_active=True).count(), 30)

        base_dir = Path(dj_settings.BASE_DIR)
        plant_webps = list((base_dir / "static" / "images" / "plants").glob("*.webp"))
        self.assertGreaterEqual(len(plant_webps), 25)
        for wf in plant_webps:
            self.assertLess(wf.stat().st_size, 250 * 1024, msg=f"Ảnh cây quá lớn: {wf}")

        # 1. Trang chủ dùng container rộng 1600px, topbar đầy đủ & bộ lọc khoảng giá
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        home_html = home_resp.content.decode("utf-8")
        self.assertIn("max-w-[1600px]", home_html)
        self.assertIn("xl:grid-cols-4", home_html)
        self.assertIn("Gọi mua: 1900-3667", home_html)

        under_50 = self.client.get("/?price=under_50")
        self.assertEqual(under_50.status_code, 200)
        self.assertTrue(all(p.current_price < Decimal("50000") for p in under_50.context["products"]))

        mid_50_100 = self.client.get("/?price=50_100")
        self.assertEqual(mid_50_100.status_code, 200)
        self.assertTrue(
            all(Decimal("50000") <= p.current_price <= Decimal("100000") for p in mid_50_100.context["products"])
        )

        over_100 = self.client.get("/?price=over_100")
        self.assertEqual(over_100.status_code, 200)
        self.assertTrue(all(p.current_price > Decimal("100000") for p in over_100.context["products"]))

        # 2. Chặn tài khoản Admin & Staff đăng nhập qua trang khách /dang-nhap/
        adm_login_attempt = self.client.post(
            "/dang-nhap/",
            {"username": "admin", "password": "admin123"},
            follow=True,
        )
        self.assertEqual(adm_login_attempt.status_code, 200)
        self.assertFalse(adm_login_attempt.wsgi_request.user.is_authenticated)

        stf_login_attempt = self.client.post(
            "/dang-nhap/",
            {"username": "nhanvien", "password": "nhanvien123"},
            follow=True,
        )
        self.assertEqual(stf_login_attempt.status_code, 200)
        self.assertFalse(stf_login_attempt.wsgi_request.user.is_authenticated)

        # Tài khoản khách hàng đăng nhập bình thường
        cust_login = self.client.post(
            "/dang-nhap/",
            {"username": "khachhang", "password": "123456"},
            follow=True,
        )
        self.assertEqual(cust_login.status_code, 200)
        self.assertTrue(cust_login.wsgi_request.user.is_authenticated)
        self.client.logout()

        # 3. Khách chưa đăng nhập vào /admin/dashboard/ hoặc /staff/dashboard/ phải bị đẩy về /admin/login/
        anon_dash = self.client.get("/admin/dashboard/")
        self.assertEqual(anon_dash.status_code, 302)
        self.assertIn("/admin/login/", anon_dash["Location"])

        # 4. Đăng nhập cổng /admin/log in -> hiển thị dashboard Xanh & Trắng, KPI và tách biệt khỏi giỏ hàng/Zalo
        admin_user = User.objects.get(username="admin")
        self.client.force_login(admin_user)
        admin_home = self.client.get("/admin/")
        self.assertEqual(admin_home.status_code, 200)
        admin_home_html = admin_home.content.decode("utf-8")
        self.assertIn("admin_theme.", admin_home_html)
        self.assertIn("aq-kpi-grid", admin_home_html)

        admin_ops = self.client.get("/admin/dashboard/")
        self.assertEqual(admin_ops.status_code, 200)
        admin_ops_html = admin_ops.content.decode("utf-8")
        self.assertIn("AquaPlant Admin Portal", admin_ops_html)
        self.assertNotIn("zalo.me", admin_ops_html)
        self.assertNotIn("Giỏ hàng", admin_ops_html)

        # Ngay cả khi Admin đang mở session /admin/, trang khách '/' vẫn hoàn toàn không hiện giao diện Admin
        store_while_admin = self.client.get("/")
        store_html = store_while_admin.content.decode("utf-8")
        self.assertNotIn('id="account-dropdown-menu"', store_html)
        self.assertNotIn("Quản Lý Admin", store_html)
        self.assertIn("Đăng nhập", store_html)

    def test_32_chatbot_key_rotation_token_cap_and_ui(self):
        """TC32: Đổi tên trang Chọn Cây, Chatbot thay FAQ, nút tròn nổi, xoay tua API key & giới hạn token"""
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from django.core.cache import cache as dj_cache
        from django.test import override_settings
        from shop.ai_assistant import (
            _sanitize_follow_up_questions,
            build_chatbot_store_context,
            is_gemini_key_on_cooldown,
        )

        # 1. Đổi tên tiêu đề trên /tro-ly-chon-cay/
        assist_resp = self.client.get("/tro-ly-chon-cay/")
        self.assertEqual(assist_resp.status_code, 200)
        assist_html = assist_resp.content.decode("utf-8")
        self.assertIn("Chọn Cây & Phối Cảnh Bể Theo Góc Bàn", assist_html)
        self.assertNotIn("Trợ Lý Chọn Cây & Phối Cảnh Bể Theo Góc Bàn", assist_html)

        # 2. Thanh menu thay Hỏi Đáp FAQ -> Chatbot Tư Vấn (không icon robot), bỏ banner xanh lá ở trang chủ,
        # có nút tròn nổi + popup gọn
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        home_html = home_resp.content.decode("utf-8")
        self.assertIn("Chatbot Tư Vấn", home_html)
        self.assertNotIn(">Hỏi Đáp FAQ<", home_html)
        self.assertNotIn('title="Trợ lý chọn cây AI"', home_html)
        self.assertNotIn("<span>Trợ lý AI</span>", home_html)
        self.assertNotIn("fa-robot", home_html)
        self.assertNotIn("Hệ Sinh Thái Cây Thủy Sinh Chuẩn Trại", home_html)
        self.assertNotIn("GEMINI_API_KEYS", home_html)
        self.assertIn('id="aq-support-toggle"', home_html)
        self.assertIn('id="aq-support-menu"', home_html)
        self.assertIn('id="aq-chatbot-fab"', home_html)
        self.assertIn('id="aq-chatbot-popup"', home_html)
        self.assertIn('<svg viewBox="0 0 64 64"', home_html)
        self.assertIn("/static/js/chatbot", home_html)

        # 3. Trang /chatbot/ trả 200 OK, đã xóa header banner, khung chat bên trái / gợi ý bên phải, không lộ env
        with override_settings(GEMINI_API_KEY="", GEMINI_API_KEYS=[]):
            chat_page = self.client.get("/chatbot/")
            self.assertEqual(chat_page.status_code, 200)
            chat_html = chat_page.content.decode("utf-8")
            self.assertNotIn("Chatbot Tư Vấn Cây Thủy Sinh AquaPlant", chat_html)
            self.assertIn("AquaPlant Support", chat_html)
            self.assertIn("Câu Hỏi Gợi Ý Nhanh", chat_html)
            self.assertLess(chat_html.index('data-chatbot-root="page"'), chat_html.index("Câu Hỏi Gợi Ý Nhanh"))
            self.assertNotIn("GEMINI_API_KEYS", chat_html)
            self.assertIn("Chatbot tạm thời chưa hoạt động", chat_html)
            self.assertNotIn('id="aq-chatbot-fab"', chat_html)
            self.assertNotIn("Xem mục Hỏi Đáp FAQ", chat_html)
            self.assertNotIn("/hoi-dap-faq/", chat_html)
            self.assertNotIn("<style", chat_html.lower())
            self.assertNotIn("onclick=", chat_html.lower())

        with override_settings(GEMINI_API_KEYS=["key-active-1"]):
            chat_ready = self.client.get("/chatbot/")
            self.assertEqual(chat_ready.status_code, 200)
            self.assertIn("Sẵn sàng tư vấn từ dữ liệu cửa hàng", chat_ready.content.decode("utf-8"))

        # 4. Không có API key -> trả 503 thân thiện (không lộ tên biến env & không trả lời mẫu giả)
        dj_cache.clear()
        with override_settings(GEMINI_API_KEY="", GEMINI_API_KEYS=[]):
            unconf_resp = self.client.post(
                "/chatbot/api/",
                data=json.dumps({"message": "Hồ 40cm trồng cây gì?"}),
                content_type="application/json",
            )
            self.assertEqual(unconf_resp.status_code, 503)
            unconf_json = unconf_resp.json()
            self.assertFalse(unconf_json["success"])
            self.assertEqual(unconf_json["error_code"], "not_configured")
            self.assertIn("Chatbot tạm thời chưa hoạt động", unconf_json["error"])
            self.assertNotIn("GEMINI_API_KEY", unconf_json["error"])

        # 5. Ngữ cảnh CSDL chứa đúng sản phẩm thật & Xoay tua Key (Key A dính 429 -> tự xoay Key B + giới hạn token)
        dj_cache.clear()
        store_ctx = build_chatbot_store_context()
        self.assertIn(self.product.name, store_ctx)

        captured_keys = []
        captured_gen_cfgs = []

        class FakeClient:
            def __init__(self, api_key, **kwargs):
                self._api_key = api_key
                self.interactions = self

            def create(self, **kwargs):
                captured_keys.append(self._api_key)
                captured_gen_cfgs.append(kwargs.get("generation_config"))
                if self._api_key == "KEY_QUOTA_A":
                    raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")
                payload = {
                    "reply": f"Bạn có thể chọn **{self_prod_name}** với giá ưu đãi.",
                    "recommended_product_ids": [self_prod_id, 999999],
                    "follow_up_questions": [
                        "Kích thước bể của bạn là bao nhiêu?",
                        "Bạn dự định trồng loại cây nào?",
                        "Cây này có cần CO2 không?",
                    ],
                }
                return SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))

        self_prod_id = self.product.id
        self_prod_name = self.product.name

        with (
            override_settings(
                GEMINI_API_KEY="KEY_QUOTA_A",
                GEMINI_API_KEYS=["KEY_QUOTA_A", "KEY_HEALTHY_B"],
                GEMINI_CHAT_MAX_OUTPUT_TOKENS=1024,
            ),
            patch("shop.ai_assistant.genai.Client", side_effect=FakeClient),
        ):
            ok_resp = self.client.post(
                "/chatbot/api/",
                data=json.dumps(
                    {
                        "message": "Cây nào không cần CO2?",
                        "history": [{"role": "user", "content": "Xin chào"}],
                    }
                ),
                content_type="application/json",
            )
            self.assertEqual(ok_resp.status_code, 200)
            ok_json = ok_resp.json()
            self.assertTrue(ok_json["success"])
            self.assertEqual(captured_keys, ["KEY_QUOTA_A", "KEY_HEALTHY_B"])
            self.assertTrue(is_gemini_key_on_cooldown("KEY_QUOTA_A"))
            self.assertFalse(is_gemini_key_on_cooldown("KEY_HEALTHY_B"))
            self.assertEqual(captured_gen_cfgs[-1]["max_output_tokens"], 1024)
            self.assertEqual(ok_json["max_output_tokens"], 1024)
            # Bộ lọc hậu xử lý loại bỏ câu hỏi ngược lại khách và giữ + bù đủ 3 gợi ý vai khách hàng
            self.assertEqual(len(ok_json["follow_up_questions"]), 3)
            self.assertEqual(ok_json["follow_up_questions"][0], "Cây này có cần CO2 không?")
            for fq_item in ok_json["follow_up_questions"]:
                self.assertNotIn("của bạn", fq_item.lower())
                self.assertNotIn("bạn dự định", fq_item.lower())
            sanitized_direct = _sanitize_follow_up_questions(
                ["Kích thước bể của bạn là bao nhiêu?", "Bạn dự định trồng loại cây nào?", "Cây này có cần CO2 không?"]
            )
            self.assertEqual(len(sanitized_direct), 3)
            self.assertEqual(sanitized_direct[0], "Cây này có cần CO2 không?")
            # 5b. Khi model 1 gặp 503 high demand nhưng cùng key đó có model dự phòng -> thử tiếp trên chính key đó
            dj_cache.clear()
            captured_503 = []

            class Fake503FallbackClient:
                def __init__(self, api_key, **kwargs):
                    self._api_key = api_key
                    self.interactions = self

                def create(self, **kwargs):
                    captured_503.append((self._api_key, kwargs.get("model")))
                    if kwargs.get("model") == "gemini-3.5-flash-lite":
                        raise RuntimeError("503 service_unavailable: high demand")
                    payload = {
                        "reply": "Đã tự chuyển model dự phòng thành công.",
                        "recommended_product_ids": [self_prod_id],
                    }
                    return SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))

            with (
                override_settings(
                    GEMINI_API_KEY="KEY_OK_A",
                    GEMINI_API_KEYS=["KEY_OK_A", "KEY_OK_B"],
                ),
                patch("shop.ai_assistant.genai.Client", side_effect=Fake503FallbackClient),
            ):
                resp_503 = self.client.post(
                    "/chatbot/api/",
                    data=json.dumps({"message": "Tư vấn giúp mình"}),
                    content_type="application/json",
                )
                self.assertEqual(resp_503.status_code, 200)
                self.assertEqual(captured_503[0][0], captured_503[1][0])
                self.assertFalse(is_gemini_key_on_cooldown(captured_503[0][0]))

            # Chỉ trả thẻ sản phẩm thật có trong DB (ID 999999 bị lọc bỏ)
            self.assertEqual([p["id"] for p in ok_json["products"]], [self.product.id])

        # 6. Hỗ trợ GEMINI_API_BASE_URL (proxy US Vercel) truyền vào HttpOptions.base_url
        dj_cache.clear()
        captured_http_opts = []

        class FakeProxyClient:
            def __init__(self, api_key, http_options=None, **kwargs):
                captured_http_opts.append(http_options)
                self.interactions = self

            def create(self, **kwargs):
                payload = {"reply": "OK qua proxy US", "recommended_product_ids": []}
                return SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))

        with (
            override_settings(
                GEMINI_API_KEY="KEY_PROXY",
                GEMINI_API_KEYS=["KEY_PROXY"],
                GEMINI_API_BASE_URL="https://aquaplant-gemini-proxy.vercel.app",
            ),
            patch("shop.ai_assistant.genai.Client", side_effect=FakeProxyClient),
        ):
            proxy_resp = self.client.post(
                "/chatbot/api/",
                data=json.dumps({"message": "Test proxy"}),
                content_type="application/json",
            )
            self.assertEqual(proxy_resp.status_code, 200)
            self.assertEqual(captured_http_opts[0].base_url, "https://aquaplant-gemini-proxy.vercel.app")

    def test_33_cloudinary_media_storage(self):
        """TC33: Lưu trữ ảnh Cloudinary Object Storage & đọc ảnh LayoutPreset tương thích ngược"""
        from io import BytesIO
        from unittest.mock import patch
        from PIL import Image
        from django.core.files.base import ContentFile
        from shop.storage import CloudinaryMediaStorage

        storage = CloudinaryMediaStorage()
        # 1. File cục bộ sẵn có vẫn trỏ MEDIA_URL bình thường
        self.assertEqual(storage.url("layout_presets/iwagumi.webp"), "/media/layout_presets/iwagumi.webp")

        # 2. Upload, URL, open và delete trên Cloudinary
        buf = BytesIO()
        Image.new("RGB", (32, 32), color=(40, 120, 60)).save(buf, format="PNG")
        img_bytes = buf.getvalue()

        called_urls = []

        class FakeCloudResp:
            def __init__(self, payload=None, content=b""):
                self._payload = payload or {}
                self.content = content

            def raise_for_status(self):
                return None

            def json(self):
                return self._payload

        def fake_post(url, data=None, files=None, timeout=15):
            called_urls.append((url, data))
            if url.endswith("/image/upload"):
                return FakeCloudResp(
                    {
                        "public_id": f"aquaplant/{data['public_id']}",
                        "version": 1764940000,
                        "format": "webp",
                    }
                )
            return FakeCloudResp({"result": "ok"})

        def fake_get(url, timeout=15):
            called_urls.append((url, None))
            return FakeCloudResp(content=img_bytes)

        with (
            override_settings(
                CLOUDINARY_URL="cloudinary://123456:mysecret@mycloud",
                CLOUDINARY_FOLDER="aquaplant",
            ),
            patch("shop.storage.requests.post", side_effect=fake_post),
            patch("shop.storage.requests.get", side_effect=fake_get),
        ):
            stored_name = storage._save("products/gallery/test.png", ContentFile(img_bytes))
            self.assertTrue(stored_name.startswith("cld/v1764940000/aquaplant/"))
            self.assertLessEqual(len(stored_name), 95)
            cloud_url = storage.url(stored_name)
            self.assertTrue(cloud_url.startswith("https://res.cloudinary.com/mycloud/image/upload/v1764940000/"))
            opened = storage._open(stored_name)
            self.assertEqual(opened.read(), img_bytes)
            storage.delete(stored_name)
            self.assertTrue(any(u.endswith("/image/destroy") for u, _ in called_urls))

        # 3. LayoutPreset.get_local_image_bytes đọc qua self.image.open('rb') khi lưu trên cloud
        preset = LayoutPreset.objects.create(
            name="Test Cloud Preset",
            tank_size="60 x 40 x 40 cm",
            tank_width_cm=60,
            style="Iwagumi",
            description="Test",
            total_price=Decimal("200000"),
            image="cld/v1764940000/aquaplant/sample.webp",
        )
        with patch.object(preset.image, "open", return_value=BytesIO(img_bytes)):
            jpeg_bytes = preset.get_local_image_bytes()
            self.assertIsNotNone(jpeg_bytes)
            self.assertTrue(jpeg_bytes.startswith(b"\xff\xd8"))

    def test_34_vietqr_waiting_webhook_sepay_casso_and_redirect(self):
        """TC34: Trang chờ VietQR tự kiểm tra trạng thái, Webhook SePay/Casso đối soát & tự chuyển trang thành công"""
        import json
        from shop.models import PaymentTransaction

        self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 2})
        with override_settings(
            VIETQR_BANK_ID="MB",
            VIETQR_ACCOUNT_NO="0123456789",
            VIETQR_TEMPLATE="qr_only",
            VIETQR_WEBHOOK_SECRET="whsec_test_123",
            VIETQR_ALLOW_DEMO_SIMULATE=True,
        ):
            chk_resp = self.client.post(
                "/checkout/",
                {
                    "customer_name": "Khách VietQR Auto",
                    "email": "",
                    "phone": "0908887776",
                    "shipping_address": "12 Nguyễn Huệ, Q.1, TP.HCM",
                    "payment_method": "vietqr",
                },
            )
            self.assertEqual(chk_resp.status_code, 200)
            self.assertContains(chk_resp, "Đang chờ thanh toán chuyển khoản VietQR")
            order = Order.objects.get(phone="0908887776")
            self.assertEqual(order.payment_status, "unpaid")
            self.assertEqual(order.status, "pending")

            # Phiên khác bị chặn 403 trên API kiểm tra trạng thái
            stranger_client = Client()
            self.assertEqual(stranger_client.get(f"/api/orders/{order.order_code}/payment-status/").status_code, 403)

            # Polling ban đầu trả về unpaid
            poll_1 = self.client.get(f"/api/orders/{order.order_code}/payment-status/")
            self.assertEqual(poll_1.status_code, 200)
            self.assertEqual(poll_1.json()["payment_status"], "unpaid")

            # Webhook sai secret bị 401
            bad_wh = stranger_client.post(
                "/api/webhooks/vietqr/",
                data=json.dumps({"id": 1, "transferAmount": 1000}),
                content_type="application/json",
                HTTP_AUTHORIZATION="Apikey wrong_secret",
            )
            self.assertEqual(bad_wh.status_code, 401)

            # Webhook SePay hợp lệ đối soát đủ tiền -> paid + confirmed
            sepay_payload = {
                "id": 92704,
                "gateway": "MBBank",
                "transferType": "in",
                "transferAmount": int(order.total_amount),
                "content": f"AQUAPLANT {order.order_code}",
            }
            ok_wh = stranger_client.post(
                "/api/webhooks/vietqr/",
                data=json.dumps(sepay_payload),
                content_type="application/json",
                HTTP_AUTHORIZATION="Apikey whsec_test_123",
            )
            self.assertEqual(ok_wh.status_code, 200)
            self.assertEqual(ok_wh.json()["matched"], 1)

            # Gửi trùng cùng mã giao dịch không bị cộng trùng
            dup_wh = stranger_client.post(
                "/api/webhooks/vietqr/",
                data=json.dumps(sepay_payload),
                content_type="application/json",
                HTTP_AUTHORIZATION="Apikey whsec_test_123",
            )
            self.assertEqual(dup_wh.status_code, 200)
            self.assertEqual(dup_wh.json()["processed"], 0)

            order.refresh_from_db()
            self.assertEqual(order.payment_status, "paid")
            self.assertEqual(order.status, "confirmed")
            self.assertEqual(order.paid_amount, order.total_amount)
            self.assertEqual(PaymentTransaction.objects.filter(order=order).count(), 1)

            # Polling chuyển sang paid, trang chờ tự redirect sang trang thành công
            poll_2 = self.client.get(f"/api/orders/{order.order_code}/payment-status/")
            self.assertEqual(poll_2.json()["payment_status"], "paid")
            wait_page = self.client.get(f"/thanh-toan-vietqr/{order.order_code}/")
            self.assertEqual(wait_page.status_code, 302)
            succ_page = self.client.get(f"/don-hang/thanh-cong/{order.order_code}/")
            self.assertEqual(succ_page.status_code, 200)
            self.assertContains(succ_page, "Thanh Toán &amp; Đặt Hàng Thành Công!")

            # Kiểm tra thêm Casso payload (mã đơn không dấu gạch ngang) + nút mô phỏng
            self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 1})
            self.client.post(
                "/checkout/",
                {
                    "customer_name": "Khách Casso",
                    "email": "",
                    "phone": "0907776665",
                    "shipping_address": "45 Lê Duẩn, Q.1, TP.HCM",
                    "payment_method": "vietqr",
                },
            )
            order_casso = Order.objects.get(phone="0907776665")
            compact_code = order_casso.order_code.replace("-", "")
            casso_resp = stranger_client.post(
                "/api/webhooks/vietqr/",
                data=json.dumps(
                    {
                        "error": 0,
                        "data": [
                            {
                                "id": 55501,
                                "description": f"Chuyen khoan {compact_code}",
                                "amount": int(order_casso.total_amount),
                                "bankName": "MB",
                            }
                        ],
                    }
                ),
                content_type="application/json",
                HTTP_SECURE_TOKEN="whsec_test_123",
            )
            self.assertEqual(casso_resp.status_code, 200)
            order_casso.refresh_from_db()
            self.assertEqual(order_casso.payment_status, "paid")

            # Kiểm tra endpoint mô phỏng cho bảo vệ đồ án
            self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 1})
            self.client.post(
                "/checkout/",
                {
                    "customer_name": "Khách Demo Sim",
                    "email": "",
                    "phone": "0906665554",
                    "shipping_address": "88 Pasteur, Q.1, TP.HCM",
                    "payment_method": "vietqr",
                },
            )
            order_sim = Order.objects.get(phone="0906665554")
            sim_resp = self.client.post(f"/api/orders/{order_sim.order_code}/simulate-vietqr/")
            self.assertEqual(sim_resp.status_code, 200)
            order_sim.refresh_from_db()
            self.assertEqual(order_sim.payment_status, "paid")

    def test_35_ghn_shipping_api_dispatch_and_webhook(self):
        """TC35: Tích hợp GHN tính phí ship checkout, tạo vận đơn từ Dashboard & đồng bộ Webhook GHN"""
        import json

        staff_user = User.objects.create_user(username="staff_ghn", password="StaffPassword123!", is_staff=True)
        UserProfile.objects.create(user=staff_user, role="staff")
        # 1. API địa giới và cước phí dự phòng khi chưa gắn token thật (cô lập khỏi .env)
        with override_settings(GHN_API_TOKEN="", GHN_SHOP_ID=""):
            self.assertEqual(self.client.get("/api/shipping/ghn/provinces/").status_code, 200)
            self.assertEqual(self.client.get("/api/shipping/ghn/districts/?province_id=202").status_code, 200)
            self.assertEqual(self.client.get("/api/shipping/ghn/wards/?district_id=1446").status_code, 200)
            self.client.post(f"/add-to-cart/{self.product.id}/", {"quantity": 1})
            fee_resp = self.client.get("/api/shipping/ghn/fee/?district_id=1446&ward_code=20504")
            self.assertEqual(fee_resp.status_code, 200)
            self.assertEqual(fee_resp.json()["fee"], 22000)

            # 2. Checkout chọn Giao Hàng Hỏa Tốc cộng đúng shipping_fee vào total_amount
            chk = self.client.post(
                "/checkout/",
                {
                    "customer_name": "Khách GHN",
                    "email": "",
                    "phone": "0904443332",
                    "shipping_address": "227 Nguyễn Văn Cừ, Q.5, TP.HCM",
                    "payment_method": "cod",
                    "shipping_provider": "ghn",
                    "ghn_district_id": "1446",
                    "ghn_ward_code": "20504",
                },
            )
            self.assertEqual(chk.status_code, 200)
            self.assertContains(chk, "Giao Hàng Hỏa Tốc")
            order = Order.objects.get(phone="0904443332")
            self.assertEqual(order.shipping_provider, "ghn")
            self.assertEqual(order.shipping_fee, Decimal("22000"))
            self.assertEqual(order.total_amount, order.subtotal_amount + Decimal("22000"))

            # 3. Staff/Admin bấm Tạo vận đơn GHN trên Dashboard (chế độ GHN Sandbox Demo)
            self.client.force_login(staff_user)
            disp = self.client.post(f"/staff/order/{order.id}/dispatch-ghn/")
            self.assertEqual(disp.status_code, 302)
            order.refresh_from_db()
            self.assertTrue(order.shipping_tracking_code.startswith("GHN-DEMO-"))
            self.assertEqual(order.status, "shipping")

        # 4. Webhook GHN cập nhật giao thành công
        wh_client = Client()
        with override_settings(GHN_WEBHOOK_SECRET="ghn_sec_999"):
            bad_ghn = wh_client.post(
                "/api/webhooks/shipping/ghn/",
                data=json.dumps({"OrderCode": order.shipping_tracking_code, "Status": "delivered"}),
                content_type="application/json",
                HTTP_X_GHN_SECRET="wrong",
            )
            self.assertEqual(bad_ghn.status_code, 401)

            ok_ghn = wh_client.post(
                "/api/webhooks/shipping/ghn/",
                data=json.dumps({"OrderCode": order.shipping_tracking_code, "Status": "delivered"}),
                content_type="application/json",
                HTTP_X_GHN_SECRET="ghn_sec_999",
            )
            self.assertEqual(ok_ghn.status_code, 200)
            order.refresh_from_db()
            self.assertEqual(order.status, "completed")
            self.assertIn("delivered", order.shipping_status_note)

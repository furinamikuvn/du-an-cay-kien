# 🌿 AQUAPLANT - MÃ NGUỒN CHÍNH THỨC (`aquaplant/`)

> **Đồ án môn học:** Nhập môn Công nghệ thông tin — Xây dựng Website Bán Hàng Thực Vật Thủy Sinh  
> **Đơn vị thực hiện:** Nhóm lớp `26CTT2` — Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM  
> **Giảng viên hướng dẫn:** Tiết Gia Hồng  
> **Website chạy thử trực tuyến:** [https://du-an-cay-kien.onrender.com/](https://du-an-cay-kien.onrender.com/)  
> **Kho mã nguồn GitHub:** [https://github.com/furinamikuvn/du-an-cay-kien](https://github.com/furinamikuvn/du-an-cay-kien)  
> **Frontend:** HTML5, Vanilla JavaScript, Tailwind CSS v3 biên dịch tĩnh (~41 KB), ảnh WebP  
> **Backend (Core Tech Stack):** **100% Python (3.12) + Django Framework (mô hình MVT)**  
> **Cơ sở dữ liệu & Cache:** SQLite 3 (local) / PostgreSQL SSL (Render) + DatabaseCache (`aquaplant_cache_table`) / RedisCache  
> **Thư viện Python bổ trợ & Dịch vụ ngoài:** Gunicorn, WhiteNoise, `psycopg[binary]`, `dj-database-url`, `python-dotenv`, Pillow, `google-genai`, Pydantic, Requests

---

## 📋 MỤC LỤC
1. [Kiến trúc công nghệ & Phân tách thư viện bổ trợ](#1-kiến-trúc-công-nghệ--phân-tách-thư-viện-bổ-trợ)
2. [Yêu cầu hệ thống tiên quyết](#2-yêu-cầu-hệ-thống-tiên-quyết)
3. [Hướng dẫn cài đặt & khởi chạy từ thư mục `aquaplant/`](#3-hướng-dẫn-cài-đặt--khởi-chạy-từ-thư-mục-aquaplant)
4. [Biến môi trường cấu hình](#4-biến-môi-trường-cấu-hình)
5. [Tài khoản thử nghiệm & quy tắc bảo mật](#5-tài-khoản-thử-nghiệm--quy-tắc-bảo-mật)
6. [Cấu trúc mã nguồn trong `aquaplant/`](#6-cấu-trúc-mã-nguồn-trong-aquaplant)
7. [Các tính năng đã cài đặt](#7-các-tính-năng-đã-cài-đặt)
8. [Kiểm thử tự động & Quy chuẩn mã hóa](#8-kiểm-thử-tự-động--quy-chuẩn-mã-hóa)
9. [Triển khai trên Render](#9-triển-khai-trên-render)
10. [Xử lý lỗi thường gặp](#10-xử-lý-lỗi-thường-gặp)
11. [Nguồn gốc tài nguyên hình ảnh & Bản quyền](#11-nguồn-gốc-tài-nguyên-hình-ảnh--bản-quyền)

---

## 1. KIẾN TRÚC CÔNG NGHỆ & PHÂN TÁCH THƯ VIỆN BỔ TRỢ

Về mặt **ngôn ngữ và Framework cốt lõi**, toàn bộ Backend của dự án được xây dựng bằng **100% Python + Django Framework** (mô hình MVT), không thay đổi nền tảng công nghệ so với đề xuất nghiên cứu ban đầu. 9 gói còn lại trong `requirements.txt` là **các thư viện Python bổ trợ (`pip install`)** gắn vào Django theo 3 nhóm:

1. **Nhóm vận hành đám mây Render & kết nối CSDL:**
   * `gunicorn`: Máy chủ WSGI chạy ứng dụng Python đa tiến trình trên Production (thay cho `manage.py runserver` chỉ dùng lúc thử nghiệm cục bộ).
   * `whitenoise`: Tự nén và phục vụ tệp tĩnh CSS/JS/ảnh trực tiếp trên Render.
   * `psycopg[binary]` & `dj-database-url`: Cầu nối kết nối PostgreSQL qua SSL trên đám mây (ở máy cá nhân vẫn dùng SQLite 3 tích hợp sẵn trong Python).
   * `python-dotenv`: Nạp biến môi trường từ `.env` để không lưu bí mật trong mã nguồn.
2. **Nhóm xử lý ảnh chuẩn của Django:**
   * `Pillow`: Thư viện xử lý ảnh bắt buộc đối với `ImageField` trong Django để kiểm định định dạng ảnh tải lên và chuyển đổi sang `.webp`.
3. **Nhóm giao tiếp API phụ trợ (Trợ lý AI & Email OTP):**
   * `google-genai`, `pydantic`, `requests`: Gửi ảnh phân tích tới Gemini/Agnes AI, kiểm tra cấu trúc JSON trả về và gọi HTTP tới Webhook gửi thư OTP.

---

## 2. YÊU CẦU HỆ THỐNG TIÊN QUYẾT

| Công cụ | Phiên bản yêu cầu | Cách kiểm tra |
|---|---|---|
| **Python** | 3.10 trở lên *(Production dùng `3.12.7`)* | `python --version` hoặc `python3 --version` |
| **Git** | 2.30 trở lên | `git --version` |
| **Trình duyệt web** | Chrome, Edge hoặc Firefox bản mới nhất | Đã cài sẵn trên máy |

---

## 3. HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY TỪ THƯ MỤC `aquaplant/`

### Bước 1: Sao chép mã nguồn và chuyển vào `aquaplant/`
```bash
git clone https://github.com/furinamikuvn/du-an-cay-kien.git
cd du-an-cay-kien/aquaplant
```

### Bước 2: Tạo và kích hoạt môi trường ảo (`venv`)
* **Windows (PowerShell):**
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  ```
* **macOS / Linux:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

### Bước 3: Cài đặt thư viện
```bash
pip install -r requirements.txt
# Tùy chọn nếu chạy kiểm tra định dạng & lint cục bộ:
pip install -r requirements-dev.txt
```

### Bước 4: Khởi tạo CSDL, bảng Cache và dữ liệu mẫu
```bash
python manage.py migrate
python manage.py createcachetable
python seed_data.py
```

### Bước 5: Bật máy chủ phát triển
```bash
python manage.py runserver 8080
```
Các đường dẫn truy cập nhanh:
* **Trang chủ cửa hàng:** `http://127.0.0.1:8080/`
* **Trợ lý AI quét góc bàn & chọn cây:** `http://127.0.0.1:8080/tro-ly-chon-cay/`
* **Tính số lượng cây theo đáy bể:** `http://127.0.0.1:8080/tinh-so-luong-cay/`
* **Combo 10 bố cục hồ mẫu:** `http://127.0.0.1:8080/bo-cuc-mau/`
* **Giỏ hàng & áp mã ưu đãi:** `http://127.0.0.1:8080/cart/` (hoặc `/gio-hang/`)
* **Đặt hàng COD / VietQR:** `http://127.0.0.1:8080/checkout/`
* **Tra cứu đơn hàng 2 yếu tố:** `http://127.0.0.1:8080/tra-cuu-don-hang/`
* **Cẩm nang thủy sinh (8 bài có nguồn):** `http://127.0.0.1:8080/cam-nang/`
* **Chatbot Tư Vấn AI:** `http://127.0.0.1:8080/chatbot/`
* **Bảng điều hành kho FIFO (Staff/Admin):** `http://127.0.0.1:8080/staff/dashboard/`
* **Django Admin & Dashboard Xanh-Trắng:** `http://127.0.0.1:8080/admin/` và `http://127.0.0.1:8080/admin/dashboard/`

---

## 4. BIẾN MÔI TRƯỜNG CẤU HÌNH

| Nhóm biến | Tên biến chính | Ý nghĩa |
|---|---|---|
| **Hệ thống & CSDL** | `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `REDIS_URL` | Khóa phiên Django, gỡ lỗi, PostgreSQL SSL và Redis tùy chọn |
| **Mật khẩu Production** | `ADMIN_PASSWORD`, `STAFF_PASSWORD` | Bắt buộc (`>= 8` ký tự, không dùng mật khẩu yếu) khi chạy trên Render |
| **Trợ lý AI & Chatbot** | `GEMINI_API_KEY`, `GEMINI_API_KEYS`, `GEMINI_API_BASE_URL`, `AGNES_API_KEY`, `GEMINI_VISION_MODEL`, `GEMINI_CHAT_MODEL`, `GEMINI_CHAT_FALLBACK_MODEL`, `GEMINI_CHAT_MAX_OUTPUT_TOKENS`, `AI_SCAN_DAILY_CAP`, `AI_RENDER_DAILY_CAP` | Quét ảnh góc bàn, ghép ảnh phối cảnh bể & Chatbot tư vấn AI xoay tua API key (hỗ trợ proxy `GEMINI_API_BASE_URL`) |
| **Email OTP 6 số** | `EMAIL_WEBHOOK_URL`, `EMAIL_WEBHOOK_SECRET`, `RESEND_API_KEY`, `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gửi OTP & link đặt lại mật khẩu qua Webhook HTTPS, Resend API hoặc SMTP |
| **Thanh toán & Liên hệ** | `VIETQR_BANK_ID`, `VIETQR_ACCOUNT_NO`, `VIETQR_ACCOUNT_NAME`, `VIETQR_TEMPLATE`, `SHOP_ZALO_URL`, `SHOP_HOTLINE` | Sinh mã VietQR `qr_only` và cấu hình nút tròn Zalo/Hotline (`1900-3667`) |

---

## 5. TÀI KHOẢN THỬ NGHIỆM & QUY TẮC BẢO MẬT

| Loại tài khoản | Tên đăng nhập | Mật khẩu cục bộ (`DEBUG=True`) | Quyền hạn |
|---|---|---|---|
| **Quản trị viên (Admin)** | `admin` | `admin123` *(chỉ tạo khi chạy local)* | Quản trị toàn bộ Django Admin (`/admin/`), `/staff/dashboard/`, đơn hàng và lô kho |
| **Nhân viên kho (Staff)** | `nhanvien` | `nhanvien123` *(chỉ tạo khi chạy local)* | Mở `/staff/dashboard/`, đổi trạng thái đơn, giám sát lô cách ly FIFO, in phiếu đóng gói |
| **Khách hàng mẫu** | `khachhang` | `123456` *(chỉ tạo khi chạy local)* | Đặt hàng, cập nhật hồ sơ, xem `/don-hang-cua-toi/`, gửi đánh giá sản phẩm |

> 🔒 **Quy tắc Production:** Khi `RENDER` tồn tại trong biến môi trường, `seed_data.py` sẽ báo lỗi nếu `ADMIN_PASSWORD` hoặc `STAFF_PASSWORD` bị bỏ trống hoặc thuộc danh sách mật khẩu yếu. Không lưu bất kỳ bí mật, API key hay số tài khoản thực nào vào mã nguồn.

---

## 6. CẤU TRÚC MÃ NGUỒN TRONG `aquaplant/`

```text
aquaplant/
├── config/
│   ├── settings.py              # Cấu hình CSDL 2 chế độ, DatabaseCache/Redis, CSP, AI, Mail, VietQR
│   ├── urls.py                  # Định tuyến gốc, Django Admin, phục vụ media an toàn
│   └── wsgi.py                  # WSGI entry point cho Gunicorn
├── shop/
│   ├── models.py                # 14 bảng CSDL (UserProfile, Category, Product, ProductImage, ProductVariant, InventoryLot, Coupon, LayoutPreset, LayoutPresetItem, Order, OrderItem, ProductReview, Article kèm source_name/source_url, AIUsageLog)
│   ├── views.py                 # Trang chủ (30 sản phẩm / 6 danh mục), chi tiết cây, giỏ hàng, coupon, thanh toán COD/VietQR, tra cứu đơn, auth & OTP
│   ├── views_extras.py          # Trợ lý chọn cây & AI, Chatbot AI, tính số lượng cây, 10 bố cục mẫu, cẩm nang, chính sách, kho FIFO
│   ├── ai_assistant.py          # Pipeline Gemini Multimodal, Agnes AI, Chatbot tư vấn từ CSDL (xoay tua key, proxy GEMINI_API_BASE_URL, lọc gợi ý vai khách), khóa hạn mức AIUsageLog
│   ├── inventory.py             # Xuất kho FIFO theo lô khỏe mạnh, bỏ qua lô cách ly/hết hạn, hoàn kho khi hủy đơn
│   ├── mailer.py                # Gửi email 3 kênh: Webhook HTTPS -> Resend API -> SMTP
│   ├── security.py              # SecurityHeadersMiddleware (CSP không unsafe-inline), xác thực IP proxy, Rate Limit, kiểm định ảnh Pillow, lọc HTML chính sách
│   ├── signals.py               # Giữ nguyên phiên quét AI cho khách vãng lai sau khi đăng nhập
│   ├── forms.py                 # CheckoutForm (Email tùy chọn, chuẩn hóa SĐT VN), Register/Profile/Review forms
│   ├── admin.py                 # Việt hóa Django Admin cho 12 model chính + inline, giao diện Xanh-Trắng
│   ├── context_processors.py    # Cung cấp số lượng giỏ hàng, vai trò người dùng, Zalo URL & Hotline toàn cục
│   ├── urls.py                  # Bản đồ URL tiếng Việt & alias tiếng Anh
│   ├── migrations/              # 10 tệp di trú CSDL (0001 -> 0010)
│   └── tests.py                 # Bộ kiểm thử tự động 32 kịch bản (TC01 -> TC32)
├── templates/
│   ├── 404.html / 500.html      # Trang báo lỗi tùy biến theo giao diện AquaPlant
│   ├── admin/                   # 5 tệp giao diện cổng quản trị Admin Xanh-Trắng (/admin/ & /admin/dashboard/)
│   └── shop/                    # 24 tệp giao diện HTML (gồm chatbot.html, đã gỡ faq.html)
├── static/
│   ├── css/tailwind.css         # Tailwind CSS v3 biên dịch tĩnh (~41 KB)
│   ├── css/admin_theme.css      # Giao diện Admin & Kho vận tông Xanh-Trắng (~24 KB)
│   ├── js/app.js                # Logic cửa hàng, giỏ hàng, chọn VietQR/COD, sao chép mã
│   ├── js/chatbot.js            # Giao diện Chatbot AI (popup nổi & /chatbot/), khung gợi ý yêu cầu cho AI, đồng bộ sessionStorage
│   ├── js/plant_assistant.js    # Tải ảnh góc bàn, vẽ khung đặt bể, thanh kéo so sánh trước/sau
│   └── images/*.webp            # Ảnh thực vật thủy sinh tối ưu định dạng WebP
├── media/                       # Ảnh 10 bố cục mẫu & album ảnh sản phẩm (WebP)
├── build.sh / render.yaml       # Kịch bản triển khai tự động lên Render
├── seed_data.py                 # Khởi tạo dữ liệu mẫu & kiểm tra độ mạnh mật khẩu Production
├── pyproject.toml / .flake8     # Cấu hình Black & Flake8 (max-line-length = 120)
├── manage.py                    # Tệp điều khiển Django CLI
├── requirements.txt             # Django + 9 thư viện Python bổ trợ
└── requirements-dev.txt         # Công cụ phát triển (black, flake8, autopep8)
```

---

## 7. CÁC TÍNH NĂNG ĐÃ CÀI ĐẶT

1. **Danh mục, tìm kiếm & lọc sinh thái (`/`):** Tìm kiếm theo tên thường và tên khoa học, lọc theo vị trí trồng (`Tiền cảnh`, `Trung cảnh`, `Hậu cảnh`, `Gắn giá thể`), nhu cầu CO2 và sắp xếp theo giá thực tế sau khuyến mãi.
2. **Chi tiết cây & hồ sơ sinh học 8 chỉ số (`/san-pham/<slug>/`):** Album ảnh chụp thực tế, chọn biến thể quy cách cập nhật giá/tồn kho tức thì, 3 thẻ nội dung kỹ thuật và đánh giá 1–5 sao (giới hạn 5 lượt/10 phút).
3. **Trợ lý AI quét góc bàn & ghép phối cảnh (`/tro-ly-chon-cay/`):** Lọc 4 trục thông số hồ không cần AI và quét ảnh góc bàn (tối đa 5 MB, kiểm định định dạng bằng Pillow) qua Gemini Multimodal để gợi ý bể + cây thật từ kho, sau đó ghép ảnh phối cảnh bằng Agnes AI / Gemini Image có thanh kéo so sánh trước/sau và khóa hạn mức nguyên tử trong `AIUsageLog`.
4. **Tính số lượng cây & 10 combo bố cục mẫu (`/tinh-so-luong-cay/`, `/bo-cuc-mau/`):** Tính số cốc cây hoặc bao phân nền từ kích thước vùng trồng (`1`–`1000` cm, chặn tràn số `NaN`/`Infinity`) kèm nút thêm giỏ 1 chạm; trang combo cho phép tích/bỏ từng cây để cập nhật tổng tiền động.
5. **Giỏ hàng hai chế độ & mã giảm giá (`/cart/`, `/apply-coupon/`):** Hỗ trợ cả sản phẩm mặc định (`product_id`) và biến thể (`product_id:variant_id`) trong session, kiểm tra tồn kho thực tế và xác thực hạn dùng/lượt dùng của `Coupon`.
6. **Đặt hàng tinh gọn COD / VietQR & trừ kho FIFO (`/checkout/`):** Không bắt buộc đăng nhập hay nhập Email, chuẩn hóa SĐT VN; bọc giao dịch trong `transaction.atomic` + khóa `select_for_update` theo `(product.id, variant.id)`, xuất kho từ lô `InventoryLot` khỏe mạnh cũ nhất và bỏ qua lô cách ly/hết hạn. Đơn VietQR hiển thị mã QR chuẩn `qr_only` tự điền số tiền & mã đơn kèm hộp cảnh báo đồ án (ẩn số tài khoản & tên người nhận).
7. **Tra cứu đơn hàng bảo mật 2 yếu tố (`/tra-cuu-don-hang/`):** Phân quyền chủ đơn / staff / admin; khách không đăng nhập xem lại tối đa 10 đơn trong phiên hiện tại hoặc nhập đồng thời `Mã đơn (HD-...) + Số điện thoại` khi đổi thiết bị.
8. **Tài khoản & khôi phục mật khẩu OTP 6 số (`/dang-ky/`, `/quen-mat-khau/`):** OTP 6 số băm SHA-256 + muối trong Cache thời hạn cố định 10 phút (tự hủy sau 5 lần sai, chặn đặt lại qua email với staff/admin), gửi qua Webhook HTTPS / Resend API / SMTP.
9. **Chatbot Tư Vấn AI & Cẩm nang thủy sinh (`/chatbot/`, `/cam-nang/`):** Trang `/chatbot/` và popup chat trong cụm nút "Hỗ trợ" thu gọn góc phải (cùng Zalo và Hotline `1900-3667`) tư vấn trực tiếp từ dữ liệu kho, tự động xoay tua API key, có khung gợi ý yêu cầu/câu hỏi cho AI ở vai khách hàng; **8 bài viết Cẩm nang thủy sinh** chuyên sâu kèm nguồn tham khảo (`Aquasabi Aquascaping Wiki`, `The 2Hr Aquarist`, `Tropica Aquarium Plants`) và 4 trang chính sách được lọc sạch HTML chống XSS.
10. **Tách biệt cổng Quản trị Xanh-Trắng & Kho FIFO (`/staff/dashboard/`, `/admin/`, `/admin/dashboard/`):** Tách biệt tuyệt đối xác thực/giao diện Khách hàng (`/dang-nhap/`) với cổng Quản trị Xanh-Trắng; thống kê doanh thu, cảnh báo lô cách ly úng lá, cảnh báo tồn kho thấp/cận hạn, cập nhật trạng thái đơn (tự hoàn kho khi hủy, khóa chuyển ngược), in phiếu đóng gói giờ UTC+7 và quản trị trực quan toàn bộ bảng dữ liệu.
11. **Bảo mật đa tầng:** `SecurityHeadersMiddleware` (CSP Storefront loại bỏ `unsafe-inline`, CSP Admin riêng, `X-Frame-Options: DENY`), trích xuất IP tin cậy sau proxy chống giả mạo `X-Forwarded-For`, giới hạn tần suất trên 10 tuyến đường nhạy cảm.

---

## 8. KIỂM THỬ TỰ ĐỘNG & QUY CHUẨN MÃ HÓA

### 1. Chạy kiểm thử tự động (32 Test Cases)
```bash
python manage.py check
python manage.py test shop.tests
```
Bộ kiểm thử duy nhất tại `shop/tests.py` gồm **32 kịch bản (`TC01` – `TC32`)** bao quát đầy đủ nghiệp vụ bán hàng, kho FIFO, AI Mock API, Chatbot AI xoay tua key, xác thực OTP 6 số, VietQR `qr_only`, tra cứu 2 yếu tố, phân quyền, CSP và giới hạn tần suất.

### 2. Định dạng và kiểm tra lỗi tĩnh Python
```bash
python -m black --check .
python -m flake8 --count .
```
Cấu hình trong `pyproject.toml` và `.flake8` với độ dài dòng tối đa `120` ký tự, chuẩn thụt lề 4 khoảng trắng (`PEP 8`), Backend đặt tên `snake_case` / `PascalCase` / `UPPER_CASE`, Frontend dùng `camelCase` cho JS và `kebab-case` cho URL/thuộc tính dữ liệu.

---

## 9. TRIỂN KHAI TRÊN RENDER

Cấu hình triển khai nằm tại `render.yaml` và `build.sh`:
* **Root Directory:** `aquaplant`
* **Build Command:** `./build.sh` (cài `requirements.txt`, chạy `collectstatic`, `migrate`, `createcachetable` và `seed_data.py`).
* **Start Command:** `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`.
* Phục vụ tệp tĩnh qua **WhiteNoise** (`CompressedStaticFilesStorage`).

---

## 10. XỬ LÝ LỖI THƯỜNG GẶP

* **`Activate.ps1 cannot be loaded because running scripts is disabled`:** Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` rồi kích hoạt lại `.\venv\Scripts\Activate.ps1`.
* **`Error: That port is already in use`:** Đổi sang cổng khác, ví dụ `python manage.py runserver 8088`.
* **`No module named django`:** Kích hoạt đúng môi trường `venv` và chạy lại `pip install -r requirements.txt`.
* **`no such table: aquaplant_cache_table`:** Chạy `python manage.py createcachetable` trước khi chạy server hoặc test.

---

## 11. NGUỒN GỐC TÀI NGUYÊN HÌNH ẢNH & BẢN QUYỀN

Toàn bộ ảnh gốc cây thủy sinh và bố cục hồ trong `static/images/` & `media/` được tuyển chọn từ nguồn mở **Wikimedia Commons** (Creative Commons / Public Domain) và chuyển đổi tối ưu sang **WebP**:

| Tệp WebP | Đối tượng / Loài cây | Nguồn Wikimedia Commons | Tác giả | Giấy phép |
| :--- | :--- | :--- | :--- | :--- |
| `anubias_nana.webp` | Cây Ráy Nana (*Anubias barteri var. nana*) | [File:Anubias barteri var. nana.jpg](https://commons.wikimedia.org/wiki/File:Anubias_barteri_var._nana.jpg) | Abhik.Mazumdar.73 | CC BY 4.0 |
| `rotala_hra.webp` | Cây Vảy Ốc Siêu Đỏ (*Rotala rotundifolia*) | [File:Rotala rotundifolia.jpg](https://commons.wikimedia.org/wiki/File:Rotala_rotundifolia.jpg) | Vinayaraj | CC BY-SA 3.0 |
| `monte_carlo.webp` | Cây Trân Châu Ngọc Trai (*Micranthemum umbrosum*) | [File:Micranthemum umbrosum (J.F. Gmel.) S.F. Blake (9714579961).jpg](https://commons.wikimedia.org/wiki/File:Micranthemum_umbrosum_(J.F._Gmel.)_S.F._Blake_(9714579961).jpg) | Alex Popovkin | CC BY 2.0 |
| `cryptocoryne_brown.webp` | Cây Tiêu Thảo Nâu (*Cryptocoryne wendtii*) | [File:-Cryptocoryne wendtii- from Tropica farm.JPG](https://commons.wikimedia.org/wiki/File:-Cryptocoryne_wendtii-_from_Tropica_farm.JPG) | S. Tanaka | Public Domain |
| `aquasoil.webp` | Phân Nền Thủy Sinh Đất Nung (Akadama Soil) | [File:Akadama wet 2.jpg](https://commons.wikimedia.org/wiki/File:Akadama_wet_2.jpg) | Globalist1789 | Public Domain |
| `iwagumi_60cm.webp` | Bố Cục Đá Iwagumi (Mini-Landschaft Aquascape) | [File:Aquascaping-minilandschaft-lennart.jpg](https://commons.wikimedia.org/wiki/File:Aquascaping-minilandschaft-lennart.jpg) | Lennart Jähnk | CC BY-SA 4.0 |
| `nature_wood_90cm.webp` | Bố Cục Rừng Lũa Tự Nhiên (Nature Style Aquascape) | [File:Nature style aquascape.png](https://commons.wikimedia.org/wiki/File:Nature_style_aquascape.png) | Duc Viet Bui | CC BY-SA 4.0 |

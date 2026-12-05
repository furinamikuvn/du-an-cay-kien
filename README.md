# 🌿 AQUAPLANT - HỆ THỐNG THƯƠNG MẠI ĐIỆN TỬ CÂY CẢNH & THỦY SINH

> **Đồ án môn học:** Nhập môn Công nghệ thông tin — Xây dựng Website Bán Hàng Thực Vật Thủy Sinh  
> **Đơn vị thực hiện:** Nhóm lớp `26CTT2` — Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM  
> **Giảng viên hướng dẫn:** Tiết Gia Hồng  
> **Website chạy thử trực tuyến:** [https://du-an-cay-kien.onrender.com/](https://du-an-cay-kien.onrender.com/)  
> **Kho mã nguồn GitHub:** [https://github.com/furinamikuvn/du-an-cay-kien](https://github.com/furinamikuvn/du-an-cay-kien)  
> **Frontend:** HTML5, Vanilla JavaScript, Tailwind CSS v3 biên dịch tĩnh (~41 KB), ảnh tối ưu WebP  
> **Backend (Core Tech Stack):** **100% Python (3.12) + Django Framework (mô hình MVT)**  
> **Cơ sở dữ liệu & Cache:** SQLite 3 (cục bộ) / PostgreSQL SSL (Render) + DatabaseCache (`aquaplant_cache_table`) / RedisCache  
> **Thư viện Python bổ trợ & Dịch vụ ngoài:** Gunicorn, WhiteNoise, `psycopg[binary]`, `dj-database-url`, `python-dotenv`, Pillow, `google-genai`, Pydantic, Requests

> 📌 **Lưu ý quan trọng về thư mục mã nguồn:** Toàn bộ mã nguồn chính thức đang vận hành trên Production (`Render`) và kiểm thử hiện tại nằm trong thư mục **`aquaplant/`**. Các thư mục/tệp ở gốc repo (`docs/`, `demo_pages/`...) chỉ phục vụ tài liệu tham khảo và minh họa giao diện ban đầu.

---

## 📋 MỤC LỤC
1. [Kiến trúc công nghệ & Phân tách thư viện bổ trợ](#1-kiến-trúc-công-nghệ--phân-tách-thư-viện-bổ-trợ)
2. [Yêu cầu hệ thống tiên quyết](#2-yêu-cầu-hệ-thống-tiên-quyết)
3. [Hướng dẫn cài đặt & chạy cục bộ](#3-hướng-dẫn-cài-đặt--chạy-cục-bộ)
4. [Biến môi trường cấu hình](#4-biến-môi-trường-cấu-hình)
5. [Tài khoản thử nghiệm & quy tắc bảo mật](#5-tài-khoản-thử-nghiệm--quy-tắc-bảo-mật)
6. [Cấu trúc mã nguồn thực tế (`aquaplant/`)](#6-cấu-trúc-mã-nguồn-thực-tế-aquaplant)
7. [Các tính năng đã cài đặt](#7-các-tính-năng-đã-cài-đặt)
8. [Kiểm thử tự động & Quy chuẩn mã hóa](#8-kiểm-thử-tự-động--quy-chuẩn-mã-hóa)
9. [Triển khai trên Render](#9-triển-khai-trên-render)
10. [Xử lý lỗi thường gặp](#10-xử-lý-lỗi-thường-gặp)
11. [Nguồn gốc tài nguyên hình ảnh & Bản quyền](#11-nguồn-gốc-tài-nguyên-hình-ảnh--bản-quyền)

---

## 1. KIẾN TRÚC CÔNG NGHỆ & PHÂN TÁCH THƯ VIỆN BỔ TRỢ

Về mặt **ngôn ngữ và Framework cốt lõi**, hệ thống sử dụng **100% Python + Django Framework** theo mô hình **MVT (Model - View - Template)**, giữ nguyên định hướng công nghệ ban đầu. 9 gói còn lại trong `aquaplant/requirements.txt` không phải framework web mới mà là **các thư viện Python bổ trợ (`pip install`)** gắn thêm vào Django để chạy tính năng và triển khai thực tế:

1. **Nhóm bắt buộc khi đưa Django lên mạng (Render):**
   * `gunicorn`: Máy chủ WSGI chạy ứng dụng Python đa tiến trình trên môi trường thật (thay cho `manage.py runserver` vốn chỉ dùng lúc phát triển cục bộ).
   * `whitenoise`: Giúp Django tự nén (Gzip/Brotli) và phục vụ tệp tĩnh CSS/JS/ảnh trực tiếp trên Render.
   * `psycopg[binary]` và `dj-database-url`: Cầu nối giúp Django kết nối với cơ sở dữ liệu **PostgreSQL** qua SSL trên đám mây (khi chạy dưới máy cá nhân vẫn dùng **SQLite 3** có sẵn trong Python).
   * `python-dotenv`: Đọc tệp `.env` để tách mật khẩu và API key khỏi mã nguồn.
2. **Nhóm xử lý ảnh chuẩn của Django:**
   * `Pillow`: Thư viện xử lý ảnh của Python — điều kiện bắt buộc của kiểu `ImageField` trong Django để tải ảnh sản phẩm, kiểm định tệp hợp lệ và tối ưu sang `.webp`.
3. **Nhóm gọi API phụ trợ (Trợ lý AI & gửi mail OTP):**
   * `google-genai`, `pydantic`, `requests`: Các thư viện Python dùng để gửi ảnh sang Gemini/Agnes AI, kiểm tra chặt cấu trúc JSON trả về (`pydantic`) và gọi HTTP tới Webhook gửi thư OTP (`requests`).

---

## 2. YÊU CẦU HỆ THỐNG TIÊN QUYẾT

| Công cụ | Phiên bản yêu cầu | Cách kiểm tra |
|---|---|---|
| **Python** | 3.10 trở lên *(Production dùng `3.12.7`)* | `python --version` hoặc `python3 --version` |
| **Git** | 2.30 trở lên | `git --version` |
| **Trình duyệt web** | Chrome, Edge hoặc Firefox bản mới nhất | Đã cài sẵn trên máy |

> 💡 **Lưu ý trên Windows:** Khi cài Python, nhớ tích **"Add python.exe to PATH"**.

---

## 3. HƯỚNG DẪN CÀI ĐẶT & CHẠY CỤC BỘ

### Bước 1: Sao chép mã nguồn và đi vào thư mục `aquaplant/`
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

### Bước 3: Cài đặt thư viện phụ thuộc
```bash
pip install -r requirements.txt
```
Nếu cần chạy định dạng mã nguồn và kiểm lỗi tĩnh (`black`, `flake8`):
```bash
pip install -r requirements-dev.txt
```

### Bước 4: Khởi tạo CSDL, bảng Cache và nạp dữ liệu mẫu
```bash
python manage.py migrate
python manage.py createcachetable
python seed_data.py
```
Kịch bản `seed_data.py` tự động tạo 6 danh mục, 30 sản phẩm cây thủy sinh & phụ kiện kèm ảnh album, biến thể quy cách đóng gói, lô tồn kho FIFO (gồm cả lô cách ly mẫu), 10 bộ bố cục hồ mẫu, 8 bài viết Cẩm nang thủy sinh (kèm nguồn tham khảo), mã ưu đãi (`AQUA2026`, `FREESHIP`), đơn hàng mẫu `HD-20261108-8888` và tài khoản thử nghiệm cục bộ.

### Bước 5: Khởi chạy máy chủ phát triển
```bash
python manage.py runserver 8080
```
Các đường dẫn chính để truy cập:
* **Trang chủ cửa hàng:** `http://127.0.0.1:8080/`
* **Trợ lý chọn cây & AI quét góc bàn:** `http://127.0.0.1:8080/tro-ly-chon-cay/`
* **Công cụ tính số lượng cây theo đáy bể:** `http://127.0.0.1:8080/tinh-so-luong-cay/`
* **Bộ sưu tập 10 combo bố cục hồ mẫu:** `http://127.0.0.1:8080/bo-cuc-mau/`
* **Giỏ hàng & áp mã giảm giá:** `http://127.0.0.1:8080/cart/` (hoặc `/gio-hang/`)
* **Đặt hàng (COD / VietQR):** `http://127.0.0.1:8080/checkout/`
* **Tra cứu tiến độ đơn hàng:** `http://127.0.0.1:8080/tra-cuu-don-hang/`
* **Cẩm nang thủy sinh (8 bài có nguồn):** `http://127.0.0.1:8080/cam-nang/`
* **Chatbot Tư Vấn AI:** `http://127.0.0.1:8080/chatbot/`
* **Bảng điều hành kho vận FIFO (Staff/Admin):** `http://127.0.0.1:8080/staff/dashboard/`
* **Trang quản trị Django Admin & Dashboard Xanh-Trắng:** `http://127.0.0.1:8080/admin/` và `http://127.0.0.1:8080/admin/dashboard/`

---

## 4. BIẾN MÔI TRƯỜNG CẤU HÌNH

Hệ thống đọc cấu hình qua biến môi trường (hỗ trợ tệp `.env` ở máy cá nhân qua `python-dotenv`, không commit `.env` lên Git):

| Nhóm biến | Tên biến chính | Ý nghĩa |
|---|---|---|
| **Hệ thống & CSDL** | `SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `REDIS_URL` | Khóa phiên, bật/tắt gỡ lỗi, kết nối PostgreSQL SSL và Redis nếu có |
| **Tài khoản Production** | `ADMIN_PASSWORD`, `STAFF_PASSWORD` | Bắt buộc (`>= 8` ký tự, khác mật khẩu yếu) khi `RENDER=True` |
| **Trợ lý AI & Chatbot** | `GEMINI_API_KEY`, `GEMINI_API_KEYS`, `GEMINI_API_BASE_URL`, `AGNES_API_KEY`, `GEMINI_VISION_MODEL`, `GEMINI_CHAT_MODEL`, `GEMINI_CHAT_FALLBACK_MODEL`, `GEMINI_CHAT_MAX_OUTPUT_TOKENS`, `AI_SCAN_DAILY_CAP`, `AI_RENDER_DAILY_CAP` | Quét ảnh góc bàn, ghép phối cảnh bể và Chatbot tư vấn AI xoay tua API key (hỗ trợ proxy US `GEMINI_API_BASE_URL`) |
| **Email OTP 6 số** | `EMAIL_WEBHOOK_URL`, `EMAIL_WEBHOOK_SECRET`, `RESEND_API_KEY`, `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Gửi OTP & link đặt lại mật khẩu qua 3 kênh (ưu tiên Webhook HTTPS -> Resend -> SMTP) |
| **Thanh toán & Liên hệ** | `VIETQR_BANK_ID`, `VIETQR_ACCOUNT_NO`, `VIETQR_ACCOUNT_NAME`, `VIETQR_TEMPLATE`, `SHOP_ZALO_URL`, `SHOP_HOTLINE` | Sinh mã VietQR chuẩn `qr_only` và cấu hình nút tròn nổi Zalo/Hotline (`1900-3667`) |

---

## 5. TÀI KHOẢN THỬ NGHIỆM & QUY TẮC BẢO MẬT

| Loại tài khoản | Tên đăng nhập | Mật khẩu cục bộ (`DEBUG=True`) | Phạm vi quyền |
|---|---|---|---|
| **Quản trị viên (Admin)** | `admin` | `admin123` *(chỉ tạo ở máy local)* | Truy cập toàn bộ Django Admin (`/admin/`), `/staff/dashboard/`, mọi đơn hàng và lô kho |
| **Nhân viên kho (Staff)** | `nhanvien` | `nhanvien123` *(chỉ tạo ở máy local)* | Truy cập `/staff/dashboard/`, cập nhật trạng thái đơn, giám sát lô cách ly FIFO, in phiếu đóng gói |
| **Khách hàng mẫu** | `khachhang` | `123456` *(chỉ tạo ở máy local)* | Mua hàng, lưu hồ sơ, xem lịch sử `/don-hang-cua-toi/`, đánh giá sản phẩm |

> 🔒 **Quy tắc Production (`RENDER`):** Khi triển khai lên Render, `seed_data.py` **từ chối** khởi tạo mật khẩu yếu mặc định (`admin123`, `nhanvien123`) nếu chưa cấu hình `ADMIN_PASSWORD` và `STAFF_PASSWORD` đủ mạnh. Tuyệt đối không đưa mật khẩu thực hoặc API key lên GitHub.

---

## 6. CẤU TRÚC MÃ NGUỒN THỰC TẾ (`aquaplant/`)

```text
du-an-cay-kien/
├── render.yaml                      # Cấu hình Render ở gốc repo (rootDir: aquaplant)
└── aquaplant/                       # Mã nguồn chính đang chạy Production & Test
    ├── config/
    │   ├── settings.py              # Cấu hình Django, SQLite/PostgreSQL SSL, DatabaseCache/Redis, CSP, AI, Mail, VietQR
    │   ├── urls.py                  # Định tuyến gốc, Django Admin, phục vụ media an toàn
    │   └── wsgi.py                  # WSGI entry point cho Gunicorn
    ├── shop/
    │   ├── models.py                # 14 bảng CSDL (UserProfile, Category, Product, ProductImage, ProductVariant, InventoryLot, Coupon, LayoutPreset, LayoutPresetItem, Order, OrderItem, ProductReview, Article kèm source_name/source_url, AIUsageLog)
    │   ├── views.py                 # Trang chủ (30 sản phẩm / 6 danh mục), chi tiết cây, giỏ hàng, coupon, thanh toán COD/VietQR, tra cứu đơn, auth & OTP 6 số
    │   ├── views_extras.py          # Trợ lý chọn cây & AI, Chatbot AI, tính số lượng cây, 10 combo bố cục, cẩm nang, chính sách, kho FIFO
    │   ├── ai_assistant.py          # Pipeline Gemini Multimodal, Agnes AI, Chatbot tư vấn từ CSDL (xoay tua key, proxy GEMINI_API_BASE_URL, bộ lọc gợi ý vai khách hàng), khóa hạn mức nguyên tử AIUsageLog
    │   ├── inventory.py             # Xuất kho FIFO theo lô khỏe mạnh, bỏ qua lô cách ly/hết hạn, hoàn kho khi hủy đơn
    │   ├── mailer.py                # Gửi email 3 kênh: Webhook HTTPS -> Resend API -> SMTP
    │   ├── security.py              # SecurityHeadersMiddleware (CSP không unsafe-inline), xác thực IP sau proxy, Rate Limit, kiểm định ảnh Pillow, lọc HTML chính sách
    │   ├── signals.py               # Giữ lại phiên quét AI của khách vãng lai sau khi đăng nhập
    │   ├── forms.py                 # Kiểm tra dữ liệu đầu vào (CheckoutForm không bắt buộc Email, chuẩn hóa SĐT VN, Register/Profile/Review)
    │   ├── admin.py                 # Việt hóa Django Admin cho 12 model chính + inline ảnh/biến thể/lô/mục đơn, giao diện Xanh-Trắng
    │   ├── context_processors.py    # Cung cấp số lượng giỏ hàng, vai trò người dùng, Zalo URL và Hotline toàn cục
    │   ├── urls.py                  # Bản đồ định tuyến đầy đủ tiếng Việt & alias tiếng Anh
    │   ├── migrations/              # 10 tệp di trú CSDL (0001 -> 0010)
    │   └── tests.py                 # Bộ kiểm thử tự động 32 kịch bản (TC01 -> TC32)
    ├── templates/
    │   ├── 404.html / 500.html      # Trang báo lỗi tùy biến theo nhận diện AquaPlant
    │   ├── admin/                   # 5 tệp giao diện cổng quản trị Admin Xanh-Trắng (/admin/ & /admin/dashboard/)
    │   └── shop/                    # 24 tệp giao diện HTML (gồm chatbot.html, đã gỡ faq.html)
    ├── static/
    │   ├── css/tailwind.css         # Tailwind CSS v3 biên dịch tĩnh sẵn (~41 KB)
    │   ├── css/admin_theme.css      # Giao diện Admin & Kho vận tông Xanh-Trắng (~24 KB)
    │   ├── js/app.js                # Tương tác cửa hàng, giỏ hàng, chọn VietQR/COD, sao chép mã
    │   ├── js/chatbot.js            # Giao diện Chatbot AI (popup nổi & /chatbot/), khung gợi ý yêu cầu cho AI, đồng bộ sessionStorage
    │   ├── js/plant_assistant.js    # Tải ảnh góc bàn, vẽ khung chọn bể, thanh trượt so sánh trước/sau
    │   └── images/*.webp            # Ảnh thực vật thủy sinh tối ưu định dạng WebP
    ├── media/                       # Ảnh 10 bố cục mẫu & album chi tiết sản phẩm (WebP)
    ├── build.sh / render.yaml       # Kịch bản build, migrate, createcachetable, collectstatic & deploy Render
    ├── seed_data.py                 # Khởi tạo dữ liệu mẫu & bảo vệ mật khẩu trên Production
    ├── pyproject.toml / .flake8     # Chuẩn Black & Flake8 (max-line-length = 120)
    ├── requirements.txt             # Django + 9 thư viện Python bổ trợ
    └── requirements-dev.txt         # Công cụ phát triển (black, flake8, autopep8)
```

---

## 7. CÁC TÍNH NĂNG ĐÃ CÀI ĐẶT

1. **Danh mục, tìm kiếm & lọc sinh thái (`/`):** Lọc theo danh mục, từ khóa tên thường/tên khoa học, vị trí trồng (`Tiền cảnh`, `Trung cảnh`, `Hậu cảnh`, `Gắn giá thể`), nhu cầu CO2 và sắp xếp theo giá thực tế sau khuyến mãi.
2. **Chi tiết cây & hồ sơ sinh học 8 chỉ số (`/san-pham/<slug>/`):** Album ảnh chụp thực tế, chọn biến thể quy cách cập nhật giá/tồn kho tức thì, 3 thẻ nội dung (Mô tả kỹ thuật, Hướng dẫn cắm, Nhân giống) và đánh giá 1–5 sao (giới hạn 5 lượt/10 phút).
3. **Trợ lý AI quét ảnh góc bàn & ghép phối cảnh (`/tro-ly-chon-cay/`):** Chế độ lọc 4 trục thông số hồ không cần AI và chế độ tải ảnh góc bàn (tối đa 5 MB, kiểm định định dạng bằng Pillow) gọi Gemini Vision gợi ý kích thước bể + cây thật từ kho, sau đó đăng nhập để ghép ảnh bể lên chính ảnh bàn qua Agnes AI / Gemini Image có thanh kéo so sánh trước/sau và khóa hạn mức ngày/tháng.
4. **Tính số lượng cây & 10 combo bố cục mẫu (`/tinh-so-luong-cay/`, `/bo-cuc-mau/`):** Tính số cốc cây hoặc bao phân nền từ kích thước vùng trồng (`1`–`1000` cm, chặn tràn số) kèm thêm giỏ 1 chạm; trang combo hỗ trợ bỏ tích từng cây để cập nhật tổng tiền động.
5. **Giỏ hàng hai chế độ & mã giảm giá (`/cart/`, `/apply-coupon/`):** Hỗ trợ sản phẩm mặc định và biến thể `product_id:variant_id` trong session, kiểm tra tồn kho, áp mã `Coupon` theo ngày hiệu lực, đơn tối thiểu, tổng lượt dùng và lượt dùng/người dùng.
6. **Đặt hàng tinh gọn COD / VietQR & trừ kho FIFO (`/checkout/`):** Không bắt buộc đăng nhập hay nhập Email, chuẩn hóa SĐT Việt Nam; khóa giao dịch `transaction.atomic` + `select_for_update` theo thứ tự `(product.id, variant.id)` và trừ từng lô `InventoryLot` khỏe mạnh cũ nhất trước, bỏ qua lô đang cách ly/hết hạn. Nếu chọn VietQR sẽ hiển thị mã QR chuẩn `qr_only` tự điền số tiền & mã đơn kèm khung cảnh báo đồ án (ẩn số tài khoản & tên người nhận).
7. **Tra cứu đơn hàng bảo mật 2 yếu tố (`/tra-cuu-don-hang/`):** Quản trị/nhân viên xem mọi đơn; thành viên xem đơn của mình; khách không đăng nhập tự xem lại tối đa 10 đơn trong phiên hiện tại hoặc nhập đồng thời `Mã đơn (HD-...) + Số điện thoại` khi dùng thiết bị khác.
8. **Tài khoản & khôi phục mật khẩu OTP 6 số (`/dang-ky/`, `/quen-mat-khau/`):** Kiểm tra trùng email không phân biệt hoa thường, OTP 6 số băm SHA-256 + muối trong Cache thời hạn cố định 10 phút (tự hủy sau 5 lần sai, chặn admin/staff đặt lại qua email), gửi qua 3 kênh Webhook HTTPS / Resend / SMTP.
9. **Chatbot Tư Vấn AI & Cẩm nang thủy sinh (`/chatbot/`, `/cam-nang/`):** Trang `/chatbot/` và popup chat trong cụm nút "Hỗ trợ" thu gọn góc phải (cùng Zalo và Hotline `1900-3667`) tư vấn trực tiếp từ dữ liệu kho, tự động xoay tua API key, có khung gợi ý yêu cầu/câu hỏi cho AI ở vai khách hàng; **8 bài viết Cẩm nang thủy sinh** chuyên sâu kèm nguồn tham khảo (`Aquasabi Aquascaping Wiki`, `The 2Hr Aquarist`, `Tropica Aquarium Plants`) và 4 trang chính sách được lọc sạch HTML chống XSS.
10. **Tách biệt cổng Quản trị Xanh-Trắng & Kho FIFO (`/staff/dashboard/`, `/admin/`, `/admin/dashboard/`):** Tách biệt tuyệt đối xác thực/giao diện Khách hàng (`/dang-nhap/`) với cổng Quản trị Xanh-Trắng; theo dõi doanh thu, cảnh báo lô cách ly úng lá, cảnh báo sắp hết hàng/cận hạn, cập nhật trạng thái đơn (tự hoàn kho khi hủy đơn, khóa chuyển ngược), in phiếu đóng gói giờ UTC+7 và quản trị trực quan toàn bộ bảng dữ liệu.
11. **Bảo mật đa tầng:** `SecurityHeadersMiddleware` tách riêng CSP cho Storefront (không `unsafe-inline`) và Admin, chống clickjacking, trích xuất IP tin cậy sau proxy chống giả mạo `X-Forwarded-For`, giới hạn tần suất (Rate Limiting) trên 10 tuyến đường nhạy cảm.

---

## 8. KIỂM THỬ TỰ ĐỘNG & QUY CHUẨN MÃ HÓA

Chạy toàn bộ kiểm thử trong thư mục `aquaplant/`:

```bash
cd aquaplant
python manage.py check
python manage.py test shop.tests
```

* **Bộ kiểm thử `shop/tests.py`:** Gồm **32 kịch bản (`TC01` – `TC32`)** bao quát đầy đủ nghiệp vụ và bảo mật toàn hệ thống.
* **Kiểm tra định dạng & lỗi tĩnh Python:**
  ```bash
  python -m black --check .
  python -m flake8 --count .
  ```
  *(Cấu hình trong `pyproject.toml` và `.flake8` với độ dài dòng tối đa `120` ký tự).*

---

## 9. TRIỂN KHAI TRÊN RENDER

Cấu hình chuẩn nằm trong `render.yaml` (`rootDir: aquaplant`), `aquaplant/render.yaml` và `aquaplant/build.sh`:
* **Root Directory:** `aquaplant`
* **Build Command:** `./build.sh` (`pip install -r requirements.txt` -> `collectstatic` -> `migrate` -> `createcachetable` -> `python seed_data.py`).
* **Start Command:** `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`.
* Phục vụ tệp tĩnh qua **WhiteNoise** (`CompressedStaticFilesStorage`).

---

## 10. XỬ LÝ LỖI THƯỜNG GẶP

* **PowerShell báo lỗi không chạy được `Activate.ps1`:** Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` rồi kích hoạt lại `.\venv\Scripts\Activate.ps1`.
* **Cổng `8080` hoặc `8000` đang bị chiếm:** Đổi sang cổng khác, ví dụ `python manage.py runserver 8088`.
* **Lỗi `No module named django`:** Kích hoạt đúng `venv` trong `aquaplant/` và chạy lại `pip install -r requirements.txt`.
* **Lỗi `no such table: aquaplant_cache_table`:** Chạy `python manage.py createcachetable` trước khi bật server.

---

## 11. NGUỒN GỐC TÀI NGUYÊN HÌNH ẢNH & BẢN QUYỀN

Toàn bộ ảnh gốc cây thủy sinh và bố cục mẫu được tuyển chọn từ nguồn mở **Wikimedia Commons** (Creative Commons / Public Domain) và đã được chuyển đổi tối ưu sang định dạng **WebP** trong `aquaplant/static/images/` & `aquaplant/media/`:

| Tệp WebP | Đối tượng / Loài cây | Nguồn Wikimedia Commons | Tác giả | Giấy phép |
| :--- | :--- | :--- | :--- | :--- |
| `anubias_nana.webp` | Cây Ráy Nana (*Anubias barteri var. nana*) | [File:Anubias barteri var. nana.jpg](https://commons.wikimedia.org/wiki/File:Anubias_barteri_var._nana.jpg) | Abhik.Mazumdar.73 | CC BY 4.0 |
| `rotala_hra.webp` | Cây Vảy Ốc Siêu Đỏ (*Rotala rotundifolia*) | [File:Rotala rotundifolia.jpg](https://commons.wikimedia.org/wiki/File:Rotala_rotundifolia.jpg) | Vinayaraj | CC BY-SA 3.0 |
| `monte_carlo.webp` | Cây Trân Châu Ngọc Trai (*Micranthemum umbrosum*) | [File:Micranthemum umbrosum (J.F. Gmel.) S.F. Blake (9714579961).jpg](https://commons.wikimedia.org/wiki/File:Micranthemum_umbrosum_(J.F._Gmel.)_S.F._Blake_(9714579961).jpg) | Alex Popovkin | CC BY 2.0 |
| `cryptocoryne_brown.webp` | Cây Tiêu Thảo Nâu (*Cryptocoryne wendtii*) | [File:-Cryptocoryne wendtii- from Tropica farm.JPG](https://commons.wikimedia.org/wiki/File:-Cryptocoryne_wendtii-_from_Tropica_farm.JPG) | S. Tanaka | Public Domain |
| `aquasoil.webp` | Phân Nền Thủy Sinh Đất Nung (Akadama Soil) | [File:Akadama wet 2.jpg](https://commons.wikimedia.org/wiki/File:Akadama_wet_2.jpg) | Globalist1789 | Public Domain |
| `iwagumi_60cm.webp` | Bố Cục Đá Iwagumi (Mini-Landschaft Aquascape) | [File:Aquascaping-minilandschaft-lennart.jpg](https://commons.wikimedia.org/wiki/File:Aquascaping-minilandschaft-lennart.jpg) | Lennart Jähnk | CC BY-SA 4.0 |
| `nature_wood_90cm.webp` | Bố Cục Rừng Lũa Tự Nhiên (Nature Style Aquascape) | [File:Nature style aquascape.png](https://commons.wikimedia.org/wiki/File:Nature_style_aquascape.png) | Duc Viet Bui | CC BY-SA 4.0 |

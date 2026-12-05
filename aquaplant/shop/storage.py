"""
Lưu trữ tệp Media trên Cloudinary Object Storage (tương thích ngược với tệp cục bộ sẵn có).

Cơ chế:
- Tệp mới tải lên khi Cloudinary được cấu hình sẽ upload qua REST API ký SHA-1 bằng `requests`
  và lưu tên dạng ngắn `cld/<version>/<public_id>.<ext>` (đảm bảo vừa mọi ImageField max_length=100).
- Các tệp media đóng gói sẵn trong repo (`layout_presets/...`, `products/gallery/...`) không bắt đầu
  bằng `cld/` vẫn tự động trả URL qua `MEDIA_URL` hoặc mở file từ `MEDIA_ROOT`.
"""

import hashlib
import os
import posixpath
import secrets
import time
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, Storage
from django.utils.deconstruct import deconstructible


def parse_cloudinary_config():
    """Trích xuất (cloud_name, api_key, api_secret, folder) từ CLOUDINARY_URL hoặc các biến rời."""
    folder = (getattr(settings, "CLOUDINARY_FOLDER", "aquaplant") or "aquaplant").strip().strip("/")
    raw_url = (getattr(settings, "CLOUDINARY_URL", "") or "").strip()
    if raw_url.startswith("cloudinary://"):
        parsed = urlparse(raw_url)
        cloud_name = (parsed.hostname or "").strip()
        api_key = (parsed.username or "").strip()
        api_secret = (parsed.password or "").strip()
        if cloud_name and api_key and api_secret:
            return cloud_name, api_key, api_secret, folder

    cloud_name = (getattr(settings, "CLOUDINARY_CLOUD_NAME", "") or "").strip()
    api_key = (getattr(settings, "CLOUDINARY_API_KEY", "") or "").strip()
    api_secret = (getattr(settings, "CLOUDINARY_API_SECRET", "") or "").strip()
    return cloud_name, api_key, api_secret, folder


def is_cloudinary_configured():
    cloud_name, api_key, api_secret, _ = parse_cloudinary_config()
    return bool(cloud_name and api_key and api_secret)


def _sign_params(params, api_secret):
    """Tạo chữ ký SHA-1 chuẩn Cloudinary Upload/Destroy API."""
    filtered = sorted((k, str(v)) for k, v in params.items() if v not in (None, ""))
    to_sign = "&".join(f"{k}={v}" for k, v in filtered) + api_secret
    return hashlib.sha1(to_sign.encode("utf-8")).hexdigest()


@deconstructible
class CloudinaryMediaStorage(Storage):
    """Django Storage backend lưu tệp ảnh tải lên mới lên Cloudinary, fallback đọc tệp cục bộ sẵn có."""

    def __init__(self):
        self._local = FileSystemStorage(
            location=getattr(settings, "MEDIA_ROOT", None),
            base_url=getattr(settings, "MEDIA_URL", "/media/"),
        )

    def _is_cloud_name(self, name):
        return bool(name and str(name).startswith("cld/"))

    def _strip_cloud_prefix(self, name):
        # Format lưu DB: cld/v123456/aquaplant/abc.webp -> (version='v123456', public_with_ext='aquaplant/abc.webp')
        raw = str(name or "").lstrip("/")
        if raw.startswith("cld/"):
            raw = raw[4:]
        parts = raw.split("/", 1)
        if len(parts) == 2 and parts[0].startswith("v") and parts[0][1:].isdigit():
            return parts[0], parts[1]
        return "", raw

    def _public_id_from_name(self, name):
        _, rel = self._strip_cloud_prefix(name)
        stem, _ = posixpath.splitext(rel)
        return stem

    def _save(self, name, content):
        cloud_name, api_key, api_secret, folder = parse_cloudinary_config()
        if not (cloud_name and api_key and api_secret):
            return self._local._save(name, content)

        if hasattr(content, "seek"):
            content.seek(0)
        file_bytes = content.read()

        clean_name = name.replace("\\", "/")
        base_stem = posixpath.splitext(posixpath.basename(clean_name))[0][:24] or "media"
        ext = posixpath.splitext(clean_name)[1].lower() or ".webp"
        short_id = f"{base_stem}_{secrets.token_hex(4)}"
        timestamp = int(time.time())
        sign_payload = {
            "folder": folder,
            "public_id": short_id,
            "timestamp": timestamp,
        }
        signature = _sign_params(sign_payload, api_secret)

        upload_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload"
        resp = requests.post(
            upload_url,
            data={
                "api_key": api_key,
                "timestamp": str(timestamp),
                "folder": folder,
                "public_id": short_id,
                "signature": signature,
            },
            files={"file": (f"{short_id}{ext}", file_bytes)},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()

        public_id = data.get("public_id") or (f"{folder}/{short_id}" if folder else short_id)
        version = data.get("version")
        fmt = (data.get("format") or ext.lstrip(".") or "webp").strip(".")
        ver_part = f"v{version}/" if version else ""
        stored_name = f"cld/{ver_part}{public_id}.{fmt}"
        if len(stored_name) > 95:
            stored_name = stored_name[:95]
        return stored_name

    def url(self, name):
        if not self._is_cloud_name(name):
            return self._local.url(name)
        cloud_name, _, _, _ = parse_cloudinary_config()
        if not cloud_name:
            return self._local.url(name)
        version, rel = self._strip_cloud_prefix(name)
        ver_seg = f"{version}/" if version else ""
        return f"https://res.cloudinary.com/{cloud_name}/image/upload/{ver_seg}{rel}"

    def exists(self, name):
        if self._is_cloud_name(name):
            return False
        return self._local.exists(name)

    def _open(self, name, mode="rb"):
        if not self._is_cloud_name(name):
            return self._local._open(name, mode)
        resp = requests.get(self.url(name), timeout=15)
        resp.raise_for_status()
        return ContentFile(resp.content, name=os.path.basename(name))

    def delete(self, name):
        if not self._is_cloud_name(name):
            self._local.delete(name)
            return
        cloud_name, api_key, api_secret, _ = parse_cloudinary_config()
        if not (cloud_name and api_key and api_secret):
            return
        public_id = self._public_id_from_name(name)
        if not public_id:
            return
        timestamp = int(time.time())
        signature = _sign_params({"public_id": public_id, "timestamp": timestamp}, api_secret)
        destroy_url = f"https://api.cloudinary.com/v1_1/{cloud_name}/image/destroy"
        try:
            requests.post(
                destroy_url,
                data={
                    "api_key": api_key,
                    "timestamp": str(timestamp),
                    "public_id": public_id,
                    "signature": signature,
                },
                timeout=10,
            )
        except requests.RequestException:
            pass

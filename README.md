# Paw Pantry

Website bán đồ ăn cho chó mèo, xây dựng trên Flask, Flask-WTF và SQLite.

## Chạy trên Windows

Mở PowerShell tại thư mục `flasky\flasky7`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m flask --app paw_pantry.py db upgrade
python -m flask --app paw_pantry.py seed-shop
python -m flask --app paw_pantry.py run --debug
```

Mở `http://127.0.0.1:5000`. Nếu PowerShell không cho phép kích hoạt môi trường ảo, thay `python` bằng `.\.venv\Scripts\python.exe`.

## Tài khoản quản trị

Sau khi cập nhật database, tạo tài khoản quản trị bằng lời nhắc bảo mật trong terminal:

```powershell
python -m flask --app paw_pantry.py create-admin
```

Nhập tên đăng nhập và mật khẩu. Sau đó mở `http://127.0.0.1:5000/admin/dang-nhap`.

Trang quản trị cho phép:

- Thêm, sửa và xóa sản phẩm; đường dẫn hình ảnh có thể là URL nguồn `http://` hoặc `https://`.
- Nhập giá bằng VND, ví dụ `289000` hoặc `289.000`; cửa hàng tự định dạng số tiền.
- Quản lý hồ sơ khách hàng. Khách đặt hàng được tự động lưu và đơn hàng được liên kết với hồ sơ tương ứng.
- Xem đơn hàng và cập nhật trạng thái xử lý.

Khi triển khai production, cần đặt `SECRET_KEY` mạnh qua biến môi trường và phục vụ website qua HTTPS.

## Kiểm thử

```powershell
python -m flask --app paw_pantry.py test
```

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

## API sản phẩm

Endpoint `GET /api/san-pham` trả danh sách sản phẩm ở định dạng JSON. Phản hồi có dạng:

```json
{
  "count": 1,
  "products": [
    {
      "id": 1,
      "slug": "hat-gao-lut-ca-hoi",
      "name": "Hạt gạo lứt cá hồi",
      "category": "Chó",
      "description": "Mô tả sản phẩm",
      "price": 289000,
      "old_price": null,
      "image": "https://example.com/product.jpg",
      "badge": null,
      "rating": 5.0,
      "stock": 10,
      "featured": true
    }
  ]
}
```

Giá được trả về dưới dạng số nguyên VND. Endpoint chỉ đọc và không yêu cầu đăng nhập.

## Triển khai trên Render

Repository có file `render.yaml` để tạo web service trên Render. Trong Render, chọn **New + > Blueprint** và kết nối repository này. Blueprint sẽ cài dependencies, chạy migration và seed sản phẩm khi deploy, sau đó khởi chạy ứng dụng bằng Gunicorn.

SQLite được lưu trên persistent disk đã khai báo trong Blueprint để dữ liệu đơn hàng không bị mất khi deploy lại. Gói Render Starter và dung lượng persistent disk có phí; kiểm tra giá hiện hành trước khi xác nhận tạo service. `SECRET_KEY` được Render sinh tự động.

Khi triển khai production, cần đặt `SECRET_KEY` mạnh qua biến môi trường và phục vụ website qua HTTPS.

## Kiểm thử

```powershell
python -m flask --app paw_pantry.py test
```

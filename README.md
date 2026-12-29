# ShiftSync

ShiftSync giúp cửa hàng xếp ca theo lịch học của nhân viên. Nhân viên gửi giờ rảnh
qua liên kết, không cần tài khoản. Quản lý có thể khóa ca, xếp lại, xem cảnh báo
thiếu người và chia sẻ lịch đã chốt qua ảnh PNG hoặc văn bản.

## Kiến trúc

```mermaid
flowchart LR
    Browser[Trình duyệt] --> Web[Next.js]
    Web --> API[FastAPI]
    API <--> DB[(PostgreSQL 17)]
    API -->|Gửi tác vụ| Queue[(Redis 7)]
    Queue --> Worker[RQ Worker + OR-Tools]
    Worker <-->|Đọc lịch rảnh, lưu phân ca| DB
```

## Chạy local bằng Docker Compose

Cài Docker với Compose v2. Tại thư mục gốc, nếu chưa có `.env`, sao chép
`.env.example` thành `.env`. Đặt `POSTGRES_PASSWORD` và `SECRET_KEY` thành hai
chuỗi hex ngẫu nhiên khác nhau, mỗi chuỗi 64 ký tự. Giữ nguyên các URL mặc định.

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec api alembic upgrade head
```

Mở [ShiftSync](http://127.0.0.1:3000/login) để tạo tài khoản và cửa hàng.
Xem [Swagger UI](http://127.0.0.1:8000/docs) hoặc [kiểm tra API](http://127.0.0.1:8000/health).

Dừng bằng `docker compose down` để giữ dữ liệu PostgreSQL.
Trước khi nâng cấp, sao lưu cơ sở dữ liệu bằng `pg_dump`. Nếu cần quay lại,
dừng dịch vụ, chọn commit ổn định trước đó và dựng lại bằng Compose.
Nếu schema không tương thích, khôi phục bản sao lưu tương ứng trước khi chạy ứng dụng.

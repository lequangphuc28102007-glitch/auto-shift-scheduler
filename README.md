# ShiftSync

ShiftSync giúp quản lý cửa hàng xếp ca tuần theo lịch học của nhân viên.
Nhân viên mở liên kết từ Zalo để đăng ký mà không cần tài khoản. Quản lý
có thể khóa ca, xem cảnh báo thiếu người và chia sẻ lịch đã chốt.

## Công nghệ

| Thành phần | Công nghệ |
| --- | --- |
| Web | Next.js, TypeScript, Node.js 24, pnpm |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL 17 |
| Xếp lịch | Redis 7, RQ, Google OR-Tools CP-SAT |
| Triển khai và kiểm tra | Docker Compose, GitHub Actions, Ruff, pytest, ESLint, Gitleaks |

## Chạy nhanh bằng Docker Compose

Cài Docker với Compose v2. Mở PowerShell tại thư mục gốc và tạo `.env`
từ [cấu hình mẫu](.env.example) nếu chưa có.

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
```

Trong `.env` mới, đặt `POSTGRES_PASSWORD` và `SECRET_KEY` thành hai chuỗi
hex ngẫu nhiên khác nhau, mỗi chuỗi 64 ký tự. Giữ nguyên các URL mặc định.
Có thể để trống cấu hình Telegram.

```powershell
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec api alembic upgrade head
```

Mở [ShiftSync](http://127.0.0.1:3000/login) để tạo tài khoản và cửa hàng.
Xem [Swagger UI](http://127.0.0.1:8000/docs) hoặc [trạng thái API](http://127.0.0.1:8000/health).

Dùng `docker compose down` để dừng dịch vụ và giữ dữ liệu. Trước khi nâng cấp,
sao lưu PostgreSQL bằng `pg_dump`. Nếu quay về phiên bản cũ, dựng lại dịch vụ
từ commit ổn định và khôi phục bản sao lưu khi lược đồ không tương thích.

## Kiểm tra mã nguồn

Chạy từ thư mục gốc với Python 3.12, uv, Node.js 24 và pnpm 11.25.0.
Các lệnh dưới đây tương ứng với [quy trình CI](.github/workflows/ci.yml).

```powershell
Push-Location backend
uv sync --frozen
uv run --frozen ruff check .
uv run --frozen pytest -q
Pop-Location

Push-Location frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm build
Pop-Location
```

Để chạy đủ kiểm thử tích hợp, đặt `TEST_DATABASE_URL` trỏ tới PostgreSQL 17
riêng đã chạy migration và `TEST_REDIS_URL` trỏ tới Redis 7 riêng trước khi chạy
pytest. Nếu thiếu biến tương ứng, pytest bỏ qua các bài cần dịch vụ đó.

## Tài liệu

- [AGENTS.md](AGENTS.md) hướng dẫn AI làm việc trong repo.
- [Đặc tả ShiftSync](docs/SRS_ShiftSync.md) mô tả yêu cầu, kiến trúc, dữ liệu và tiêu chí nghiệm thu.

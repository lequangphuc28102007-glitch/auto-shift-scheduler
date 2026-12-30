# ShiftSync — Hướng dẫn cho AI

Đọc [đặc tả](docs/SRS_ShiftSync.md) và yêu cầu hiện tại trước khi sửa.
Đối chiếu tiêu chí nghiệm thu trên Trello nếu có thẻ được giao.

## Cấu trúc thư mục

| Đường dẫn | Trách nhiệm |
| --- | --- |
| `backend/app/api/`, `backend/app/schemas/` | Router FastAPI và dữ liệu yêu cầu, phản hồi |
| `backend/app/core/`, `backend/app/models/`, `backend/alembic/` | Cấu hình, xác thực, kết nối, ORM và migration |
| `backend/app/services/`, `backend/app/worker.py` | Nghiệp vụ và tác vụ RQ. Giữ `solver.py` độc lập với DB |
| `backend/tests/` | Kiểm thử solver, API, mô hình dữ liệu và luồng xếp lịch |
| `frontend/src/app/` | Trang quản lý `/dashboard` và đăng ký công khai `/s/[token]` |
| `frontend/src/components/`, `lib/`, `types/` | Giao diện, hàm gọi API và kiểu dữ liệu trong `frontend/src/` |

## Bảo mật và phân quyền

- Xác minh quyền sở hữu cửa hàng rồi lọc theo `workspace_id` tại API, worker và khi xuất lịch. Trả `403` hoặc `404` khi truy cập chéo.
- Với liên kết công khai, xác định lịch và cửa hàng từ `share_token`. Kiểm tra trạng thái, `deadline_at` và mã sửa tại máy chủ theo thao tác.
- Đọc bí mật từ biến môi trường. Không đưa `.env`, token, liên kết đăng ký hoặc mã sửa vào Git, log hay báo cáo lỗi.
- Băm mật khẩu và mã sửa bằng Argon2. Duy trì giới hạn tần suất nộp lịch và gọi `/solve`, giới hạn nguồn CORS và quét Gitleaks.

## Lệnh kiểm tra

Xem [README](README.md) để chuẩn bị môi trường và dịch vụ kiểm thử riêng.

| Thư mục | Lệnh |
| --- | --- |
| Gốc repo | `docker compose config --quiet` |
| `backend/` | `uv run --frozen ruff check .` và `uv run --frozen pytest -q` |
| `frontend/` | `pnpm lint` và `pnpm build` |

## Quy trình làm việc

1. Giới hạn thay đổi theo yêu cầu. Hỏi trước khi thêm thư viện nặng ngoài stack.
2. Cập nhật kiểm thử liên quan. Với API, thử truy cập chéo, token sai và sửa quá hạn. Với solver, kiểm tra từng ràng buộc cứng. Với trang đăng ký, thử thao tác chạm trên màn hình nhỏ.
3. Chạy các kiểm tra phù hợp. Báo file đã đổi, kết quả và phần chưa kiểm tra kèm lý do để người dùng duyệt diff trước khi commit.

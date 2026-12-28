# ShiftSync — Hướng dẫn cho Codex

ShiftSync giúp nhiều cửa hàng xếp ca tuần theo lịch học của nhân viên. Đọc [đặc tả ShiftSync](srs_shiftsync.md) và yêu cầu hiện tại trước khi sửa. Nếu có thẻ Trello, đối chiếu tiêu chí nghiệm thu của thẻ. Thư mục dự án hiện chưa có bản xuất Trello hay mã nguồn.

## Phạm vi MVP

- Quản lý đăng nhập bằng JWT, cấu hình cửa hàng, múi giờ và mẫu ca, mở đăng ký tuần, chạy xếp lịch, sửa và khóa ca. Khi chốt lịch, hỗ trợ xuất PNG và sao chép văn bản để gửi Zalo.
- Lịch tuần chuyển qua `collecting` → `processing` → `draft` → `published`. Xử lý ngày và hạn đăng ký theo múi giờ cửa hàng.
- Nhân viên mở `/s/[token]` từ Zalo trên điện thoại, không cần tài khoản. Cho phép nhập tên, `target_hours`, `max_hours` và chọn `free`, `preferred` hoặc `busy_hard`. Kiểm tra mã sửa và `deadline_at` ở máy chủ khi sửa đăng ký.
- Xuất Excel thuộc V2. Chấm công GPS, tính lương, ứng dụng di động gốc và bot đổi ca nằm ngoài MVP.

## Stack theo đặc tả

- **API và dữ liệu** — Python 3.12, FastAPI, SQLAlchemy ORM, Alembic, PostgreSQL 17.
- **Xếp lịch** — Redis 7 và RQ chạy tác vụ nền. Worker giải bằng Google OR-Tools CP-SAT.
- **Web** — Next.js, TypeScript, xuất PNG phía trình duyệt bằng `html-to-image` hoặc Canvas API.
- **Quy ước triển khai dự kiến** — Pydantic Settings, ESLint strict, Docker Compose (`postgres`, `redis`, `api`, `worker`, `web`) và GitHub Actions (`ci.yml`). Kiểm tra cấu hình thực tế khi có mã nguồn.

## Cấu trúc dự kiến

- `backend/app/core/`: `config.py`, `security.py`, `database.py`.
- `backend/app/models/`: 7 mô-đun ORM (`user`, `workspace`, `shift_template`, `schedule`, `availability`, `assignment`, `solver_job`).
- `backend/app/schemas/`: Pydantic request/response DTOs.
- `backend/app/api/`: FastAPI routers (`auth`, `workspaces`, `schedules`, `public`).
- `backend/app/services/`: `solver.py` (OR-Tools), `queue.py` (Redis/RQ).
- `backend/app/worker.py`: RQ Worker chạy ngầm tác vụ xếp lịch.
- `backend/tests/`: `test_solver.py` (unit test lõi), `test_api.py` (integration test).
- `frontend/src/app/`: `/login`, `/dashboard`, `/dashboard/settings`, `/dashboard/schedules/[id]`, `/s/[token]`.
- `frontend/src/components/`: `AvailabilityGrid.tsx`, `ScheduleBoard.tsx`, `ExportPngButton.tsx`.

Tên bảng theo SRS gồm `users`, `workspaces`, `shift_templates`, `schedules`, `availabilities`, `assignments` và `solver_jobs`. Router xử lý HTTP, service xử lý nghiệp vụ và solver, lớp dữ liệu truy cập DB.

## Bảo mật và phân quyền

- Kiểm tra quyền theo `workspace_id` cho mọi thao tác nghiệp vụ, kể cả tác vụ nền và xuất lịch. Trả `403` hoặc `404` khi truy cập chéo. Với đường dẫn công khai, xác định lịch và workspace từ `share_token` hợp lệ.
- Đọc `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL` qua biến môi trường. Không ghi bí mật, token hoặc mã sửa vào mã nguồn hay log.
- Băm mật khẩu bằng bcrypt hoặc Argon2. Giới hạn tần suất nộp lịch và gọi `/solve`, giới hạn nguồn CORS và quét bí mật bằng Gitleaks.

## Xếp lịch và kiểm thử (FR-06 đến FR-08)

- Giữ nguyên ô `is_locked`. Không xếp vào `busy_hard`, chồng giờ hoặc vượt `max_hours`. Viết kiểm thử riêng cho từng ràng buộc cứng.
- Ưu tiên đủ người, bám sát `target_hours`, thưởng `preferred`, phạt ca kết thúc lúc 23:00 trước buổi học lúc 07:00 hôm sau.
- Cho phép thiếu người và báo rõ ngày, ca, số người thiếu. Với `FEASIBLE` hoặc `OPTIMAL`, trả lịch tốt nhất tìm được. Nếu khóa gây xung đột, không tự mở khóa. Phân biệt `INFEASIBLE` với `UNKNOWN` khi hết giờ chưa tìm được nghiệm. Không ghi đè lịch bằng kết quả không có nghiệm.
- Đặt `max_time_in_seconds = 10.0`. Mục tiêu giải trong 1–3 giây với 25–30 nhân viên và 21 ca mỗi tuần. API trạng thái job cần phản hồi dưới 200 ms.

## Quy trình thay đổi

1. Giới hạn thay đổi theo yêu cầu hoặc thẻ được giao. Hỏi trước khi thêm thư viện nặng ngoài stack.
2. Cập nhật kiểm thử phù hợp. Với API, kiểm tra cả truy cập chéo workspace, token sai và sửa sau hạn. Với giao diện đăng ký, kiểm tra thao tác chạm trên màn hình nhỏ.
3. Chỉ chạy các lệnh dưới đây khi có thư mục, cấu hình và phụ thuộc tương ứng.

| Nơi chạy | Lệnh |
| --- | --- |
| `backend/` | `ruff check .`, `pytest` |
| `frontend/` | `pnpm lint`, `pnpm build` |
| Gốc dự án | `docker compose config`. Khi cần khởi động dịch vụ, dùng `docker compose up -d --build`. |

4. Báo cáo tệp đã sửa, kết quả kiểm tra và phần chưa chạy cùng lý do để người dùng duyệt thay đổi.

## Chọn skill theo công việc

Dùng `brainstorming` để làm rõ yêu cầu, `operations-research` cho mô hình CP-SAT, `fastapi` cho API, `security-best-practices` khi rà soát bảo mật, `gh-fix-ci` khi GitHub Actions lỗi và `ponytail` khi đơn giản hóa mã. Kiểm tra danh sách khả dụng của phiên hiện tại trước khi dùng.

## Skill trên máy

Danh sách theo phiên Codex khi tạo tệp. Các skill này không phải là phụ thuộc của ShiftSync.

### Có thể dùng trong phiên này (36)

- **Cài thêm** — `brainstorming`, `security-best-practices`, `gh-fix-ci`, `fastapi`, `operations-research`, `ponytail`
- **Hệ thống** — `imagegen`, `openai-docs`, `skill-creator`, `skill-installer`
- **Cấu hình** — `create-rule`, `create-skill`, `create-subagent`, `migrate-to-skills`, `update-cursor-settings`
- **Tài liệu và dữ liệu** — `documents`, `pdf`, `presentations`, `spreadsheets`, `excel-live-control`, `template-creator`
- **Công cụ và đa phương tiện** — `computer-use`, `generate-audio`, `video-understanding`, `visualize`, `sites`, `sites-remix`
- **Không gian làm việc** — `maintain-space`, `manage-schedules`, `organize-space`, `page-comments`, `write-page`, `plugin-management`
- **Thú cưng** — `create-pet`, `pets`, `update-pet`

### Có trên ổ đĩa nhưng chưa được liệt kê trong phiên này (24)

- Hệ thống và plugin — `create-statusline`, `match-settings-to-the-task`, `review-agent`, `plan`
- Mẫu tài liệu và báo cáo
  - `artifact-template-analytics-dashboard`
  - `artifact-template-business-review`
  - `artifact-template-design-report`
  - `artifact-template-experiment-analysis`
  - `artifact-template-financial-budget`
  - `artifact-template-investment-committee-memo`
  - `artifact-template-legal-memorandum`
  - `artifact-template-market-trends-report`
  - `artifact-template-minimal-letterhead`
  - `artifact-template-operating-calendar`
  - `artifact-template-operating-review`
  - `artifact-template-project-kickoff`
  - `artifact-template-project-tracker`
  - `artifact-template-sales-pipeline`
  - `artifact-template-simple-dark-mode`
  - `artifact-template-simple-light-mode`
  - `artifact-template-strategy-memorandum`
  - `artifact-template-system-design`
  - `artifact-template-team-alignment`
  - `artifact-template-three-statement-forecast`

# ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS) — SHIFTSYNC

## 1. Giới thiệu chung
- **Tên dự án:** ShiftSync — Nền tảng tự động xếp lịch ca kíp & cân bằng lịch học.
- **Mục đích:** Thay thế quy trình gom lịch rảnh qua Zalo/Messenger và xếp tay trên Excel bằng thuật toán tối ưu hóa (Google OR-Tools), giảm thời gian xếp lịch xuống dưới 2 phút và ngăn chặn lỗi trùng lịch học hoặc thiếu người giờ cao điểm.
- **Phạm vi MVP:** Web App đa cửa hàng (`multi-tenant`) gồm phân hệ Quản lý (cần đăng nhập) và phân hệ Nhân viên (mở link công khai từ Zalo, không cần tài khoản).
- **Ngoài phạm vi MVP:** Chấm công GPS, tính lương/bảo hiểm, ứng dụng di động gốc (iOS/Android), đổi ca tự động qua bot.

## 2. Đối tượng người dùng (Actors)
- **Quản lý / Chủ quán (Admin):** Tạo workspace, cấu hình khung ca, mở đợt đăng ký tuần, chạy thuật toán xếp lịch, chỉnh sửa/khóa ca và xuất bảng lịch.
- **Nhân viên part-time / Sinh viên (Staff):** Mở link công khai (`share_token`), đánh dấu trạng thái rảnh/bận/ưu tiên theo từng ca và nhập số giờ mục tiêu/tuần.
- **Hệ thống nền (Worker / Solver Engine):** Nhận yêu cầu từ hàng đợi Redis, giải bài toán ràng buộc bằng Google OR-Tools (CP-SAT) và trả kết quả kèm cảnh báo.

## 3. Yêu cầu chức năng (Functional Requirements)

| Mã | Tên yêu cầu | Mô tả chi tiết | Ưu tiên |
| :--- | :--- | :--- | :--- |
| FR-01 | Xác thực Quản lý | Đăng ký, đăng nhập bằng email/mật khẩu (JWT). Hỗ trợ đăng xuất và đổi mật khẩu. | Cao |
| FR-02 | Quản lý Workspace | Admin tạo/sửa cửa hàng (`name`, `timezone`, giờ hoạt động). Cô lập dữ liệu theo `workspace_id`. | Cao |
| FR-03 | Cấu hình mẫu ca (`Shift Templates`) | Tạo, sửa, bật/tắt khung ca (VD: Sáng `07:00–12:00`, Chiều `12:00–17:00`, Tối `18:00–23:00`) và số nhân sự cần mỗi ca. | Cao |
| FR-04 | Tạo đợt xếp lịch tuần | Tạo lịch theo `week_start_date`, hạn chót (`deadline_at`), sinh `share_token`. Trạng thái: `collecting` -> `processing` -> `draft` -> `published`. | Cao |
| FR-05 | Nhân viên nộp lịch rảnh (Public) | Truy cập `/s/[token]` không cần login. Nhập tên, `target_hours`, `max_hours`, chạm chọn lưới 3 trạng thái: `free`, `preferred`, `busy_hard` (lịch học/thi). Có mã ngắn để tự sửa trước `deadline_at`. | Cao |
| FR-06 | Xếp lịch tự động (Solver) | Admin bấm **Xếp lịch**, đẩy job vào Redis Queue (`solver_jobs`). Worker chạy Google OR-Tools với ràng buộc cứng (không trùng `busy_hard`, không chồng giờ, giữ ô `is_locked`, không vượt `max_hours`) và hàm mục tiêu (đủ người, bám sát `target_hours`, cộng điểm `preferred`, trừ điểm ca tối 23:00 trước học sáng 07:00). | Cao |
| FR-07 | Cảnh báo thiếu người | Khi thiếu nhân sự đáp ứng ràng buộc cứng, solver không crash mà trả về phương án tốt nhất kèm danh sách cảnh báo (VD: *Tối T6 thiếu 1 người*). | Cao |
| FR-08 | Chỉnh sửa & Khóa ca | Bảng phân ca theo màu từng nhân viên, hiện cột **Giờ thực tế / Giờ mục tiêu**. Hỗ trợ đổi người và bật/tắt khóa ô (`is_locked = true`). | Cao |
| FR-09 | Xuất ảnh PNG & Copy Text | Chốt lịch (`published`), xuất bảng lịch thành ảnh PNG (`html-to-image` / Canvas API) để gửi nhóm Zalo và nút copy bản tóm tắt dạng text. | Trung bình |
| FR-10 | Xuất Excel chấm công | Tải bảng phân ca tuần đã chốt dưới dạng `.xlsx`. | Thấp (V2) |

## 4. Yêu cầu phi chức năng (Non-Functional Requirements)
- **Hiệu năng:** Thời gian giải thuật toán < 1–3 giây cho quy mô 25–30 nhân viên / 21 ca tuần; `max_time_in_seconds = 10.0`.
- **Chịu tải:** Tác vụ xếp lịch chạy bất đồng bộ qua Redis + RQ, API phản hồi trạng thái job < 200ms.
- **Bảo mật:** Băm mật khẩu (`bcrypt`/`argon2`), cô lập tenant theo `workspace_id` (chặn truy cập chéo trả về `403/404`), Rate Limit endpoint nộp lịch và `/solve`, CORS chặt, quét secret với Gitleaks.
- **UI/UX:** Giao diện nhân viên Mobile-first, thao tác chọn ô dễ bằng ngón tay khi mở từ trình duyệt trong Zalo.

## 5. Kiến trúc & Cơ sở dữ liệu
- **Frontend:** Next.js (TypeScript) — `/dashboard` (Admin), `/s/[token]` (Staff).
- **Backend:** FastAPI (Python 3.12), SQLAlchemy ORM, Alembic, PostgreSQL 17, Redis 7 / RQ, Google OR-Tools.
- **7 bảng dữ liệu:** `users`, `workspaces`, `shift_templates`, `schedules`, `availabilities`, `assignments`, `solver_jobs`.
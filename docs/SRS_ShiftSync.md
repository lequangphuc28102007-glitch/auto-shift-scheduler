# ShiftSync — Đặc tả yêu cầu phần mềm

ShiftSync giúp nhiều cửa hàng thu lịch rảnh và xếp ca tuần theo lịch học.
Mục tiêu là để quản lý hoàn tất xếp lịch trong dưới 2 phút, tránh trùng
lịch học và nhận biết ngay ca thiếu người.

## Phạm vi và vai trò

| Vai trò | Cách sử dụng |
| --- | --- |
| Quản lý | Đăng nhập, cấu hình cửa hàng, mở tuần, xếp và chốt lịch. |
| Nhân viên | Mở liên kết từ Zalo để đăng ký hoặc sửa lịch rảnh mà không cần tài khoản. |
| Worker | Nhận tác vụ từ hàng đợi, tìm phương án phân ca và lưu cảnh báo. |

MVP bao gồm FR-01 đến FR-09. Excel, thông báo Telegram và yêu cầu đổi ca
thuộc V2. Chấm công GPS, tính lương và bảo hiểm, ứng dụng di động gốc
và đổi ca tự động qua bot nằm ngoài MVP.

## Yêu cầu chức năng

| Mã | Chức năng | Yêu cầu | Ưu tiên |
| --- | --- | --- | --- |
| FR-01 | Xác thực quản lý | Đăng ký và đăng nhập bằng email, mật khẩu. Dùng JWT, hỗ trợ đăng xuất và đổi mật khẩu. | Cao |
| FR-02 | Cửa hàng | Tạo, sửa tên, múi giờ và giờ hoạt động. Cô lập dữ liệu theo `workspace_id`. | Cao |
| FR-03 | Mẫu ca | Tạo, sửa, bật hoặc tắt từng ca. Khai báo giờ bắt đầu, giờ kết thúc và số người cần. | Cao |
| FR-04 | Mở tuần | Chọn `week_start_date` và `deadline_at` theo múi giờ cửa hàng. Sinh `share_token` và cho phép sao chép liên kết. | Cao |
| FR-05 | Đăng ký | Trên `/s/[token]`, nhập tên, giờ mục tiêu và tối đa. Chạm từng ô để đổi trạng thái. Cấp mã sửa khi lưu lần đầu. | Cao |
| FR-06 | Xếp lịch | Nút **Xếp lịch** đưa tác vụ vào RQ. Worker chạy CP-SAT theo các quy tắc bên dưới. | Cao |
| FR-07 | Thiếu người | Trả phương án hợp lệ tốt nhất tìm được, kèm ngày, ca và số người còn thiếu. | Cao |
| FR-08 | Sửa và khóa | Tô màu theo nhân viên, hiển thị **Giờ thực tế / Giờ mục tiêu**. Cho đổi người và bật hoặc tắt khóa trên bản nháp. | Cao |
| FR-09 | Chia sẻ | Chốt lịch, xuất ảnh PNG đủ bảng và sao chép tóm tắt dạng văn bản để gửi qua Zalo. | Trung bình |
| FR-10 | Excel chấm công | Quản lý tải `.xlsx` của tuần đã chốt trong cửa hàng mình quản lý. | Thấp (V2) |

### Vòng đời lịch tuần

| Trạng thái | Thao tác và điều kiện |
| --- | --- |
| `collecting` | Nhận đăng ký trước `deadline_at`. Máy chủ kiểm tra liên kết và hạn gửi. Khi sửa, kiểm tra cả tên và mã sửa. |
| `processing` | Worker đang xếp lịch từ đợt đăng ký hoặc bản nháp. Quản lý theo dõi trạng thái tác vụ. |
| `draft` | Quản lý kiểm tra cảnh báo, đổi người, khóa ô, xếp lại hoặc chốt lịch. |
| `published` | Lịch đã chốt có thể chia sẻ và xuất. |

Mỗi lần chạm chuyển lần lượt từ Rảnh (`free`) sang Ưu tiên (`preferred`),
Bận do học hoặc thi (`busy_hard`) rồi về Rảnh. Số giờ mỗi tuần phải thỏa
`0 ≤ target_hours ≤ max_hours ≤ 168`.

### Quy tắc xếp lịch

| Nhóm | Quy tắc |
| --- | --- |
| Ràng buộc cứng | Không xếp vào `busy_hard`, không chồng giờ, không vượt `max_hours` và giữ nguyên phân công `is_locked`. |
| Mục tiêu mềm | Ưu tiên đủ người, giảm chênh lệch với `target_hours`, thưởng `preferred`. Phạt ca kết thúc từ 23:00 trước buổi học lúc 07:00 hôm sau. |
| Có nghiệm | Với `OPTIMAL` hoặc `FEASIBLE`, lưu phương án tốt nhất tìm được và cảnh báo thiếu người vào bản nháp. |
| Không có nghiệm để lưu | `INFEASIBLE` nghĩa là không có phương án hợp lệ. `UNKNOWN` có thể xảy ra khi hết giờ chưa tìm được nghiệm. Giữ lịch trước đó, không tự mở khóa. |

## Yêu cầu phi chức năng

| Thuộc tính | Tiêu chí |
| --- | --- |
| Hiệu năng | Mục tiêu giải trong 1–3 giây với 25–30 nhân viên và 21 ca mỗi tuần. Giới hạn `max_time_in_seconds = 10.0`. |
| Chịu tải | Xử lý bất đồng bộ qua Redis và RQ. API tra cứu trạng thái tác vụ phản hồi dưới 200 ms. |
| Phân quyền | Kiểm tra `workspace_id` xuyên suốt API, worker và xuất lịch. Trả `403` hoặc `404` khi truy cập chéo. Suy ra cửa hàng từ lịch của `share_token` hợp lệ. |
| Bảo mật | Băm mật khẩu và mã sửa bằng Argon2. Đọc bí mật từ môi trường, tránh ghi vào log, quét bằng Gitleaks. |
| Chống lạm dụng | Giới hạn tần suất nộp lịch và gọi `/solve`. Chỉ cho phép nguồn CORS đã cấu hình. |
| Di động | Ưu tiên trình duyệt trong Zalo. Ô chạm tối thiểu 44 × 44 px, có biểu tượng hoặc nhãn ngoài màu sắc. Hiện rõ kết quả lưu và lỗi. |

## Kiến trúc

| Thành phần | Công nghệ | Trách nhiệm |
| --- | --- | --- |
| `web` | Next.js, TypeScript | Phục vụ `/dashboard` và `/s/[token]`, gọi API, tạo PNG và văn bản trên trình duyệt. |
| `api` | FastAPI, Python 3.12, SQLAlchemy | Xác thực, kiểm tra quyền, đọc ghi dữ liệu, đưa tác vụ vào hàng đợi và trả trạng thái. |
| `postgres` | PostgreSQL 17, Alembic | Lưu dữ liệu nghiệp vụ và quản lý phiên bản lược đồ. |
| `redis` | Redis 7, RQ | Giữ hàng đợi `solver_jobs` và bộ đếm giới hạn tần suất. |
| `worker` | RQ, Google OR-Tools CP-SAT | Đọc đăng ký của tuần từ PostgreSQL, giải và lưu phân công, trạng thái cùng cảnh báo. |

## Bảy bảng dữ liệu cốt lõi

Mỗi bảng có khóa chính `id`. Các bảng nghiệp vụ bên dưới `workspaces`
mang `workspace_id`. Khóa ngoại kết hợp giữ các bản ghi liên quan trong
cùng cửa hàng và cùng lịch tuần khi có `schedule_id`.

| Bảng | Trường chính ngoài khóa phạm vi | Quan hệ và ràng buộc |
| --- | --- | --- |
| `users` | `email`, `password_hash` | Email duy nhất. Một quản lý có thể sở hữu nhiều cửa hàng. |
| `workspaces` | `owner_id`, `name`, `timezone`, `opens_at`, `closes_at` | `owner_id` tham chiếu `users.id`. |
| `shift_templates` | `name`, `start_time`, `end_time`, `required_staff`, `is_active` | Thuộc cửa hàng. Giờ đầu và cuối khác nhau, số người cần lớn hơn 0. |
| `schedules` | `week_start_date`, `deadline_at`, `share_token`, `status` | Mỗi cửa hàng có tối đa một lịch cho mỗi ngày bắt đầu tuần. Mã chia sẻ duy nhất. |
| `availabilities` | `employee_name`, `edit_code_hash`, `target_hours`, `max_hours`, `slots` | Một đăng ký của nhân viên cho lịch `schedule_id`. `slots` lưu JSONB theo khóa `YYYY-MM-DD:shift_template_id`. |
| `assignments` | `availability_id`, `shift_template_id`, `shift_date`, `is_locked` | Tham chiếu đăng ký cùng tuần và mẫu ca cùng cửa hàng. Không lặp người trong cùng ngày và ca. |
| `solver_jobs` | `status`, `solver_status`, `warnings`, `created_at`, `finished_at` | Mỗi lần xếp gắn với một lịch `schedule_id`. Phân biệt trạng thái tác vụ và kết quả CP-SAT. |

### Mở rộng V2

| Chức năng | Phạm vi |
| --- | --- |
| Excel | API dùng openpyxl để xuất lịch `published` theo FR-10. |
| Telegram | Khi mở hoặc chốt tuần, RQ gửi liên kết hoặc tóm tắt tới nhóm đã cấu hình cho cửa hàng. |
| Đổi ca | Bảng bổ sung `shift_swap_requests` liên kết hai phân công và hai nhân viên cùng cửa hàng, cùng tuần. Nhân viên gửi yêu cầu, quản lý duyệt hoặc từ chối. |

## Nghiệm thu luồng đăng ký và chốt lịch

Kịch bản MVP-11 dùng tuần 04–10/01/2027, mỗi ngày một ca Sáng 07:00–12:00
cần một người. An và Bình đều đặt mục tiêu và giới hạn 15 giờ.
Xem [kiểm thử tích hợp](../backend/tests/test_scheduling.py) và [cách chạy](../README.md).

| Bước | Kết quả cần kiểm tra |
| --- | --- |
| Sao chép liên kết Zalo | Dán đúng URL trên localhost và HTTP nội bộ. Nếu trình duyệt chặn sao chép, hiển thị liên kết đã chọn sẵn để sao chép thủ công. |
| Đăng ký từ hai phiên cảm ứng 390 và 360 px | Cả hai chuyển được qua ba trạng thái và nhận xác nhận lưu. An rảnh thứ Hai đến thứ Tư, Bình rảnh thứ Năm đến thứ Bảy, cả hai bận Chủ nhật. |
| Xếp lịch và khóa ca thứ Hai của An rồi xếp lại | Giữ đúng người, ngày, ca và khóa. Mỗi người làm 15 giờ, không trùng ca bận. Báo thiếu một người sáng 10/01. |
| Chốt và chia sẻ | Sao chép được tóm tắt. PNG không cắt nội dung, đủ 7 ngày, 6 lượt phân ca, cảnh báo và 15/15 giờ mỗi người. |

MVP-11 đã đạt trên Chrome mô phỏng. Còn cần kiểm tra trên điện thoại thật
và trình duyệt trong Zalo với tuần đang mở. Đối chiếu đăng ký với bảng quản lý
và ghi lại thiết bị, phiên bản, bước tái hiện nếu gặp lỗi.

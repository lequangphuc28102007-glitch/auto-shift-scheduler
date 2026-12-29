# MVP-11 · Kiểm thử tích hợp và E2E

Kiểm thử bằng dữ liệu mẫu trên PostgreSQL 17 và Redis 7 riêng. Bài
`test_registration_to_published_schedule` trong `backend/tests/test_scheduling.py`
cần `TEST_DATABASE_URL` trỏ tới PostgreSQL đã chạy migration và `TEST_REDIS_URL`
trỏ tới Redis thử nghiệm. Chạy `pytest` từ `backend/`.

| Bước | Kết quả |
| --- | --- |
| Tạo cửa hàng MVP 11, tuần 04–10/01/2027, ca Sáng 07:00–12:00 cần 1 người mỗi ngày | Đạt |
| Sao chép link Zalo, mở ở hai phiên Chrome mô phỏng cảm ứng rộng 390 và 360 px, chạm Rảnh → Ưu tiên → Bận rồi gửi | Cả hai phiên đều xác nhận đã lưu |
| Xếp lịch với mục tiêu và giới hạn 15 giờ mỗi người | An làm thứ Hai đến thứ Tư, Bình làm thứ Năm đến thứ Bảy. Không ai bị xếp vào ca bận |
| Khóa ca thứ Hai của An và xếp lại | Giữ đúng người, ngày, ca và trạng thái khóa |
| Cả hai bận Chủ nhật | Cảnh báo thiếu 1 người ca Sáng ngày 10/01 |
| Chốt lịch, sao chép tóm tắt và xuất PNG | PNG khớp bảng quản lý, đủ 7 ngày, 6 lượt phân ca, cảnh báo và 15/15 giờ mỗi người. Không bị cắt |

## Lỗi sao chép link trên HTTP nội bộ

Lần chạy đầu dùng clipboard mô phỏng nên bỏ sót lỗi trên HTTP qua IP Wi-Fi.
Khi thiếu Clipboard API, hộp thoại `window.prompt` có thể bị trình duyệt chặn.
Đã bổ sung cách sao chép từ ô văn bản và hiện liên kết được chọn sẵn khi cần
sao chép thủ công. Thử lại bằng Chrome với dữ liệu mẫu, dán đúng URL trên
HTTP nội bộ mô phỏng và localhost. Khi chặn quyền hoặc lệnh sao chép, ô chứa
đúng URL và chọn sẵn toàn bộ liên kết.

Còn kiểm tra trên điện thoại thật
và trình duyệt trong Zalo. Dùng một tuần mới đang nhận đăng ký, mở liên kết
trong từng trình duyệt và lặp lại bước gửi với hai tên khác nhau. Kiểm tra
xác nhận trên điện thoại và đối chiếu lịch bận trên bảng quản lý.
Nếu có lỗi, ghi thiết bị, phiên bản, bước tái hiện và kết quả thử lại sau sửa.
Không ghi liên kết đăng ký, mã sửa hoặc thông tin đăng nhập.

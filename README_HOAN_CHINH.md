# DASHBOARD ĐIỀU HÀNH SỐ ĐẢNG ỦY XÃ BÌNH MINH – BẢN TÍCH HỢP 28/11/2026

## Mục tiêu sử dụng
Bộ mã nguồn thống nhất cho website Dashboard Bình Minh trên Railway (FastAPI + PostgreSQL), giữ bố cục đa sắc và giao diện tivi/điện thoại đã có. Không đi kèm dữ liệu thật, mật khẩu hoặc tệp sao lưu cơ sở dữ liệu.

## Các chức năng được giữ nguyên
1. Tài khoản quản trị, tài khoản theo cơ quan, tài khoản chỉ xem; phân quyền nhập/duyệt.
2. 89 chỉ tiêu cơ bản, 17 thông tin chung; dữ liệu 11 thôn, 25 chi bộ và 1 đảng bộ; nhân sự và hội nghị.
3. Danh mục 62 chỉ tiêu chuyên ngành **đề xuất**, có đánh dấu cần xác nhận.
4. **13 đầu mối cơ quan**, trong đó có Trung tâm Cung ứng dịch vụ công (TTCUDVC); biểu quản trị riêng 11 thôn.
5. Cơ quan giữ 1 file Excel 52 tuần tại máy, cuối tuần nhập vào cột T01–T52 rồi nạp lên web. Chỉ nhập số liệu thuộc đơn vị, không viết lại các ô đã nhập khi tải lên. Ô trống là chưa báo cáo, nhập số 0 là đã báo cáo không phát sinh. Nạp lặp không cộng trùng. Nếu sửa ô cũ phải xem trước và xác nhận; dữ liệu đã gửi/duyệt bị khóa theo quyền.
6. Cơ quan nạp Excel -> chờ quản trị duyệt -> xuất hiện trên Dashboard. Quản trị nạp và xác nhận -> công bố trực tiếp. Không cho người không có quyền đọc hoặc nạp dữ liệu riêng của đơn vị khác.
7. Cài đặt màu ô thống kê và giao diện đã có ở bản cũ.

## Chức năng được tích hợp trong phiên bản này
### A. Lọc kỳ trên Dashboard chính
- Chọn năm 2025–2030.
- Chọn loại kỳ **Tuần / Tháng / Quý / 6 tháng / 9 tháng / Năm**, chọn kỳ cụ thể.
- Số liệu **PHÁT SINH** = tổng các tuần trong kỳ, nếu không có số liệu thì không tự gán 0.
- Số liệu **THỜI ĐIỂM / TRẠNG THÁI** = số gần nhất đến tuần kết thúc kỳ, chỉ khi có báo cáo đã duyệt trong kỳ được chọn.
- Chọn **Năm** = lũy kế năm đến tuần đã duyệt gần nhất, không cộng trùng giá trị thời điểm.
- Chọn kỳ chưa có báo cáo được duyệt -> thông báo **Chưa có dữ liệu**, không trộn dữ liệu từ tháng khác.
- **Lưu ý đặc biệt**: Tháng/quý theo **chu kỳ quản trị 4–4–5 tuần của biểu Excel**, KHÔNG đồng nghĩa đúng ngày 01 đến 30/31 theo lịch; muốn thống kê tháng dương lịch chuẩn cần nguồn số liệu gắn ngày. Bản này ghi rõ nguyên tắc trong giao diện.
- API: `GET /api/period-view?year=2026&period=month&index=3` – chỉ trả số liệu từ báo cáo được duyệt.

### B. Trình chiếu tự động tivi
- `GET /trinh-chieu`; mặc định **30 giây/màn hình, tự động chuyển, lặp lại**, hiển thị đồng hồ theo giờ Việt Nam và kỳ báo cáo.
- 7 màn hình: Tổng quan, Xây dựng Đảng, Kinh tế, Văn hóa - xã hội, Quốc phòng - an ninh, Tiến độ 52 tuần, Cảnh báo.
- Quản trị chọn/ẩn, thay thứ tự màn hình, đổi tốc độ, bật/tắt đồng hồ/lặp lại; cài đặt lưu **trên PostgreSQL**.
- Nút trước/sau/tạm dừng/toàn màn hình; có bộ lọc kỳ báo cáo ngay trên màn hình TV.
- Tài khoản lãnh đạo chỉ xem, không sửa cấu hình trình chiếu.

### C. Cài đặt chữ và hình ảnh
- Trang **Cài đặt giao diện** thêm phần chọn phông chữ, cỡ chữ, kích cỡ các nút Nạp Excel/Tài khoản đơn vị, bo góc ô, màu thanh tiêu đề, chữ tiêu đề.
- Quản trị thêm hoặc bỏ logo PNG/JPG/WebP tối đa 512 KB, hiển thị cạnh biểu tượng cờ Đảng hiện có trên thanh trên.
- Cài đặt chung lưu trong PostgreSQL để dùng được trên nhiều thiết bị; màu từng ô đã có từ phiên bản cũ vẫn giữ cơ chế của nó.
- API: `/api/appearance-settings`, `/api/header-logo` (admin được thay đổi).

## Hướng dẫn ngắn cho từng cơ quan
1. Lần đầu tải file theo cơ quan tại trang **Nạp Excel** rồi lưu trên máy tính đơn vị.
2. Mỗi tuần điền số liệu vào cột tuần tương ứng trong file đã lưu. Nhấn Ctrl + S.
3. Đăng nhập Dashboard bằng tài khoản riêng, chọn **Nạp Excel của đơn vị** > chọn file > xem trước > xác nhận nạp.
4. Văn phòng Đảng ủy kiểm tra/duyệt báo cáo. Dashboard tổng quan chỉ lấy số liệu đã duyệt.

## Cập nhật website đang chạy (chưa thực hiện trong gói này)
1. **Sao lưu PostgreSQL của môi trường production trước khi thay đổi.**
2. Mở kho mã nguồn GitHub hiện tại `dovannghi89-glitch/dashboard-binh-minh`, nhánh `main`.
3. Giữ nguyên lịch sử GitHub, tệp cấu hình môi trường, tên service, domain, biến môi trường và dữ liệu PostgreSQL. Cập nhật các tệp mã nguồn trong gói này vào repository (không đưa các tệp Excel test hay dữ liệu giả vào DB production).
4. Tạo commit/pull request, rà soát thay đổi rồi cho Railway triển khai. Không xóa service cũ và không tạo lại Postgres.
5. Chỉ coi như áp dụng thành công sau khi Railway báo **SUCCESS**, `/health` trả `ok`, và kiểm tra bằng ít nhất 1 tài khoản quản trị + 1 tài khoản cơ quan + 1 tài khoản xem, với dữ liệu thử nghiệm **không làm ảnh hưởng số liệu thật**.
6. Các bảng `appearance_settings` và `presentation_settings` được tạo bổ sung khi ứng dụng khởi động bằng `create_all`. Không có đoạn mã xóa bảng hoặc reset người dùng.

## Kiểm thử đã chạy trên bản local
- `python -m pytest -q tests/test_integrated.py tests/test_presentation.py` – 3 test PASSED.
- `python tests/test_system.py` – PASS: 13 cơ quan, biểu mẫu, nhập Excel, token xác nhận, quyền tài khoản, số 0/ô trống, tính tuần, duyệt và công bố.
- `python -m py_compile app/core.py app/main.py` – PASS.
- `node --check app/static/{online,presentation,period_ui,appearance}.js` – PASS (kiểm tra từng tệp).
- Chạy thử `/health` trên Uvicorn địa phương trả HTTP 200.
- Chưa thực hiện kiểm thử trực quan đầy đủ trên tivi thực tế và chưa triển khai mã mới lên website Railway.

## Điều kiện triển khai chính thức
- 62 chỉ tiêu chuyên ngành là **dự thảo đề xuất**, cần cơ quan xác nhận bằng quyết định chức năng, nhiệm vụ và quy định báo cáo của chính cơ quan.
- Quy trình kiểm soát bí mật nhà nước: không đưa dữ liệu nghiệp vụ nhạy cảm của Công an/Quân sự vào Dashboard thông thường.
- Nếu cơ quan cần **tháng dương lịch chính xác**, phải sửa chế độ nhập liệu theo ngày/kỳ tháng trước khi dùng để lập báo cáo tháng chính thức.

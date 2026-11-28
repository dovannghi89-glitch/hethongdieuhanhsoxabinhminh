# HỆ THỐNG ĐIỀU HÀNH SỐ ĐẢNG ỦY XÃ BÌNH MINH (2025–2030)

## 1. Hệ thống và phạm vi sử dụng

Đây là ứng dụng web dùng chung với tài khoản, cơ sở dữ liệu tập trung, duyệt số liệu trước khi công bố, giao diện đa sắc theo mẫu Đảng ủy xã Bình Minh đã chọn.

- 01 tài khoản **quản trị** cho Văn phòng Đảng ủy.
- **Mỗi cơ quan một tài khoản nhập liệu riêng**, gồm Văn phòng Đảng ủy, Ban Xây dựng Đảng, Ủy ban Kiểm tra, HĐND, lãnh đạo UBND, Văn phòng HĐND và UBND, Phòng Kinh tế, Phòng Văn hóa – Xã hội, Trung tâm Phục vụ hành chính công, Ủy ban MTTQ, Công an xã, Ban Chỉ huy quân sự xã. Danh mục có thể điều chỉnh theo cơ cấu được xác nhận.
- **11 thôn không có tài khoản**; Văn phòng nhập số hộ, số khẩu, hộ nghèo, hộ cận nghèo, hộ gia đình chính sách và thông tin dân tộc thiểu số.
- **25 chi bộ và 01 đảng bộ trực thuộc** theo danh mục đã cung cấp; Ban Xây dựng Đảng nhập số đảng viên chính thức và dự bị.
- Cán bộ, công chức, viên chức theo 13 đầu mối tổng hợp; khối sự nghiệp công lập gộp chung.
- Hội nghị BTV, BCH: phân biệt thường kỳ / không thường kỳ.
- 89 chỉ tiêu cơ bản (đã bỏ CT024), 17 thông tin chung; nhập tuần 01–52 cho từng năm 2025–2030.
- Bảng điều hành phù hợp TV, máy tính, điện thoại; tự làm mới dữ liệu đã duyệt sau khoảng 30 giây.

## 2. Quy trình vận hành

1. **Quản trị** tạo tài khoản cho từng cơ quan, chuyển mật khẩu khởi tạo riêng. Hệ thống yêu cầu đổi mật khẩu ở lần đăng nhập đầu.
2. **Cơ quan** mở trang `/nhap-lieu`, chọn năm và tuần, chỉ nhập những chỉ tiêu được giao. Chỉ tiêu **PHÁT SINH**: nhập kết quả phát sinh riêng trong tuần; **THỜI ĐIỂM**: nhập giá trị hiện có cuối tuần (dân số, số người, tỷ lệ); **TRẠNG THÁI**: nhập nội dung/đánh giá. Không dùng số 0 để thay ô chưa báo cáo.
3. Chọn **Lưu số liệu**, sau đó **Gửi Văn phòng duyệt**. Trường hợp không có biến động, chọn xác nhận không thay đổi.
4. **Văn phòng** vào `/phe-duyet` để theo dõi đã báo cáo/chưa báo cáo và duyệt/trả lại. Số liệu chưa duyệt không xuất hiện trên Dashboard. Sau khi duyệt, cơ quan không tự sửa được; muốn sửa phải mở lại và ghi lý do.
5. **Văn phòng** nhập dữ liệu thôn qua đầu mối `ADMIN`, quản lý kế hoạch năm tại `/chi-tieu-ke-hoach`, có thể xem nhật ký `/nhat-ky` và xuất dữ liệu đã duyệt dạng CSV từ màn hình Duyệt.
6. Mở `/bang-dieu-hanh` trên điện thoại, máy tính hoặc TV bằng cùng địa chỉ HTTPS. Có thể mở Safari trên iPhone rồi chọn **Chia sẻ → Thêm vào Màn hình chính**. Trên TV có thể bật chế độ toàn màn hình.
7. Dữ liệu đã duyệt được lưu trong cơ sở dữ liệu PostgreSQL, không phụ thuộc trình duyệt điện thoại. Cần sao lưu PostgreSQL định kỳ trên hạ tầng vận hành.

## 3. Nhập dữ liệu các năm trước bằng Excel

Quản trị có thể vào `/nhap-excel` để tải lên file Excel **theo mẫu 52 tuần** đã sử dụng. Cần chọn năm ở `K95`, tuần chốt ở `K94`, giữ nguyên mã chỉ tiêu và tên sheet.

Hệ thống nhập các cột tuần từ `T01` đến `T52`, nhận các bảng chi tiết và kế hoạch năm; các kỳ mới nạp được đánh dấu **chờ duyệt**. Biểu Excel chỉ là nguồn ban đầu hoặc phương án dự phòng, không cần dùng trong quy trình nhập liệu online hằng tuần.

**Lưu ý về tháng/quý:** Mẫu gốc bố trí cột tổng hợp theo quy ước 4–4–5 tuần mỗi quý. Chu kỳ này không luôn trùng tháng dương lịch; khi lập báo cáo hành chính chính thức theo tháng/quý cần đối chiếu với ngày kết thúc kỳ thực tế. Hệ thống online tiếp nhận 52 tuần phù hợp với mẫu gốc, chưa tự chuyển đổi mọi chỉ tiêu sang ngày phát sinh.

**Lưu ý về chỉ tiêu ghép:** Các chỉ tiêu có hai thành phần trong tên như “tiếp nhận / đã giải quyết” cần thống nhất cách nhập hoặc tách riêng theo quyết định nghiệp vụ trước khi dùng để phân tích sâu.

## 4. Khởi động trên máy tính cơ quan (dùng trước khi có địa chỉ HTTPS)

Máy tính cần Python 3.11 trở lên. Giải nén, chạy `01_KHOI_DONG_TREN_MAY_WINDOWS.bat`. Lần đầu chương trình hỏi tên và mật khẩu quản trị để lưu dạng băm. Trình duyệt truy cập `http://127.0.0.1:8000`. **Địa chỉ này chỉ hoạt động trên máy đang chạy ứng dụng**, không phải địa chỉ online cho các cơ quan và điện thoại ở ngoài mạng nội bộ.

## 5. Triển khai lên máy chủ có HTTPS (Railway hoặc máy chủ cơ quan được duyệt)

**Điều kiện phải có:** một tài khoản trên dịch vụ lưu trữ ứng dụng có quyền triển khai, PostgreSQL bền vững và quyền đưa loại dữ liệu này lên hạ tầng được phép sử dụng. **Gói phần mềm không tự tạo tên miền hoặc máy chủ**, và chưa được công bố lên Internet chỉ bằng cách tải ZIP.

1. Đưa **toàn bộ mã nguồn** trong gói lên kho mã riêng tư hoặc tải bằng chức năng triển khai của nhà cung cấp. Không đưa tệp chứa mật khẩu/biểu số liệu nội bộ lên kho công khai.
2. Tạo dịch vụ ứng dụng bằng `Dockerfile` trong thư mục gốc. Cấu hình một dịch vụ **PostgreSQL** và một vùng lưu trữ bền vững/sao lưu cho cơ sở dữ liệu.
3. Trong biến môi trường (Variables/Secrets) cấu hình:
   - `APP_ENV=production`
   - `DATABASE_URL=<chuỗi PostgreSQL>` (dịch vụ cung cấp, không ghi vào mã nguồn)
   - `SESSION_SECRET=<chuỗi ngẫu nhiên ít nhất 48 ký tự>`
   - `ALLOWED_HOSTS=<đúng hostname thực tế>`; không có tiền tố `https://`
   - `ADMIN_USERNAME=quantri`
   - `ADMIN_INITIAL_PASSWORD=<mật khẩu mạnh, ít nhất 12 ký tự>`
4. Nhà cung cấp cấp địa chỉ **HTTPS** sau khi deploy thành công. Truy cập `/dang-nhap`, đăng nhập tài khoản quản trị. Hệ thống bắt buộc đổi mật khẩu lúc đăng nhập đầu.
5. Sau khi tài khoản quản trị được khởi tạo và đổi mật khẩu thành công, **xóa `ADMIN_INITIAL_PASSWORD` khỏi biến môi trường** rồi triển khai lại (database đã có admin, không tạo lại tài khoản).
6. Quản trị vào **Tài khoản đơn vị**, tạo từng tài khoản, giao mật khẩu riêng và xác nhận các cơ quan đã đổi mật khẩu.
7. Kiểm tra thực tế HTTPS, quyền xem và phê duyệt, lịch sao lưu dữ liệu, chính sách đăng nhập, cập nhật bảo mật máy chủ trước khi nhập dữ liệu công vụ thật.

**Máy chủ phải được cơ quan chấp thuận** đối với dữ liệu quản lý của Đảng và dữ liệu nội bộ. Không dùng hạ tầng công khai hoặc tài khoản cá nhân khi chưa được cho phép. Cấu hình trên là nền tảng triển khai, không thay thế đánh giá an toàn thông tin, sao lưu/khôi phục hoặc nghiệm thu của đơn vị.

## 6. Đường dẫn chính khi đã triển khai

| Đường dẫn | Chức năng |
|---|---|
| `/dang-nhap` | Đăng nhập |
| `/bang-dieu-hanh` | Dashboard đa sắc, 2025–2030 |
| `/nhap-lieu` | Nhập số liệu của từng cơ quan theo tuần |
| `/phe-duyet` | Quản trị theo dõi và phê duyệt báo cáo |
| `/nguoi-dung` | Quản trị cấp và đặt lại mật khẩu cơ quan |
| `/chi-tieu-ke-hoach` | Kế hoạch năm của 89 chỉ tiêu |
| `/nhap-excel` | Chuyển biểu Excel 52 tuần vào hệ thống |
| `/nhat-ky` | Nhật ký thao tác |
| `/tai-mau-excel` | Tải biểu Excel theo mẫu cũ |
| `/api/export` | Quản trị xuất CSV dữ liệu đã duyệt |

## 7. Cách tổ chức dữ liệu

- **Dữ liệu tuần PHÁT SINH**: cộng các tuần đã duyệt từ đầu năm; ví dụ tuần 1 kết nạp 3, tuần 2 kết nạp 5 ⇒ lũy kế 8.
- **Dữ liệu THỜI ĐIỂM**: lấy kỳ đã duyệt gần nhất, không cộng các tuần; ví dụ số đảng viên hiện có 500 rồi 502 ⇒ hiển thị 502.
- **Dân số và hộ dân**: cộng các thôn khi đã có số của đủ 11 thôn; thiếu thôn nào sẽ không công bố tổng sai.
- **Đảng viên**: cộng 26 tổ chức đảng trực thuộc, không cộng thêm cấp chi bộ con của đảng bộ trực thuộc nếu đã nằm trong tổng.
- **Tổng số Cán bộ CCVC**: tổng cán bộ + công chức + viên chức; không cộng lực lượng khác và tránh trùng người kiêm nhiệm.
- **Hội nghị BTV, BCH**: thường kỳ + không thường kỳ, theo số phát sinh trong tuần.
- **Chỉ tiêu kế hoạch năm**: quản trị nhập riêng trong `Kế hoạch năm` hoặc từ Excel.

**Các ngưỡng màu đánh giá trong biểu nguồn đang ở mức đề xuất, không phải kết luận chính thức về chất lượng hoàn thành nhiệm vụ.**

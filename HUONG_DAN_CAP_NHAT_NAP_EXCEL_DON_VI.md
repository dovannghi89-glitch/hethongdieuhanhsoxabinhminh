# Bổ sung nạp Excel riêng cho từng cơ quan – Dashboard Bình Minh

## Đã thực hiện trong gói nâng cấp

- Giữ giao diện Dashboard online đa sắc cũ, cơ sở dữ liệu và danh mục 89 chỉ tiêu.
- Mỗi đơn vị có một file Excel riêng trong thư mục `agency_templates`.
- Đơn vị **lưu file trên máy**, điền số liệu vào cột tuần, lưu file, mở `/nhap-excel` và tải file lên.
- Tài khoản cơ quan chỉ tải/nhập được đúng đơn vị của mình. Trang `/nhap-excel` có nút **TẢI BIỂU EXCEL CỦA ĐƠN VỊ**, **KIỂM TRA**, **XÁC NHẬN NẠP**.
- Sau khi cơ quan nạp: trạng thái **Chờ duyệt**, Văn phòng vào `/phe-duyet` duyệt để dữ liệu được công bố.
- Quản trị nạp Excel riêng của đơn vị: sau xác nhận sẽ **được duyệt và công bố ngay**.
- Quản trị nạp Excel tổng hợp cũ: có bước xem trước số ô/tuần bị tác động, xác nhận rồi **công bố ngay**, không phải duyệt từng tuần.
- Các ô trống không xóa số đã lưu, số 0 được nhận; nạp lại file không cộng trùng. Kỳ đã gửi/duyệt chỉ quản trị được thay.

## Triển khai bản nâng cấp

1. Trước tiên tạo **bản sao lưu PostgreSQL** trước khi thay đổi mã nguồn. Tuyệt đối không xóa dịch vụ PostgreSQL.
2. Giải nén gói phần mềm. Tải các thư mục/tệp **bên trong** lên kho GitHub `dashboard-binh-minh` hiện có; giữ cấu trúc ngay tại thư mục gốc: `Dockerfile`, `app/`, `agency_templates/`, `requirements.txt`...
3. Railway sẽ nhận nhánh `main` và khởi chạy bản phát hành mới. Vào Railway → Dashboard Bình Minh → Deployments, chờ **SUCCESS**.
4. Đăng nhập trên `https://dashboard-binh-minh-production.up.railway.app/dang-nhap`, mở `/nhap-excel`.
5. Kiểm tra bằng một file Excel chỉ chứa số liệu **không nhạy cảm**, quan sát nút xem trước và quy trình duyệt. Sau khi cơ quan cho phép, mới nhập dữ liệu thực tế.

## Cách dùng hàng tuần

Mỗi đầu mối cơ quan dùng một **file cố định trong năm**: chọn năm ở E2, nhập ở tuần T01–T52, bấm Ctrl+S để lưu trên máy. Đăng nhập Dashboard bằng tài khoản cơ quan, mở **NẠP EXCEL**, chọn file, xem trước và xác nhận. Lần đầu nạp, các tuần đã ghi sẽ được gửi cho Văn phòng duyệt; những tuần đã duyệt được khóa, không ghi đè ngoài ý muốn.

**Lưu ý:** Bộ hiện tại có 12 đầu mối cơ quan; Trung tâm Cung ứng dịch vụ công chưa nằm trong danh mục gốc, không tự phân công chỉ tiêu hoặc cấp tài khoản cho Trung tâm khi chưa thống nhất nhiệm vụ.

**Giới hạn:** Mỗi file là của một đơn vị và một năm. Khi qua năm mới, đổi ô E2 sang năm mới rồi lưu bản sao dưới tên mới; giữ file năm cũ để tra cứu. Phân kỳ các tuần là quy ước báo cáo 52 tuần, không phải mọi tháng có chính xác 4 tuần.

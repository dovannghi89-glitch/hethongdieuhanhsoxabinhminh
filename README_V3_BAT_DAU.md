# Hệ thống điều hành số Đảng ủy xã Bình Minh — V3.0 RC1 (bản ứng viên kiểm thử)

**Chưa nghiệm thu chính thức. Không hợp nhất nhánh main, không kết nối dữ liệu thật, không triển khai Railway ngay.** Bản này được tạo từ ZIP mã nguồn V2.1 do người dùng cung cấp và ZIP 21 Excel dự thảo V3.0 ngày 30/11/2026. Không có cơ sở dữ liệu thật hoặc mật khẩu tài khoản thật trong gói.

## 1. Phạm vi thực hiện
- 620 mã trong runtime: 611 mã từ danh mục Excel (455 cũ, 156 mới đề xuất) + 9 mã tổng hợp cũ. 603 mã cho phép nhập; 8 mã đảng viên trường/trạm được giữ chỉ để đối chiếu lịch sử, không cho nhập mới. Các chỉ tiêu chưa xác nhận được đánh dấu đề xuất; không có kế hoạch hay số liệu chính thức tự tạo.
- 17 biểu cơ quan tại `agency_templates/`, 21 biểu nghiệp vụ dự thảo tại `excel_v3/`. Các workbook được giữ nguyên từ bộ dự thảo, bao gồm nhãn cảnh báo không nạp vào V2.1; không phải biểu chính thức đã phê duyệt. Thư mục `legacy_templates/` chỉ dùng đối chiếu, không phát hành biểu ADMIN cũ.
- 77 mã DAN chuyển từ ADMIN sang VPUB, giữ nguyên mã. 8 mã đảng viên trường/trạm chỉ giữ lịch sử đối chiếu; dữ liệu chính thức dùng DANG của BXDD, không tự sao chép hoặc hợp nhất số liệu khác nghĩa.
- Nạp biểu cơ quan và biểu tổng hợp V3/cũ qua luồng xem trước, xác nhận; không xóa khi ô Excel trống. Dùng ô nhập trực tiếp ở NHAP_LIEU_52_TUAN, không dùng công thức ở ô tuần. Không nạp các sheet nghị quyết/nhiệm vụ từ Excel vào phân hệ mới; phải dùng giao diện mới.
- Màn hình `Nghị quyết – Nhiệm vụ`: giao chỉ tiêu năm số học theo ngưỡng tối thiểu/tối đa, liên kết dữ liệu đã duyệt; tạo nhiệm vụ, cập nhật tiến độ, quản trị xác nhận hoàn thành, gia hạn, tạm dừng và tiếp tục; lưu lịch sử. Bộ lọc ngày theo trạng thái hiện tại, không phải ảnh chụp quá khứ.
- Giao diện cá nhân: sáu chủ đề, phông chữ, cỡ chữ ô chỉ tiêu, xem trước, lưu theo tài khoản, reset; không áp dụng lên trình chiếu TV. Thiết lập giao diện cũ trong trình duyệt và cấu hình chung vẫn tồn tại. Chưa có tùy chỉnh độc lập từng ô và từng biểu đồ theo tài khoản.
- Giữ giao diện đa sắc mặc định và các API V2.1, bao gồm sao lưu kỳ, sửa số liệu và kiểm soát duyệt. Bổ sung script sao lưu/khôi phục SQLite toàn bộ cơ sở dữ liệu.

## 2. Chạy thử Offline trên Windows 10/11
1. Giải nén vào thư mục mới, ví dụ `C:\BinhMinh_V3_RC1`, không giải nén đè bản đang dùng.
2. Cài Python 3.11 hoặc 3.12, chọn Add Python to PATH. Chạy `00_CAI_DAT_WINDOWS.bat` (lần này cần Internet để tải thư viện; chưa đóng gói wheel/EXE độc lập).
3. Chạy `01_KHOI_DONG_TREN_MAY_WINDOWS.bat`. Lần đầu nhập tên tài khoản quản trị và mật khẩu tự chọn tối thiểu 12 ký tự tại cửa sổ dòng lệnh. Mật khẩu không hiện khi gõ. Không dùng mật khẩu thử nghiệm trong mã kiểm thử.
4. Mở `http://127.0.0.1:8000` nếu trình duyệt chưa mở hoặc mở sớm. Giữ cửa sổ server đang chạy. Các lần khởi động sau không cài lại thư viện, chỉ cần nhấn file 01. Server chỉ lắng nghe loopback, không cho thiết bị khác truy cập.
5. Đăng nhập quản trị, vào Nạp Excel đơn vị, chọn đúng biểu mới, chỉ nhập dữ liệu giả lập. Kiểm tra số liệu trên bảng điều hành, Chỉ tiêu cơ quan, Nghị quyết – Nhiệm vụ, Giao diện cá nhân.
6. Tắt server bằng Ctrl+C. `02_SAO_LUU_OFFLINE.bat` tạo bản sao DB mới tại đường dẫn tự nhập. Bản sao chứa tài khoản (hash mật khẩu), phải bảo vệ như dữ liệu nội bộ.

### Khôi phục SQLite (chỉ kỹ thuật viên, server phải dừng)
Trong CMD tại thư mục chương trình:
```
.venv\Scripts\python.exe -m app.sqlite_backup restore "D:\Backup\ban_sao.sqlite3" binhminh.sqlite3 --stopped
```
Công cụ lưu bản sao trước khôi phục nếu DB đích đã tồn tại. Kiểm tra toàn vẹn trước và sau; không khôi phục tệp không rõ nguồn gốc.

## 3. Chuyển đổi dữ liệu cũ — chưa thực hiện trên hệ thống thật
- Dừng mọi tiến trình ghi vào DB. Sao lưu toàn bộ DB bằng công cụ phù hợp (SQLite backup API hoặc pg_dump của PostgreSQL); thử khôi phục trên DB riêng. Không đưa tệp backup lên GitHub.
- Với Offline: sao chép **bản sao** DB V2.1 vào thư mục thử nghiệm dưới tên `binhminh.sqlite3`. Không chỉnh bản gốc. Chạy `03_KIEM_TRA_CHUYEN_DOI_V3.bat` để kiểm tra không ghi. Nếu có mã trùng hoặc trạng thái duyệt khác giữa ADMIN và VPUB, công cụ dừng, cần đối chiếu thủ công; không tự hợp nhất hay ghi đè.
- Nếu kiểm tra đạt và đã có bản sao được kiểm chứng, trên bản sao DB (không phải bản đang dùng), chạy trong CMD:
```
set APP_ENV=development
set DATABASE_URL=sqlite:///./binhminh.sqlite3
set ALLOWED_HOSTS=localhost,127.0.0.1
.venv\Scripts\python.exe -m app.migrate_v3 --apply --backup-confirmed
```
- Giữ ID, giá trị, người sửa, ngày sửa và nhật ký cũ. Báo cáo ADMIN cũ được lưu lịch sử và loại khỏi đếm báo cáo hoạt động. Báo cáo VPUB mới nhận trạng thái tương ứng. Không dùng lại bản sao kỳ ADMIN để phục hồi trực tiếp qua UI V3. Startup từ chối nếu còn dòng dân cư ADMIN chưa chuyển. Bản sao PostgreSQL cần kiểm thử riêng trước khi áp dụng.
- Quay lại: dừng V3, phục hồi toàn bộ DB V2.1 đã sao lưu vào môi trường riêng, chạy mã nguồn V2.1; không dùng DB đã chuyển với mã V2.1.

## 4. Online / Railway — chỉ hướng dẫn thử nghiệm
Gói có Dockerfile và workflow GitHub Actions V3. Tạo nhánh phát triển riêng `binh-minh-v3-0`; không merge vào main tự động. Thực hiện trên môi trường thử nghiệm được phép, DB PostgreSQL độc lập với production, không tái sử dụng dữ liệu thật hoặc mật khẩu thật. Thiết lập APP_ENV=production, DATABASE_URL, SESSION_SECRET ngẫu nhiên >=48 ký tự, ALLOWED_HOSTS đúng hostname; ADMIN_INITIAL_PASSWORD chỉ dùng tạo mới trên DB trống, không dùng để đặt lại tài khoản cũ. Không đưa biến môi trường bí mật vào repository. V3 RC1 chưa được kiểm tra PostgreSQL, Docker build thực tế, trình duyệt Windows hoặc TV vật lý. Không triển khai production trước khi nghiệm thu và cấp có thẩm quyền chấp thuận lưu trữ dữ liệu.

## 5. Kiểm thử
`reports/KET_QUA_KIEM_THU.txt` ghi kết quả thực tế trong môi trường Linux/SQLite. Chạy lại từng file độc lập: `python -m tests.test_v21`, `python -m tests.test_system`, `python -m tests.test_v3` (cần thêm openpyxl, httpx, pytest cho kiểm thử). Test V3 kiểm tra tập mã đầy đủ của 17 biểu và nạp **một ô giả lập mỗi biểu**, không phải xác minh toàn bộ 603 công thức nghiệp vụ; các test V2.1 kiểm tra kỳ 52 tuần. GitHub workflow được cung cấp nhưng chưa chạy trên GitHub.

## 6. Chưa hoàn thành / điều kiện nghiệm thu
- Chưa có nghị quyết và văn bản chức năng, nhiệm vụ đầy đủ để xác nhận toàn bộ chỉ tiêu; chưa hoàn thiện công thức tỷ lệ, lũy kế đặc thù hoặc loại bỏ chỉ tiêu trùng nghĩa giữa cơ quan. Quy ước kỳ 4–4–5 được giữ nguyên; không phải lịch tháng dương lịch. Chưa kiểm chứng đủ cả 6 năm.
- Các sheet nghị quyết/nhiệm vụ trong Excel chưa tích hợp nhập/xuất; các sheet tổng hợp vẫn dự thảo, chưa khóa toàn bộ ô. Chưa hỗ trợ nạp nhiều file cùng một thao tác, nhận diện tự động từ một nút duy nhất, hoặc xuất báo cáo chi tiết mới. Bộ biểu cũ của trường chứa mã đối chiếu đảng viên có thể bị từ chối; dùng biểu mới và giữ lịch sử.
- Nghị quyết chưa có mốc quý/nhiệm kỳ, lịch sử điều chỉnh chỉ tiêu và đánh giá định tính. Nhiệm vụ chưa có cơ quan phối hợp, lịch sử theo thời điểm kỳ quá khứ, báo cáo tự động từng kỳ, nhập Excel hay liên kết đầy đủ nguồn giao. Chưa có màn hình riêng từng đoàn thể, hiện có nhóm chỉ tiêu tại Chỉ tiêu cơ quan/MTTQ. Chưa có phân hệ kiến nghị và trung tâm theo dõi báo cáo mở rộng.
- Chưa hoàn thiện cá nhân hóa từng ô, màu biểu đồ, toàn bộ bố cục, sáng/tối hoàn chỉnh và giao diện trình chiếu theo tài khoản. Chưa kiểm thử bằng trình duyệt thật; chỉ kiểm tra cú pháp JS và API.
- Chưa sửa hoàn chỉnh điều chỉnh giảm lũy kế hội nghị cũ; phải sử dụng quản trị điều chỉnh dữ liệu có kiểm soát. Chưa kiểm chứng đồng thời nhiều người ghi/nhập/xóa, PostgreSQL và phục hồi PostgreSQL, bảo mật toàn diện, 2FA hoặc kiểm thử tải. Chưa có trung tâm backup toàn bộ trên giao diện; chỉ có backup theo kỳ hiện hữu và công cụ SQLite mới. Không khẳng định bộ cài Windows đã chạy thực tế.
- Không phát hành chính thức trước khi xử lý các điểm trên. Dữ liệu mẫu trong thư mục test_fixtures chỉ phục vụ kiểm thử.

Các tài liệu README/HUONG_DAN V2.1 giữ nguyên để tra cứu lịch sử; ưu tiên README V3 này nếu có khác biệt.

# DASHBOARD ĐẢNG ỦY XÃ BÌNH MINH – BỘ NÂNG CẤP 28/11/2026

## 1. Phạm vi nâng cấp

- **Giữ nguyên** 89 chỉ tiêu CT (không tạo lại CT024 đã bỏ), 17 thông tin chung TT, 11 thôn, 25 chi bộ + 01 đảng bộ, danh mục nhân sự, hội nghị BTV/BCH và cơ chế tổng hợp 52 tuần, so sánh 2025–2030, Dashboard đa sắc và cài đặt màu.
- Giữ tài khoản đăng nhập hiện hữu và cơ sở dữ liệu PostgreSQL. **Không đặt lại mật khẩu, không xóa số liệu đã duyệt.**
- Bổ sung **62 chỉ tiêu chuyên ngành được chọn lọc** (danh mục đề xuất) cho 13 đầu mối, gồm 12 chỉ tiêu TTCUDVC. Không áp đặt các chỉ tiêu đề xuất thành nghĩa vụ chính thức khi chưa có quyết định phân công và chấp thuận của cơ quan.
- Một file Excel 52 tuần **riêng cho mỗi đầu mối** tại `agency_templates/`; thêm 01 file `ADMIN` dùng cho dữ liệu 11 thôn. Mỗi file có 4 sheet: `NHAP_LIEU_52_TUAN`, `TONG_HOP`, `DANH_MUC`, `HUONG_DAN`.
- Bổ sung trang **Chỉ tiêu theo đơn vị** `/chi-tiet-co-quan`, tập trung các chỉ tiêu CT, TT và chỉ tiêu chuyên ngành đã duyệt.
- Bổ sung Trung tâm Cung ứng dịch vụ công vào lựa chọn cấp tài khoản với mã `TTCUDVC`, không tạo tài khoản tự động và không sửa các tài khoản đã có.

## 2. Cách nhập số liệu hằng tuần

1. **Lần đầu:** Quản trị phát đúng file `BINH_MINH_<MÃ>_52_TUAN_2025_2030.xlsx` cho cơ quan; cơ quan lưu bản riêng trên máy của mình.
2. **Đầu năm:** Đặt năm ở ô `E2`, lưu file theo tên năm (ví dụ `BXDD_2027.xlsx`). Đầu tuần không phải tạo mới file; file dùng liên tục suốt năm.
3. **Cuối tuần:** Mở sheet `NHAP_LIEU_52_TUAN`, tìm tuần T01–T52 ở cột F–BE và nhập vào **ô vàng nhạt**. Nhập số phát sinh của tuần đối với `PHÁT SINH`; nhập số hiện có lúc chốt đối với `THỜI ĐIỂM`. Trạng thái nhập dưới dạng text phù hợp với chỉ tiêu. **Ô trống là chưa nhập; `0` là đã nhập và không phát sinh.** Không điền vào cột tháng/quý vì đây là kết quả tự tính.
4. Nhấn **Ctrl+S** để lưu bản Excel trên máy.
5. Truy cập `https://dashboard-binh-minh-production.up.railway.app/nhap-excel` bằng tài khoản cơ quan. Tải file lên, chọn **KIỂM TRA SỐ LIỆU**, xem số ô/tháng/tuần thay đổi, bấm **XÁC NHẬN NẠP**.
6. Các tuần thay đổi sẽ ở trạng thái **ĐÃ GỬI – CHỜ DUYỆT**; chỉ sau khi Văn phòng duyệt tại `/phe-duyet` mới đưa lên Dashboard. **Quản trị** nhập file của cơ quan/biểu tổng hợp sẽ được công bố ngay sau khi kiểm tra và xác nhận.
7. Cơ quan dùng file cũ từ gói trước **vẫn có thể nạp** theo mã chỉ tiêu (không bị ép thứ tự dòng mới); hệ thống thông báo số chỉ tiêu mới chưa có trong file. Để sử dụng các chỉ tiêu bổ sung, nên phát file mới sau khi đã thống nhất danh mục.
8. Khi nạp lại một file đã gửi, các giá trị không đổi không tạo thêm bản ghi. Mọi thay đổi kỳ đã khóa cần Văn phòng xử lý theo quy trình duyệt/mở lại; không tự ghi đè. Để chỉnh sửa sau duyệt, liên hệ quản trị.

## 3. Phân kỳ và cách tính

- Tổng hợp **52 tuần** trong năm. Các kỳ mang tên *tháng* trong file là chu kỳ quản trị **4–4–5 tuần mỗi quý**; 12 kỳ này KHÔNG trùng hoàn toàn tháng dương lịch. Để lập báo cáo theo tháng dương lịch, cần kết hợp ngày chốt dữ liệu thực tế và điều chỉnh cách phân bổ. Không được coi 4 tuần mặc định là một tháng hành chính.
- `PHÁT SINH`: cộng số phát sinh từng tuần từ đầu năm đến kỳ chọn. Không nhập số đã lũy kế vào cột tuần.
- `THỜI ĐIỂM`/`TRẠNG THÁI`: lấy số/trạng thái mới nhất trong các tuần đến kỳ chọn, **không cộng**.
- Các tỷ lệ % không cộng theo tuần. Có những tỷ lệ phải tính từ tử số/mẫu số gốc; cần xác minh trước khi đưa vào báo cáo chính thức.
- Các thông tin nhạy cảm như hồ sơ cá nhân, đối tượng cụ thể, thông tin nghiệp vụ công an/quân sự không được đưa vào biểu này. Chỉ nhập số liệu tổng hợp được phép công bố trong hệ thống.

## 4. Quy trình rà soát danh mục chỉ tiêu

- `DANH_MUC_CHI_TIEU_DIEU_HANH_BINH_MINH_RA_SOAT.xlsx` là **bảng dự thảo để gửi các cơ quan đối chiếu**. Các mã CT/TT cũ giữ nguyên. 62 mã bổ sung ghi “CẦN ĐỐI CHIẾU”.
- Trước khi xác lập chỉ tiêu chính thức, từng cơ quan cần kiểm tra: (i) quyết định chức năng, nhiệm vụ; (ii) quy chế làm việc, phân công; (iii) nghị quyết, kế hoạch, chỉ tiêu UBND/Đảng ủy giao; (iv) chế độ báo cáo chuyên ngành, dữ liệu nguồn; (v) có trùng cơ quan khác hay không.
- Tài liệu căn cứ chung (không thay thế quyết định địa phương): Quy định 299-QĐ/TW, 301-QĐ/TW; Nghị định 150/2025/NĐ-CP, Nghị định 370/2025/NĐ-CP; pháp luật chuyên ngành tương ứng.
- Trung tâm Cung ứng dịch vụ công được đề xuất 12 chỉ tiêu theo nhóm tuyên truyền, văn hóa, thể thao, khuyến nông, công trình công cộng. **Chỉ dùng chỉ tiêu đúng nhiệm vụ được UBND xã giao.**
- Mã `CT025` trước đây gộp “tiếp nhận/đã giải quyết kiến nghị” thành một số; bản đề xuất bổ sung hai chỉ tiêu tách riêng cho HĐND. Khi đủ dữ liệu được giao có thể xem xét sử dụng chỉ tiêu mới rõ nghĩa hơn để tránh lập báo cáo sai.

## 5. Nâng cấp phần mềm trên Railway đang chạy – QUAN TRỌNG

**Bộ mã nguồn này là gói bàn giao, chưa tự động cập nhật trang online. Không được báo cho các cơ quan dùng biểu mới trên website trước khi Railway triển khai mã nguồn và kiểm tra thành công.**

1. Quản trị cơ sở dữ liệu cần **sao lưu PostgreSQL** trước khi cập nhật. Không xóa/đổi dịch vụ PostgreSQL hoặc chuỗi `DATABASE_URL`, `SESSION_SECRET`, `ADMIN_USERNAME`, `ADMIN_INITIAL_PASSWORD` hiện có.
2. Giải nén gói `BINH_MINH_DASHBOARD_NANG_CAP_TOAN_DIEN_20261128.zip` rồi tải **các nội dung bên trong** (không phải bản `.zip`) vào kho mã nguồn GitHub riêng tư `dovannghi89-glitch/dashboard-binh-minh`. Tệp `app/`, `agency_templates/`, `Dockerfile`, `requirements.txt`, biểu tổng hợp... phải ở **thư mục gốc** repository. Giữ nguyên các biến Railway.
3. Railway đang kết nối nhánh `main`. Sau khi GitHub cập nhật và Railway nhận triển khai, vào Railway → `dashboard-binh-minh` → `Deployments` và kiểm tra phiên bản mới đạt `SUCCESS`. Nếu lỗi, dùng bản triển khai cũ (rollback) và xem Logs; không xóa DB.
4. Mở `https://dashboard-binh-minh-production.up.railway.app/health` → phải thấy `{"status":"ok"}`. Sau đó kiểm tra `/dang-nhap`, `/nhap-excel`, `/phe-duyet`, `/chi-tiet-co-quan`, `/nguoi-dung`. Xác nhận tài khoản cũ vẫn đăng nhập và số liệu đã duyệt còn nguyên.
5. Quản trị mở `/nguoi-dung`, tạo **tài khoản mới chỉ riêng** cho Trung tâm Cung ứng dịch vụ công nếu đã thống nhất đưa đơn vị này vào hệ thống. Mã sẽ là `TTCUDVC`.
6. Kiểm tra một file Excel không nhạy cảm bằng tài khoản cơ quan, sau đó Văn phòng duyệt, quan sát chỉ tiêu chuyên ngành tương ứng trong `/chi-tiet-co-quan` và Dashboard tổng quan.
7. Chỉ khi đã được cơ quan cho phép sử dụng hạ tầng Internet ngoài mạng nội bộ mới nạp số liệu công vụ thực tế. Cấu hình sao lưu, phân quyền, và quản lý mật khẩu theo quy chế bảo mật của cơ quan.

## 6. Kiểm thử bản bàn giao

- Script nội bộ `tests/test_system.py` dùng SQLite **tạm thời**, không kết nối Railway hay CSDL thật.
- Test đã kiểm tra: tải 13 mẫu cơ quan, chỉ đơn vị đúng được đọc/ghi, mã trung tâm mới, nhập 52 tuần theo mã, 0 khác rỗng, lũy kế đúng, xem trước và chữ ký kiểm soát xung đột, nạp lại không cộng trùng, không lộ dữ liệu chưa duyệt, chuyển trạng thái duyệt, quản trị công bố ngay, dữ liệu file cũ vẫn nhận được.
- `TONG_HOP` là công thức Excel để người nhập tự xem kết quả; backend **không nạp lại cột tổng hợp** nên không cộng chồng tuần–tháng–quý.
- Chưa kiểm thử trên PostgreSQL production thực, chưa xác nhận tương thích hoàn toàn với dữ liệu đã nhập trên Railway; cần sao lưu và kiểm tra sau triển khai.

## 7. Những giới hạn cần lưu ý

- `THEO_DOI_NHIEM_VU` trong bảng danh mục là mẫu quản lý nhiệm vụ **chưa kết nối tự động** với Dashboard; các chỉ tiêu “nhiệm vụ được giao/hoàn thành/quá hạn” có thể nhập theo tuần để theo dõi tổng số. Nếu muốn quản lý từng đầu việc, người giao, hạn, trạng thái và minh chứng, sẽ cần chức năng quản lý nhiệm vụ riêng.
- Chỉ tiêu đang ở trạng thái **đề xuất**, chưa phải căn cứ báo cáo chính thức nếu chưa được cấp có thẩm quyền xác nhận và chốt nguồn số liệu.
- Phiên bản mới chưa được đẩy tự động lên GitHub/Railway trong cuộc trò chuyện hiện tại; cần cập nhật mã nguồn và xác nhận `SUCCESS` trước khi sử dụng.

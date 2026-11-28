# Gói cập nhật – 3 trường + Trạm Y tế + lao động hợp đồng

## Phạm vi
- Giữ nguyên tên 3 trường theo xác nhận của xã: Trường TH&THCS Bình Minh; Trường TH&THCS An Khương; Trường Mầm non Bình Minh.
- Bổ sung tài khoản/đơn vị `TH_THCS_BINHMINH`, `TH_THCS_ANKHUONG`, `MN_BINHMINH`, `TYT_BINHMINH`; không tạo tài khoản nếu quản trị chưa cấp.
- Bổ sung 90 mã cho 4 đơn vị mới và 8 mã hợp đồng cho hai Văn phòng; **98 mã mới** đều ở trạng thái dự thảo chờ xác nhận.
- Biểu nhập tuần 52 cột, 0 là giá trị, ô trống không báo cáo; `PHÁT SINH` chỉ nhập số của riêng tuần, `THỜI ĐIỂM` nhập số hiện có.

## Cách cập nhật an toàn
1. Sao lưu dữ liệu PostgreSQL và mã nguồn GitHub của phiên bản đang chạy.
2. Tạo nhánh mới trong repo `dovannghi89-glitch/hethongdieuhanhsoxabinhminh` để đối chiếu, **không chép đè ngay nhánh main**.
3. Đối chiếu từng thay đổi trong `app/core.py`, `app/data/proposed_metrics.json`, `app/static/users.js` với phiên bản mới nhất trong repo (gói này dựa trên bản lưu ngày 28/11/2026).
4. Chép 6 template trong thư mục `agency_templates` vào thư mục cùng tên của repo; 12 template cũ không cần thay đổi.
5. Kiểm tra unit test, đăng nhập, phân quyền, tải mẫu, nạp mẫu 0/ô trống, xem trước/xác nhận và phê duyệt bằng CSDL kiểm thử.
6. Sau khi phê duyệt danh mục chỉ tiêu và kiểm chứng dữ liệu cũ không bị ảnh hưởng mới hợp nhất PR để Railway triển khai.

## Không được làm
- Không thay đổi thông tin kết nối DB, mật khẩu, biến môi trường và mã CT/TT/DANG/NS cũ.
- Không nạp file danh sách nhân sự/đảng viên nội bộ. Chỉ tải file `BINH_MINH_<MÃ>_52_TUAN_2025_2030.xlsx`.
- Không cộng số đảng viên từ trường học/trạm một lần nữa vào tổng Đảng bộ: nguồn gốc toàn xã do Ban Xây dựng Đảng quản lý.
- Không gộp HĐLĐ trực tiếp với lao động do đơn vị cung ứng theo HĐ dịch vụ hoặc số biên chế được giao.
- Báo cáo tháng hiện theo mô hình 4–4–5 tuần, không đồng nghĩa tháng dương lịch.

## Tài liệu cần cơ quan xác nhận
Quyết định chức năng, nhiệm vụ và cơ cấu tổ chức của 3 trường, Trạm Y tế; quyết định biên chế/định mức; phân công nhiệm vụ; quyết định ký hợp đồng; biểu thống kê giáo dục/y tế đang báo cáo; danh sách chi bộ được quản lý riêng.

## Giao diện Giáo dục – Y tế
- Trang riêng `/giao-duc-y-te` và API đọc-only `/api/giao-duc-y-te-tong-hop?year=2026&week=52`.
- Hiển thị tổng 3 trường, học sinh/trẻ, giáo viên, số giáo viên HĐLĐ, viên chức; Trạm Y tế hiện số viên chức y tế, HĐLĐ, bác sĩ, lượt khám lũy kế.
- Chỉ sử dụng bản ghi của kỳ đã duyệt, không cho xem danh sách tên; khi thiếu dữ liệu thành phần trả `null` thay vì cộng một phần làm tổng toàn xã.
- Có liên kết từ trang Chỉ tiêu theo cơ quan; không thay thế Dashboard tổng quan đã xây dựng.

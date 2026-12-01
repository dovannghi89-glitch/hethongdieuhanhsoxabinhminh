# V3.3 – Hoàn thiện hệ thống điều hành số Bình Minh
Trạng thái: đặc tả nâng cấp, chưa nghiệm thu/chưa triển khai.
## Phạm vi bắt buộc
1. Mọi sheet nhập liệu nghiệp vụ của 17 đầu mối và biểu quản trị có cột Kế hoạch năm; sheet hướng dẫn/danh mục kỹ thuật ngoại lệ. Chỉ tiêu không được giao để trống, không coi là 0. Giữ nguyên mã, dữ liệu, 52 tuần và khả năng đọc biểu V3.2; thêm cột theo phiên bản hoặc cuối vùng dữ liệu để tránh lệch cột cũ.
2. Kế hoạch theo năm/mã/đơn vị; cơ quan nhập trực tiếp hoặc Excel và cập nhật sau khi xác nhận thay đổi. Không phê duyệt riêng, không khóa kế hoạch, không bắt buộc căn cứ giao; lưu lịch sử trước/sau. Ô trống giữ nguyên. Quy trình duyệt báo cáo tuần không thay đổi. Quản trị được điều chỉnh.
3. Hằng tuần nhập thực hiện đến kỳ: chỉ tiêu cộng dồn nhập lũy kế, chuyển đổi sang phát sinh lưu trữ tương thích V3.2 sau khi đối chiếu quy tắc từng mã; sửa tuần cũ phải kiểm tra các tuần sau và khóa kỳ duyệt. Không cộng các giá trị lũy kế. Chỉ tiêu thời điểm lấy gần nhất; tỷ lệ tính lại từ tử/mẫu khi có, không cộng tỷ lệ; trạng thái giữ nguyên. Không tự chuyển dữ liệu cũ.
4. Hiển thị kế hoạch, thực hiện trong kỳ, lũy kế đến kỳ, còn lại, tỷ lệ/đạt ngưỡng. Mục tiêu giảm dùng <=, mục tiêu tăng dùng >=; kế hoạch 0 không chia 0; thiếu dữ liệu khác 0. So sánh cùng kỳ/cùng đơn vị/cùng định nghĩa. Không coi chưa đạt kế hoạch năm giữa năm là quá hạn khi không có mốc tiến độ.
5. Tải biểu trống hoặc biểu kèm số liệu đã lưu theo năm và quyền; preview, xác nhận, kiểm tra mã, cơ quan, phiên bản, ô trống không xóa, chống ghi đè kỳ khóa. Kiểm thử tất cả 17 biểu.
6. Theo dõi chưa gửi, đang soạn, chờ duyệt, duyệt, trả lại theo tuần/đơn vị. Không tự xác định quá hạn nếu chưa có hạn gửi được quy định. Cảnh báo sai lệch có giải trình; không tự đặt số.
7. Chỉ tiêu tổ chức đảng: Ban Xây dựng Đảng quản lý phân bổ; đối chiếu tổng, không cộng trùng tổng xã; chưa xác định định nghĩa/mã thì không kích hoạt.
8. Danh mục chỉ tiêu có phiên bản, quyền quản trị, đơn vị, kiểu tổng hợp, chiều mục tiêu, ngày hiệu lực, ẩn thay vì xóa; không tự đổi mã/chủ sở hữu/quy tắc dữ liệu lịch sử.
9. Dashboard tổng quan, từng cơ quan, TV, Word/Excel sử dụng cùng nguồn đã duyệt; xuất kế hoạch/thực hiện/tiến độ; ghi rõ kỳ, thời điểm, dữ liệu thiếu và phạm vi. Màn hình 75 inch, điện thoại, máy tính; giữ giao diện hiện hành.
10. Nhiệm vụ V3.0/V3.2: không nhập trùng, đánh dấu thử nghiệm, hủy/lưu trữ có lý do, giữ lịch sử/chốt kỳ; không tự xóa 7 nhiệm vụ thử nghiệm.
11. Bảo mật: kiểm tra quyền phía máy chủ, CSRF, phiên, mật khẩu tạm; không lưu mật khẩu rõ trong mã hoặc file chia sẻ. Đổi thông tin xác thực đã lộ là công việc riêng cần phối hợp. Sao lưu PostgreSQL ngoài máy chủ, kiểm tra phục hồi, không coi backup kỳ là backup toàn DB. Không đưa tài liệu mật lên hệ thống.
## Điều kiện nghiệm thu
- Kiểm thử đơn vị, tích hợp PostgreSQL, 17 tài khoản/biểu, viewer/admin/editor, chặn truy cập chéo, nhập lại không trùng, đồng thời, kỳ khóa, 0 và thiếu, mục tiêu tăng/giảm, sửa số lũy kế, báo cáo tháng/quý/6T/9T/năm, đổi năm, xuất Word/Excel và TV.
- So sánh dữ liệu V3.2 trên bản sao trước/sau; kiểm tra dữ liệu kế hoạch cũ, không thay đổi tài khoản/URL/kiểu giao diện.
- Không hợp nhất main/triển khai Railway trước khi nghiệm thu và được chấp thuận. Danh mục kế hoạch thực tế, quy tắc từng chỉ tiêu và căn cứ giao phải do đơn vị xác nhận.

## Kết quả kiểm thử đã xác nhận (01/12/2026)
- Commit c5dc656eaaed4a393fbca8887ec4d808d7700e31: V3.3 regression run 46661403459, gồm SQLite và PostgreSQL 18, đều success; V3 Excel export checks run 46661403476 success.
- Kiểm thử 17 biểu: một mã hợp lệ đại diện mỗi biểu, cấu trúc 52 tuần, cột kế hoạch, chuyển lũy kế, không phải xác nhận mọi dòng/mọi sheet.
- Kiểm thử API: kế hoạch, nhắc việc, tiến độ báo cáo, phân bổ CT003 cho 26 tổ chức, quyền truy cập các vai trò mẫu. Chưa bao quát toàn bộ 17 tài khoản hoặc thao tác trình duyệt.
## Việc chưa nghiệm thu / còn thiếu
- Biểu quản trị tổng hợp V3: cột kế hoạch và nạp lũy kế; kiểm tra từng sheet nghiệp vụ của 17 biểu.
- Nhập Excel end-to-end: preview/commit, phạm vi kỳ, khóa tuần, ô trống, 0, nhập lại, dữ liệu cũ và xung đột cập nhật.
- Danh mục chỉ tiêu linh hoạt có phiên bản; đối chiếu cùng kỳ; xuất báo cáo kế hoạch Word/Excel; phân loại/lưu trữ nhiệm vụ thử nghiệm: chưa hoàn tất.
- Lãnh đạo xem kế hoạch năm đầy đủ, lịch sử điều chỉnh, giao diện TV/điện thoại, chế độ nhập trực tiếp lũy kế và kiểm tra quy tắc từng mã: cần rà soát.
- Nhắc việc: đã có một ô, 3 cơ quan nhập và quản trị, xuất Excel; chưa nghiệm thu giao diện, chưa liên kết nhiệm vụ V3.2, không có thông báo đẩy.
- Bản sao PostgreSQL thực tế, so sánh dữ liệu trước/sau, backup mới, an toàn thông tin và chấp thuận triển khai: chưa thực hiện.
- Không merge PR #7, không triển khai Railway trước khi đạt điều kiện nghiệm thu.

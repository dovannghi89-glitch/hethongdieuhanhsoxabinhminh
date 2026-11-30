# HỆ THỐNG ĐIỀU HÀNH SỐ ĐẢNG ỦY XÃ BÌNH MINH – V3.0 DỰ THẢO DỮ LIỆU
Ngày 30/11/2026 | Bàn giao giai đoạn chuẩn hóa biểu dữ liệu, chưa nghiệm thu phần mềm.

## 1. Căn cứ và phạm vi
- NHIỆM VỤ BỔ SUNG.docx, 22 trang, mục I–XIV.
- Bộ 18 biểu V2.1 lưu từ 28/11/2026; đọc trực tiếp các sheet NHAP_LIEU_52_TUAN để lấy mã, tên, đơn vị và quy tắc cũ.
- Quy định 299-QĐ/TW ngày 09/6/2025: https://tulieuvankien.dangcongsan.vn/he-thong-van-ban/van-ban-cua-dang/quy-dinh-so-299-qdtw-ngay-0962025-cua-ban-bi-thu-ve-chuc-nang-nhiem-vu-to-chuc-bo-may-co-quan-chuyen-trach-tham-muu-11636
- Nghị định 150/2025/NĐ-CP: https://xaydungchinhsach.chinhphu.vn/nghi-dinh-150-nd-cp-quy-dinh-to-chuc-cac-co-quan-chuyen-mon-thuoc-ubnd-cap-tinh-va-ubnd-xa-phuong-dac-khu-119250613093743964.htm
- Nghị định 370/2025/NĐ-CP sửa đổi: https://xaydungchinhsach.chinhphu.vn/nghi-dinh-so-370-2025-nd-cp-sua-doi-bo-sung-quy-dinh-to-chuc-cac-co-quan-chuyen-mon-thuoc-cap-ubnd-tinh-cap-xa-119260101192109677.htm
Các văn bản trên là nguồn tham chiếu cấp trung ương ban đầu, chưa phải hồ sơ thẩm định hiệu lực và phân công riêng của xã. Chưa có đủ nghị quyết, quyết định chức năng, nhiệm vụ, báo cáo của từng đơn vị để xác nhận danh mục chính thức.

## 2. Kết quả thực hiện
- 455 mã có trong 18 biểu cũ; 156 mã mới đề xuất; tổng danh mục 611 mã duy nhất.
- 603 dòng nhập trong 17 biểu; 8 mã đảng viên chuyên ngành của trường/trạm được giữ trong danh mục để đối chiếu, không nhập lại, chuyển trách nhiệm xác nhận về BXDD. Chưa xác lập ánh xạ từng mã với DANG:; không xóa lịch sử.
- 77 mã DAN: (11 thôn × 7 chỉ tiêu) chuyển từ ADMIN sang VPUB trên danh mục và biểu dự thảo. Biểu ADMIN cũ không phát hành trong gói mới. Đây là chuyển phân công thiết kế, chưa chuyển cơ sở dữ liệu thực tế.
- 17 biểu cơ quan, 1 danh mục gốc có bảng đối chiếu và phân công, 1 biểu quản trị tập hợp, 1 biểu nghị quyết, 1 biểu nhiệm vụ: 21 workbook mới. Không tự đặt chỉ tiêu năm, không tạo nhiệm vụ thật, ô tuần để trống.
- Giữ F:BE = 52 tuần, B3 mã cơ quan, E2 năm, dòng dữ liệu từ 8. 12 kỳ tháng quản trị theo 4–4–5 tuần/quý. TONG_HOP gồm tháng, quý, 6 tháng, 9 tháng, năm; chỉ tiêu phát sinh cộng trong kỳ; chỉ tiêu thời điểm/trạng thái lấy giá trị gần nhất đến cuối kỳ. Chỉ tiêu tỷ lệ cũ tạm giữ phương pháp cũ, cần định nghĩa tử số/mẫu số.
- Nhóm MTTQ có các dòng riêng cho Mặt trận, Hội Phụ nữ, Hội Nông dân, Hội Cựu chiến binh, Đoàn Thanh niên; chưa tạo màn hình hay sheet nhập độc lập để tránh nhập hai lần.

## 3. Kiểm tra đã thực hiện
Xem KIEM_TRA_CAU_TRUC.txt. Kiểm tra đủ 17/17 workbook, mã không trùng, 52 cột tuần, 11.457 công thức tổng hợp, không phát hiện ô lỗi đã lưu trong XML. Thử tính mẫu MTTQ trong môi trường tính thử: phát sinh 2+3=5, thời điểm 0 được giữ và tuần 5 cập nhật 8. Sửa công thức lấy giá trị mới nhất để tránh LOOKUP báo lỗi trong môi trường thử. Không lưu dữ liệu giả lập vào sản phẩm.

## 4. Giới hạn và việc chưa hoàn thành
- Đây là bản dự thảo dữ liệu, không phải bộ cài V3.0, không được nạp vào V2.1. Mã mới chưa có trong METRICS; DAN: vẫn thuộc ADMIN trên V2.1. Cấu trúc mới không bảo đảm tương thích với API cũ.
- Chưa đủ tài liệu để xác nhận từng chỉ tiêu, đơn vị tính, phạm vi, tần suất, nguồn chính thức, tỷ lệ và chỉ tiêu tổng hợp/định tính. Một số mã cũ ghép nhiều đại lượng cần tách theo quyết định nghiệp vụ (CT010, CT016, CT017, CT025, CT056, CT058, CT064, CT065, CT066, CT087...). Không tự sửa cách tính dữ liệu lịch sử. Các mã mới có thể giao thoa với mã cũ; cần phê duyệt nguồn và loại trừ trùng lặp trước khi phát hành.
- Các mã tổng hợp dẫn xuất không có trong biểu nhập cũ (như CT005) không được tái tạo thành ô nhập. Cần bổ sung đầy đủ danh mục chỉ tiêu tự động ở giai đoạn tích hợp.
- Chưa hoàn thiện toàn bộ 25 trường nghiệp vụ danh mục gốc, khóa ô/công thức, sheet tổng hợp riêng từng kỳ, hiển thị ngày cập nhật gần nhất, kiểm tra dữ liệu nâng cao, công thức tỷ lệ từ tử/mẫu, liên kết tự động giữa các workbook và nghị quyết/nhiệm vụ. Biểu quản trị là bảng tập hợp dự thảo, chưa tự đồng bộ các workbook cơ quan.
- Chưa kiểm thử toàn bộ công thức với Excel Windows, PostgreSQL, SQLite, nhập lại file, phân quyền, giao diện, backup/restore; chưa sửa lỗi lũy kế hội nghị, chưa lập trình cá nhân hóa giao diện và chưa tạo bộ cài mới. Không tuyên bố nghiệm thu.
- Môi trường tải GitHub trực tiếp không kết nối được; không có đầy đủ kho mã nguồn V2.1 cục bộ để kiểm thử tích hợp. Không sửa Railway, không hợp nhất mã nguồn, không phát sinh chi phí.

## 5. Cần cung cấp và xác nhận trước khi hoàn thiện
1. ZIP đầy đủ mã nguồn V2.1 hiện hành tải từ GitHub, nếu cần kiểm thử cục bộ.
2. Nghị quyết Đại hội 2025–2030; nghị quyết năm 2026, năm 2027 nếu đã ban hành; chương trình công tác và văn bản giao chỉ tiêu.
3. Quy chế làm việc, quyết định chức năng, nhiệm vụ của 17 đơn vị; báo cáo năm và biểu báo cáo chuyên ngành, ưu tiên VPUB, BXDD, MTTQ, KINHTE, VHXH, HCC.
4. Danh mục tổ chức đảng và ánh xạ các trường/trạm với tổ chức đảng do BXDD quản lý; không cần danh sách cá nhân.
5. Xác nhận các chỉ tiêu dân cư, nguồn số liệu chính, kỳ chốt và phạm vi được phép sử dụng.

## 6. Điều kiện chuyển đổi phần mềm
Thực hiện trên nhánh thử nghiệm riêng. Sao lưu đầy đủ và thử khôi phục. Giữ mã DAN:, chuyển agency ADMIN -> VPUB trong Entry, Report và dữ liệu liên quan theo quy tắc có kiểm soát; nếu đích đã có bản ghi cùng năm/tuần/mã, dừng và lập bảng đối chiếu, không tự ghi đè. Bảo toàn trạng thái duyệt và lịch sử; rà soát các bản sao kỳ trước khi phục hồi. Đối với mã đảng viên trường/trạm, giữ dữ liệu lịch sử và đối chiếu với DANG: theo ánh xạ được duyệt; không cộng hai nguồn. Sau đó cập nhật danh mục, bộ phát biểu, API import, phân quyền và Dashboard; kiểm thử cả PostgreSQL/SQLite với dữ liệu giả lập. Chỉ phát hành sau phê duyệt.

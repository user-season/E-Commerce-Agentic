# Sơ đồ tuần tự hợp nhất

Gộp mỗi nhóm nhiều phần thành một sơ đồ có chung bộ tác nhân và đường sống. Giữ hướng gọi, phản hồi, điều kiện và vòng lặp; đánh số bước liên tục. Không ghép nhiều quy trình khác nhau thành một hình.

| Hình | Quy trình | Trước | Sau | Thông điệp |
|---|---|---:|---:|---:|
| 4.13 | Làm mới phiên và đăng xuất | 2 phần | 1 hình | 13 |
| 4.20 | Người bán giao hàng và khách nhận | 2 phần | 1 hình | 13 |
| 4.23 | Trao đổi tin nhắn khách–shop | 2 phần | 1 hình | 14 |
| 4.24 | Hội thoại và xác nhận thao tác Agent | 2 phần | 1 hình | 16 |
| 4.25 | Agent xử lý lỗi và bảo toàn hội thoại | 2 phần | 1 hình | 13 |
| 4.27 | Trích xuất và hoàn tất dataset | 2 phần | 1 hình | 14 |
| 4.28 | Huấn luyện và theo dõi tác vụ | 2 phần | 1 hình | 15 |

Tổng cộng 98 thông điệp và 10 khung điều kiện/vòng lặp. Báo cáo hiện tại không có nhóm sơ đồ tuần tự chia 3 phần; tất cả 7 nhóm nhiều phần đã tìm thấy đều được xử lý.

## Tệp sử dụng

- `sequence-merged.drawio`: bộ 7 sơ đồ, mỗi quy trình là một trang chỉnh sửa được.
- `hinh_*.drawio`, `hinh_*.svg`, `hinh_*.png`: nguồn chỉnh sửa, vector và ảnh để chèn báo cáo.
- `hinh_*.scene.json`: hình học và nhãn của bản hợp nhất.
- `manifest.json`: ánh xạ hình trong báo cáo, thông điệp đầy đủ từ nguồn và nhãn trình bày rút gọn.
- `report-update.json`: phạm vi cập nhật, kích thước chèn và cỡ chữ thực tế.
- `validation.json`: kiểm tra cấu trúc draw.io.

Báo cáo cập nhật: `rp/Bao_cao_KLTN_Hoa_Xuan_Hoan_gop_so_do_tuan_tu.docx`. Xóa các hình/caption phần tiếp theo, giữ số hình chính, sửa liên kết bookmark và cập nhật mục lục bằng Word. Báo cáo gốc được giữ nguyên.

Nguồn thông điệp: `rp/so_do_ve_lai_2026-11-30/tools/build_diagrams.py`, hàm `build_sequences`. Các nhãn dài được viết gọn khi cần; nguyên văn từng thông điệp vẫn được lưu trong `manifest.json`. Sơ đồ được dựng lại từ danh sách thông điệp đầy đủ, không nối hai ảnh raster. Việc gộp không biến các yêu cầu HTTP độc lập thành một giao dịch; các khung `opt`/`loop` tiếp tục thể hiện điều kiện thực thi.

Mỗi hình được bố trí trong khổ A4 đứng, rộng tối đa 15,5 cm và cao tối đa 22 cm. Cỡ chữ thông điệp sau khi chèn khoảng 8,7–9,6 pt. Không thay đổi các sơ đồ không chia phần hoặc lược đồ cơ sở dữ liệu.

# Bộ nhớ hội thoại

Sơ đồ dùng tại Hình 5.6 của `rp/KLTN_Report_chuan_mau.docx`, cập nhật ngày 05/12/2026 theo cơ chế tóm tắt tích lũy trong cùng hội thoại.

- `conversation-memory.svg`: nguồn vector có thể chỉnh sửa nhãn và hình học.
- `conversation-memory.png`: bản độ phân giải cao để chèn báo cáo.
- `conversation-memory-preview.png`: bản xem nhanh.

Trước lượt, Agent ghép tóm tắt, dữ kiện ghim, lịch sử gần, trạng thái và trang. Sau lượt, phần cũ được gập theo lô khi đủ ngưỡng, hợp nhất vào `running_summary` và `pinned_facts`, rồi lưu qua backend. Trích đoạn là phương án dự phòng khi tóm tắt lỗi. Các giá trị tám tin gần/bốn tin mỗi lô là mặc định; bộ nhớ không dùng chung giữa các hội thoại.

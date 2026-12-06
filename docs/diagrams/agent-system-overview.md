# Sơ đồ tổng quát hệ thống Agent

**Chú thích dùng trong báo cáo:** Hình X. Kiến trúc tổng quát hệ thống trợ lý thương mại điện tử với vòng lặp gọi mô hình và thực thi công cụ, quản lý bộ nhớ hội thoại và xác nhận của người dùng trước các thao tác thay đổi dữ liệu.

## Tệp sử dụng

- `agent-system-overview.png`: ảnh 4200 × 3100 pixel, 300 DPI, nền trắng để chèn vào báo cáo.
- `agent-system-overview.svg`: bản vector, phù hợp khi cần phóng to hoặc in.
- `agent-system-overview.drawio`: các khối, nhãn và đường nối có thể chỉnh sửa trong diagrams.net.
- `agent-system-overview-preview.png`: bản xem nhanh.

## Cách đọc

Frontend gửi yêu cầu qua Backend Gateway đến Agent API. `ChatService` tải ngữ cảnh và chọn profile; `TurnRunner` điều phối vòng lặp LLM–tool. Tool đọc dữ liệu qua API nghiệp vụ; `propose_*` tạo đề xuất. Người dùng xác nhận trên giao diện trước khi `ActionExecutor` thực hiện thao tác ghi bằng JWT của họ.

`HistoryCompactor` chuẩn bị bộ nhớ trước lượt xử lý; `ConversationSummarizer` cập nhật bản tóm tắt sau lượt khi đủ ngưỡng. Lịch sử, state và telemetry được lưu qua backend trên PostgreSQL.

## Đối chiếu với source

- [Khởi tạo và kết nối các thành phần](../../ecom-agent/app/main.py).
- [ChatService](../../ecom-agent/app/application/chat_service.py) và [TurnRunner](../../ecom-agent/app/application/turn_runner.py).
- [ToolRegistry](../../ecom-agent/app/application/tool_registry.py) và [thực thi tool](../../ecom-agent/app/application/tool_execution.py).
- [Đề xuất](../../ecom-agent/app/application/actions/proposals.py) và [thực thi sau xác nhận](../../ecom-agent/app/application/actions/executor.py).
- [Middleware](../../ecom-agent/app/application/middlewares/__init__.py), [summarizer](../../ecom-agent/app/application/summarizer.py) và [mô hình lưu trữ](../../ecom-backend/app/modules/assistant/models.py).

Đối chiếu ngày 02/12/2026, HEAD `32a618e`; mô tả kiến trúc từ source, chưa xác minh bằng chạy hệ thống. Các giá trị 5 vòng tool và 90 giây là mặc định trong code, có thể được cấu hình lại. Các bản xuất được tạo từ cùng tọa độ với file draw.io; không dùng bộ xuất native của draw.io.

# Sơ đồ Agent Service

Bản vẽ theo bố cục tham chiếu của người dùng, không có tiêu đề chung. Bản cập nhật ngày 05/12/2026 được dùng tại Hình 4.4 của `rp/KLTN_Report_chuan_mau.docx`; nhãn Admin phản ánh 12 công cụ chỉ đọc.

- `agent-service-architecture.png`: bản 4200 × 3100 pixel, 300 DPI.
- `agent-service-architecture.svg`: bản vector, nhãn chữ có thể tìm kiếm.
- `agent-service-architecture.drawio`: bản chỉnh sửa khối, nhãn và đường nối.
- `agent-service-architecture-preview.png`: bản xem nhanh 1680 × 1240 pixel.

## Phạm vi và cách đọc

Frontend gửi message qua Backend Gateway tới Agent API. `ChatService` khóa hội thoại, chọn profile và nạp lịch sử/trạng thái. `TurnRunner` dựng ngữ cảnh, gọi mô hình, thực thi tool và đưa kết quả trở lại mô hình. Phản hồi cuối được parse và đối chiếu ID qua backend.

Phản hồi JSON hoặc luồng SSE đi từ Agent qua Backend Gateway rồi mới tới Web UI. Gateway dùng `_proxy_json` hoặc `_proxy_sse` để chuyển tiếp nội dung. `pending_action` cũng nằm trong phản hồi này; nhánh cam từ Gateway tới khối xác nhận biểu diễn UI nhận và hiển thị đề xuất.

`propose_*` tạo `pending_action`. Sau khi người dùng xác nhận trên UI, yêu cầu riêng đi qua Backend Gateway tới `/chat/actions/execute` của Agent để gọi `ActionExecutor`; backend kiểm tra quyền và điều kiện nghiệp vụ trước khi ghi dữ liệu.

`HistoryCompactorMiddleware` chuẩn bị bộ nhớ trước lượt. `ConversationSummarizer` cập nhật tóm tắt sau lượt khi đủ ngưỡng. Lịch sử, state và telemetry lưu qua `BackendConversationStore` vào PostgreSQL của backend. Logging trace có sẵn; xuất JSONL là tùy chọn và không vẽ thành kho dữ liệu riêng.

## Đối chiếu mã nguồn

- `ecom-agent/app/main.py`: cấu hình chạy thực tế; bật proposal tools và summarizer.
- `ecom-agent/app/application/chat_service.py`, `turn_runner.py`: điều phối và vòng lặp.
- `ecom-agent/app/application/tool_registry.py`, `tool_execution.py`: allowlist, validation và thực thi tool.
- `ecom-agent/app/application/agent_profiles.py`: ba mode customer, seller, admin.
- `ecom-agent/app/application/actions/proposals.py`, `executor.py`: ranh giới đề xuất/xác nhận.
- `ecom-agent/app/application/middlewares/history_compactor.py`, `summarizer.py`: rút gọn ngữ cảnh.
- `ecom-agent/app/infrastructure/llm_gateway.py`, `conversation_store.py`: model gateway và lưu trữ.
- `ecom-agent/app/core/config.py`: các giới hạn mặc định trong sơ đồ.
- `ecom-backend/app/modules/assistant/gateway_router.py`: proxy JSON/SSE hai chiều giữa frontend và Agent.
- `ecom-frontend/src/lib/api/services/chatService.ts`: gửi yêu cầu tới backend qua `/assistant/chat/*`.

Đối chiếu trực tiếp tại HEAD `db789aa`, ngày 05/12/2026. Luồng, vị trí các khối và đường nối được giữ nguyên; nhãn Admin đồng bộ giữa SVG, PNG và draw.io. Bản draw.io qua kiểm tra cấu trúc không có lỗi/cảnh báo; PNG được render từ SVG vì không có bộ xuất native draw.io. Chưa chạy lại kiểm thử hệ thống cho lần cập nhật hình.

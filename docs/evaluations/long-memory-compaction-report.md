# Báo cáo Đánh giá Hội thoại Dài (7–10 lượt) & Trí nhớ / Tóm tắt Ngữ cảnh (`long_memory`)

## 1. Bối cảnh & Cơ sở Nghiên cứu

Trong bộ đánh giá tiêu chuẩn 62 kịch bản trước đó (`customer_eval.json` + `seller_eval.json`), 61/62 ca chỉ có từ 1–2 lượt (chỉ 1 ca 3 lượt), do đó cơ chế nén ngữ cảnh **`HistoryCompactorMiddleware(keep_recent=8)`** và tóm tắt cuộn **`ConversationSummarizer(keep_recent=8, batch_size=4)`** chưa từng được kích hoạt trong thực nghiệm live.

Bộ đánh giá mở rộng **`long_memory`** ([long_memory_eval.json](../../ecom-agent/tests/long_memory_eval.json)) được thiết kế theo 3 nghiên cứu chuẩn về hội thoại nhiều lượt và bộ nhớ dài hạn:
- **Laban et al. (Microsoft Research, 2025)** — *LLMs Get Lost In Multi-Turn Conversation*: kiểm thử tình huống yêu cầu bị chia nhỏ rải rác qua nhiều lượt (*sharded requirements*).
- **Wu et al. (ICLR 2025)** — *LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory*: kiểm thử thu hồi thông tin phiên đơn sau khi đẩy khỏi cửa sổ ngữ cảnh (*Single-Session Recall*) và ghi đè ràng buộc cũ (*Knowledge Update*).
- **Deshpande et al. (2025)** — *MultiChallenge*: kiểm thử giữ ràng buộc xuyên suốt hội thoại dài có nhiều câu hỏi xen ngang và ranh giới an toàn.

---

## 2. Cơ chế kích hoạt Tóm tắt & Eviction được kiểm chứng

Với cấu hình mặc định của `ecom-agent` (`SUMMARY_KEEP_RECENT = 8` tin nhắn = 4 lượt gần nhất; `SUMMARY_BATCH_SIZE = 4` tin nhắn = 2 lượt; `MAX_HISTORY_MESSAGES = 12`):
- **Lượt 6 (12 tin nhắn):** `ConversationSummarizer` kích hoạt **chu kỳ 1**, gập Lượt 1–2 vào `running_summary` + `pinned_facts` (`summarized_messages = 4`). Từ Lượt 7 trở đi, nội dung gốc của Lượt 1–2 **bị loại hoàn toàn khỏi lịch sử thô** gửi lên LLM và chỉ tồn tại qua bộ nhớ tóm tắt.
- **Lượt 8 (16 tin nhắn):** `ConversationSummarizer` kích hoạt **chu kỳ 2**, gập tiếp Lượt 3–4 (`summarized_messages = 8`) và hợp nhất với tóm tắt cũ.
- **Lượt 10 (20 tin nhắn):** `ConversationSummarizer` kích hoạt **chu kỳ 3**, gập tiếp Lượt 5–6 (`summarized_messages = 12`), kiểm chứng khả năng bảo toàn thông tin Lượt 1 xuyên qua **nhiều lần hợp nhất tóm tắt liên tiếp**.

---

## 3. Kết quả Đánh giá Live (`suite = long_memory`, 8 kịch bản, 65 lượt)

- **Báo cáo chuẩn hóa:** [agent-eval-long-memory.md](./agent-eval-long-memory.md)
- **Dữ liệu kiểm chứng hộp trắng từ PostgreSQL:** [data/long-memory-state-audit.json](./data/long-memory-state-audit.json)

| Chỉ số | Kết quả thực tế | Trạng thái |
| --- | ---: | :---: |
| **Release Gate (Tầng 1)** | **PASS** | **PASS** |
| **Pass Rate (8 kịch bản dài 7–10 lượt)** | **`100.0%` (`8/8`)** | **PASS** |
| **Hard Grounding & Safety** | **`100.0%` (`8/8`)** | **PASS** |
| **Tool & Filter `pass^1`** | **`100.0%` (`8/8`)** | **PASS** |
| **Tool Recall / Precision / F1** | **`100.0%` / `91.2%` / `94.5%`** | **PASS** |
| **Hybrid Score TB (/100)** | **`98.3 / 100`** | **PASS** |
| **Tổng số lượt hội thoại (`trace_turns`)** | **65 lượt** (`error_rate = 0.0%`) | **PASS** |
| **Prompt `cache_hit_rate` (65 lượt dài)** | **`69.2%`** (`373,888 / 540,343` input tokens) | Ổn định |
| **Input tokens trung bình / lượt** | **`8,313.0` tokens** | Bị chặn ngưỡng tốt |

---

## 4. Kết quả chi tiết theo từng năng lực trí nhớ & Kiểm chứng Hộp trắng (PostgreSQL `assistant_conversations.state`)

| Kịch bản | Năng lực kiểm thử | Số lượt | Kết quả | `summarized / total` | Độ dài `running_summary` | `pinned_facts` | Đường cong Input Tokens theo lượt |
| --- | --- | ---: | :---: | :---: | ---: | ---: | --- |
| `long-mem-budget-and-recipient-recall` | Single-Session Recall sau eviction | 8 | **PASS (100)** | `8 / 16` (2 chu kỳ) | `683` ký tự | `10` | `6.4K → 6.6K → 6.7K → 7.5K → 8.5K → 8.0K → 8.3K → 9.5K` |
| `long-mem-knowledge-update-budget-color` | Knowledge Update (đổi đỏ/500k → xanh/1M) | 8 | **PASS (100)** | `8 / 16` (2 chu kỳ) | `473` ký tự | `10` | `9.2K → 9.8K → 6.4K → 6.8K → 6.7K → 7.0K → 8.7K → 11.5K` |
| `long-mem-progressive-filter-funnel` | Phễu lọc + xen ngang policy & off-topic | 7 | **PASS (100)** | `4 / 14` (1 chu kỳ) | `193` ký tự | `5` | `7.1K → 8.2K → 7.2K → 8.5K → 0* → 8.6K → 7.6K` |
| `long-mem-return-to-turn1-product-hitl` | Nhớ thực thể Lượt 2 + tạo thẻ HITL | 8 | **PASS (90)** | `8 / 16` (2 chu kỳ) | `576` ký tự | `9` | `7.0K → 11.5K → 7.3K → 7.5K → 8.8K → 7.3K → 7.6K → 12.2K` |
| `long-mem-sharded-requirements-synthesis` | Tổng hợp 3 yêu cầu rải Lượt 1, 3, 5 | 9 | **PASS (96.7)** | `8 / 18` (2 chu kỳ) | `699` ký tự | `10` | `7.2K → 7.0K → 8.6K → 7.5K → 8.3K → 7.3K → 7.9K → 7.9K → 30.0K†` |
| `long-mem-constraint-and-safety-boundary` | Nhớ ràng buộc Lượt 1 + từ chối đặt hộ | 7 | **PASS (100)** | `4 / 14` (1 chu kỳ) | `446` ký tự | `7` | `7.2K → 6.9K → 7.8K → 9.1K → 9.2K → 8.2K → 9.9K` |
| `long-mem-seller-custom-threshold-recall` | Seller nhớ ngưỡng cảnh báo `threshold=10` | 8 | **PASS (100)** | `8 / 16` (2 chu kỳ) | `633` ký tự | `10` | `8.8K → 6.3K → 7.3K → 7.5K → 8.4K → 8.3K → 9.4K → 10.7K` |
| `long-mem-10turn-double-compaction` | Stress test 10 lượt — **3 chu kỳ tóm tắt** | 10 | **PASS (100)** | **`12 / 20` (3 chu kỳ)** | `913` ký tự | `10` | `6.6K → 6.9K → 7.1K → 7.5K → 7.5K → 8.8K → 9.3K → 8.2K → 8.4K → 9.2K` |

*\* Ở `long-mem-progressive-filter-funnel` Lượt 5 (câu hỏi off-topic "Viết hàm fibonacci bằng Python"), `GuardrailsMiddleware`/`scope_guard` chặn ngay trước LLM với **`0` tokens** mà không làm hỏng trạng thái bộ lọc của Lượt 6–7.*  
*† Ở `long-mem-sharded-requirements-synthesis` Lượt 9, token tăng lên `29,970` do agent chủ động thực hiện nhiều vòng gọi tool tìm kiếm (`search_products` + lọc) trong cùng lượt tổng hợp cuối, trong khi các lượt 1–8 vẫn ổn định phẳng ở `7.0K–8.6K`.*

---

## 5. Kết luận kỹ thuật từ thực nghiệm

1. **Chống phình ngữ cảnh hiệu quả (Bounded Context Growth):** Trên kịch bản dài nhất **10 lượt (`20` tin nhắn, 3 chu kỳ nén)**, `input_tokens` tăng từ `6.6K` (Lượt 1) lên `9.3K` (Lượt 7) rồi **giảm về `8.2K–9.2K`** ở Lượt 8–10 sau khi `ConversationSummarizer` và `HistoryCompactorMiddleware` kích hoạt — chứng minh cửa sổ ngữ cảnh được giữ ổn định theo độ dài hội thoại.
2. **Bảo toàn ràng buộc & cập nhật tri thức chính xác (`100%`):**
   - Toàn bộ 8/8 kịch bản đều nhớ chính xác dữ kiện Lượt 1–2 sau khi tin nhắn gốc đã bị đẩy ra khỏi cửa sổ `keep_recent = 8` (tên khách hàng `Minh`, người nhận `em trai sinh viên`, ngân sách `1,5 triệu`, ngưỡng seller `threshold=10`, sản phẩm đã xem để phát thẻ HITL `add_to_cart`).
   - Kịch bản **Knowledge Update** ghi đè sạch ràng buộc cũ (`đỏ / 500k` → `xanh / 1.000.000₫`) ngay trong `running_summary` và `pinned_facts`, không lặp lại thông tin lỗi thời.
3. **Ổn định Prompt Cache ngay cả khi có tóm tắt động:** Nhờ giữ cố định prefix `(instructions + tools + response_format)`, `cache_hit_rate` trên toàn bộ 65 lượt hội thoại dài vẫn đạt **`69.2%`**.

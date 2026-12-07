# Rà soát nội dung báo cáo so với phiên bản hiện tại

Ngày rà soát: 05/12/2026. Mốc mã nguồn: `db789aa` trên nhánh `dev`.

**Trạng thái sau chỉnh sửa:** Các cập nhật nội dung, bảng kết quả, sơ đồ, trích dẫn và mục lục đã được áp dụng vào `rp/KLTN_Report_chuan_mau.docx`. Bản cập nhật được kiểm tra bằng Word, gồm 258 trang so với 259 trang trước đó; giữ 88 hình và 11 công thức. Precision@5 trong tài liệu benchmark Markdown cũng đã được đồng bộ với dữ liệu thô. Nội dung rà soát bên dưới giữ như ảnh chụp trước chỉnh sửa; các giới hạn về việc chưa chạy lại live evaluation vẫn còn hiệu lực.

## 1. Phạm vi và kết luận

Đã đối chiếu nội dung và bảng của cả `rp/KLTN_Report.docx` và `rp/KLTN_Report_chuan_mau.docx`; bản chuẩn mẫu là bản chính để định vị các mục dưới đây. Đã đọc Abstract, Tóm tắt, mục 1.4 và Bảng 1.2 hiện tại, bao gồm các đoạn người dùng đã chỉnh sửa. Đã kiểm tra các ảnh nhúng liên quan đến kiến trúc, Agent, Recommendation, bộ nhớ và cache; ảnh trong hai bản báo cáo giống nhau.

Báo cáo phản ánh khá đúng kiến trúc nền tảng và các đợt đánh giá trước, nhưng chưa đồng bộ với ba nhóm kết quả mới: Admin Copilot, hội thoại dài và chất lượng truy xuất BM25F/hybrid. Một số mô tả thuật toán vẫn thuộc phiên bản cũ. Các kết quả cũ không tự mất giá trị; cần ghi rõ đợt đo và phạm vi áp dụng.

Lượt rà soát này không sửa hai tệp Word hoặc mã nguồn ứng dụng.

## 2. Các kết quả cần bổ sung

| Nhóm | Bằng chứng hiện có | Cách diễn giải phù hợp |
|---|---|---|
| Agent khách hàng/người bán | Một lần: 61/62; lặp ba lần: 60/62 đạt cả ba, 184/186 lần thử đạt | Giữ kết quả của đợt đo cũ. Bộ 62 kịch bản không bao gồm hai suite mới. Chưa thấy bằng chứng chạy lại toàn bộ bộ này sau các thay đổi BM25F và Admin mới nhất. |
| Admin Copilot | 13/13 kịch bản; 12 công cụ chỉ đọc; Precision/Recall/F1/Exact Match đều 1; P50 9.735 ms, P95 15.109 ms | Đạt các điều kiện Tầng 1 trên suite `admin`, k = 1. Mô hình giám khảo chưa bật. Không suy rộng thành hệ thống luôn đúng hoặc không thể lộ dữ liệu cá nhân. |
| Hội thoại dài | 8/8 kịch bản, 65 lượt, mỗi kịch bản 7–10 lượt; Precision 0,912, Recall 1, F1 0,945, Exact Match 0,75 | Có bằng chứng duy trì và cập nhật ràng buộc trong một hội thoại sau nhiều lần tóm tắt. Chưa đánh giá bộ nhớ xuyên hội thoại hoặc hội thoại dài hàng trăm lượt. |
| Truy xuất sản phẩm | 20 truy vấn, 5 nhóm, 3 chế độ, catalog 1.298 sản phẩm; 12 kiểm tra sắp xếp giá đều đạt | Là benchmark nội bộ mới về chất lượng xếp hạng, bổ sung cho benchmark cache/pool cũ. Chưa có nhánh vector-only và chưa phải đánh giá khả năng khái quát trên tập truy vấn độc lập lớn. |
| Kiểm thử phần mềm | Tài liệu BM25F ghi Backend 212/212; tài liệu Admin ghi Agent 182/182 và Backend 4/4 cho riêng `test_admin_orders.py` | Bảng 596/596 ngày 28/11 là kết quả lịch sử. Không cộng số kiểm thử ở các đợt/phạm vi khác nhau thành tổng mới chưa được xác minh. |

Nguồn kết quả:

- [Admin: dữ liệu thô](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/data/admin-copilot-eval.json).
- [Hội thoại dài: báo cáo chuẩn hóa](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/agent-eval-long-memory.md) và [trạng thái sau thực nghiệm](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/data/long-memory-state-audit.json).
- [Truy xuất: dữ liệu thô](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/data/ir-retrieval-benchmark.json).
- [Agent một lần](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/agent-eval-post-part1-fixes.md) và [Agent ba lần](D:/1_IUH/KLTN/KLTN_Code/docs/evaluations/agent-eval-k3-stability.md).

## 3. Ma trận những phần cần chỉnh

| Vị trí trong báo cáo | Phát hiện | Hướng chỉnh |
|---|---|---|
| Abstract và Tóm tắt | Các đoạn đã viết lại trình bày đúng bốn ứng dụng, ba vai trò và Admin chỉ đọc, nhưng kết quả vẫn chỉ gồm Agent 62 ca và Recommendation cũ. | Giữ cách diễn đạt hiện tại; bổ sung ngắn kết quả truy xuất và hai suite mới, kèm phạm vi. Không thay kết quả 61/62 bằng 100% của suite nhỏ hơn. |
| 1.4.1, 1.4.2 và Bảng 1.2 | Phần đánh giá Agent chủ yếu nêu khách hàng/người bán; đánh giá tìm kiếm tập trung thời gian HTTP. | Giữ bốn hướng nghiên cứu. Mở rộng bằng chứng của hướng Agent sang Admin và hội thoại dài; hướng truy xuất bổ sung NDCG@5, MRR@5, Precision@5, Recall@5. Không cần tạo thêm chủ đề lớn. |
| 2.12 | Công thức mô tả tổng `1/(60 + rank)` chưa có trọng số; chưa trình bày nhánh BM25F tiếng Việt. | Thêm BM25F theo trường, chỉ mục có dấu/bỏ dấu, fuzzy 3-gram và RRF có trọng số thích ứng. Phân biệt kiến thức RRF tổng quát với biến thể được sử dụng trong hệ thống. |
| 4.14 và hình cache/pool | Hình vẫn ghi “pgvector và SQL keyword” và lỗi embedding thì “chỉ keyword”. | Luồng chính hiện là BM25F + pgvector; lỗi embedding vẫn dùng BM25F khi có ứng viên. SQL keyword là chế độ riêng/nhánh dự phòng khi cả hai nguồn không có ứng viên. Cache vector và HTTP pool vẫn giữ nguyên vai trò. |
| 2.4, 4.4, 5.6; Bảng 2.4/5.6 và Hình 5.6 | Văn bản mô tả trích ngắn lịch sử cho lượt hiện tại, trong khi Hình 4.4 đã có `ConversationSummarizer`, `running_summary`, `pinned_facts`. | Mô tả tóm tắt ngữ nghĩa tích lũy, hợp nhất ký ức cũ với các tin được gập, lưu vào state và nạp lại ở lượt sau. Trích đoạn chỉ là phương án dự phòng. Đồng bộ chữ, bảng và hình. |
| Phần phạm vi Admin ở Chương 3–5 và nhãn Admin trong Hình 4.4 | Mô tả còn khái quát hoặc chỉ liệt kê nhóm dashboard/health/AI/chờ duyệt. | Bổ sung khả năng đọc hồ sơ người bán chờ duyệt, chi tiết sản phẩm/gian hàng, đơn toàn sàn, AI turns, audit logs và tổng quan Recommendation. Giữ ranh giới chỉ đọc; trình bày DTO rút gọn, loại các trường PII đã biết và suy giảm từng phần. |
| 5.19.2, 5.19.7 | Còn xem Admin là phạm vi mở rộng chưa có số đo. | Tách ba suite: bộ khách hàng/người bán, `admin`, `long_memory`; nêu số ca, số lượt, k, cách chấm và nguồn vết riêng. |
| 5.20, Bảng 5.22 và Phụ lục A–C | Thiết lập chủ yếu thuộc các đợt cũ; thiếu BM25F, trọng số thích ứng và hai suite mới. | Ghi riêng cấu hình theo từng đợt. Bổ sung ngày chạy, commit/image nếu có, model, dataset/catalog, nhãn, trạng thái cache và đơn vị thời gian; không suy ra cấu hình lịch sử từ mặc định hiện tại. |
| 7.1 và Bảng 7.1 | 596/596 đã ghi rõ ngày 28/11, vì vậy không phải số sai; tuy nhiên không đại diện kiểm thử phiên bản 05/12. | Giữ nhãn lịch sử hoặc thay bằng một đợt chạy hoàn chỉnh mới có log. Phân biệt kiểm thử toàn bộ thành phần với bốn kiểm thử Admin có mục tiêu. |
| 7.2 và 7.7 | Chưa có kết quả Admin và hội thoại dài; Bảng 7.8 ghi “chưa đo admin”. | Bổ sung hai nhóm kết quả và sửa nhận định này. Giữ điều kiện chấp nhận chưa đạt của đợt 62 ca/k = 3; PASS của các suite mới không thay đổi kết luận lịch sử đó. |
| 7.5 | Chỉ đánh giá cache/pool, phần cuối vẫn đặt đánh giá chất lượng truy xuất ở tương lai. | Giữ benchmark cache/pool như một đợt riêng; thêm benchmark IR mới. Không ghép latency 480,1 ms cũ với warm P50 41,66 ms mới thành một phép đối chứng duy nhất. |
| 8.1, Bảng 8.1 và 8.2 | Tổng kết chưa có kết quả mới; hướng phát triển vẫn gồm việc đánh giá Admin và truy xuất mà nay đã làm một phần. | Chuyển phần đã làm sang kết quả; hướng tiếp theo tập trung tập độc lập lớn hơn, nhiều lần lặp, judge/người chấm, vector-only, ablation và E2E HITL. |
| Mở đầu Chương 7 và Chương 8 | Còn cụm “câu hỏi nghiên cứu”, trong khi 1.4 và 7.7 đã chuyển sang “nội dung nghiên cứu”. | Đồng bộ thuật ngữ với cấu trúc người dùng đã chọn. |

## 4. Những điểm phải xử lý thận trọng trong tài liệu đánh giá mới

### 4.1 Precision@5 trong bản Markdown không khớp JSON

Đã tính lại Precision@5 từ `top5[].grade > 0` cho cả 20 truy vấn mỗi chế độ. Kết quả khớp JSON:

| Chỉ số | keyword | bm25 | hybrid |
|---|---:|---:|---:|
| NDCG@5 | 0,1958 | 0,8253 | 0,9251 |
| MRR@5 | 0,2500 | 0,8933 | 1,0000 |
| Precision@5 | **0,0900** | **0,6500** | **0,7500** |
| Recall@5 | 0,1225 | 0,4748 | 0,5784 |
| Recall_capped@5 | 0,1225 | 0,7625 | 0,9000 |
| Warm P50, ms | 34,08 | 25,70 | 41,66 |
| Warm trung bình, ms | 38,36 | 25,81 | 661,01 |

`hybrid-retrieval-bm25f-report.md`, dòng Precision@5, hiện ghi 0,1200 / 0,6200 / 0,7800. Khi cập nhật báo cáo phải dùng số đã đối chiếu ở trên và chỉnh lại mọi chênh lệch/tỷ số suy ra từ Precision.

Không ghi Recall = 0,9 mà bỏ chữ “capped”. Không gọi warm P50 41,66 ms là thời gian trung bình. Nhãn hiện là nhãn nội bộ theo quy tắc; chưa xác minh độc lập toàn bộ nhãn trên catalog. Dữ liệu thô có kiểm tra `price_asc`/`price_desc`; không dùng 12 ca này làm bằng chứng riêng rằng mọi kiểu sắp xếp đều đã được benchmark trực tiếp.

### 4.2 PASS theo quy tắc khác với chất lượng ngữ nghĩa đã được chấm

Hai suite mới chưa bật judge. Những cụm “Hybrid Score 70% Code / 30% Judge” ở tiêu đề bảng sinh tự động không có nghĩa kết quả thực tế đã dùng judge. Kết quả Admin 100/100 và hội thoại dài 98,3/100 cần được trình bày là điểm quy tắc trong các đợt này.

Các kiểm tra không phát hiện lỗi PII/bám dữ liệu trong những ca đã chạy không đủ chứng minh mọi phản hồi luôn không bịa hoặc không thể lộ PII. Code loại các khóa nhạy cảm đã biết, vẫn giữ một số định danh và tên phục vụ nghiệp vụ.

### 4.3 Đơn vị độ trễ và giới hạn thời gian

`runner.py` bắt đầu đồng hồ trước vòng gửi mọi message trong kịch bản và dừng sau vòng này. Vì vậy, P50 91.523,5 ms và P95 105.547 ms của `long_memory` là thời gian **toàn kịch bản**, không phải mỗi lượt. Không so trực tiếp chúng với P50 của một truy vấn tìm kiếm.

Phụ lục A nói thời gian tối đa một lượt là 90 giây cần chính xác hơn: timeout 90 giây bao quanh vòng LLM/tool trong `TurnRunner`; nạp hội thoại, hoàn tất dữ liệu, tóm tắt sau lượt và lưu dữ liệu không cùng nằm trọn trong khối timeout đó.

### 4.4 Token và chi phí tóm tắt

`TurnRunner` cộng usage vào trace của các vòng mô hình trả lời. `ConversationSummarizer` gọi mô hình riêng sau đó và chưa cộng usage của lần tóm tắt vào cùng trace. Vì vậy, các token thống kê từ trace không nên được diễn giải là toàn bộ chi phí mô hình của luồng có tóm tắt.

Trong dữ liệu hội thoại dài có lượt 29.970 input token do nhiều vòng công cụ. Không kết luận có trần cứng 8–9 nghìn token/lượt hoặc đã chứng minh giảm chi phí nhân quả nếu chưa có cấu hình không tóm tắt để đối chứng.

## 5. Những phần hiện vẫn phù hợp

- Kiến trúc bốn ứng dụng: Frontend, Commerce Backend, Agent, Recommendation; các worker và kho dữ liệu trong Compose vẫn phù hợp về trách nhiệm.
- Yêu cầu và phản hồi chat/SSE đều đi qua Backend Gateway. Luồng xác nhận HITL là yêu cầu riêng; backend kiểm tra quyền/trạng thái trước thao tác nghiệp vụ.
- Admin chỉ đọc vẫn đúng. Thay đổi mới mở rộng công cụ và phạm vi dữ liệu đọc, không biến Admin Copilot thành công cụ tự ghi.
- Hình 4.5 và mô tả Recommendation: trích xuất đơn gian hàng DELIVERED, snapshot Parquet/manifest, worker, TF-IDF/cosine, mua cùng, đánh giá theo thời gian, refit và kích hoạt riêng; hydration/lọc tồn/fallback tại backend vẫn phù hợp.
- Kiểm đếm tĩnh mô hình ORM gồm cột kế thừa và cột `Mapped` suy ra, loại relationship, khớp 45 bảng, 309 cột, 57 FK. Đã đối chiếu tên cột với SVG ERD; không thấy lý do đổi tổng số này. Đây là đối chiếu mô hình nguồn, chưa phải kiểm tra schema của DB đang chạy.
- Phần 7.3–7.4 thảo luận NDCG@10 nội dung 0,1217 cao hơn hybrid 0,0767 có phạm vi hợp lý. Chưa tìm thấy artifact Recommendation mới hơn đủ để thay kết quả này. Không dùng NDCG@5 của tìm kiếm thay NDCG@10 của gợi ý.
- Các giới hạn chưa có judge, hiệu chuẩn người chấm, nghiên cứu người dùng và đánh giá trọn luồng sau xác nhận HITL vẫn cần giữ.
- Cấu hình benchmark embedding sau tối ưu 5 giây và mặc định vận hành 8 giây đã được báo cáo phân biệt đúng; không phải mâu thuẫn cần sửa thành cùng một giá trị.

Về hình thức, ảnh Hình 4.1 đang nhúng vẫn là bản biểu tượng cũ, chưa có bộ logo React/Qwen/OpenAI/PostgreSQL/MinIO/FastAPI như tệp `docs/diagrams/system-architecture/naoh-system-architecture.png` hiện có. Cả hai bản Word dùng cùng ảnh cũ. Đây là điểm đồng bộ ảnh theo yêu cầu trước, tách biệt với tính đúng của luồng kiến trúc.

## 6. Thứ tự cập nhật đề nghị

1. Chốt nguồn số liệu: giải quyết Precision@5; gắn từng kết quả với suite, mẫu số, ngày chạy và phiên bản có bằng chứng.
2. Đồng bộ mô tả tìm kiếm và bộ nhớ, bảng công cụ Admin, hình cache/pool và Hình 5.6. Bổ sung cơ sở lý thuyết BM25F và tài liệu tham khảo tương ứng nếu trình bày công thức mới.
3. Cập nhật thiết lập ở Chương 5; bổ sung kết quả vào Chương 7 theo từng nhóm, giữ rõ benchmark lịch sử.
4. Cập nhật Abstract/Tóm tắt theo nội dung người dùng đã viết, Bảng 1.2, Bảng 7.8 và kết luận; đổi các hướng phát triển đã hoàn thành một phần thành giới hạn còn lại.
5. Nếu cần giữ độ dài, thay đoạn mô tả cũ và dùng bảng so sánh chung; giảm phần lặp giữa 7.2, 7.7 và 8.1 thay vì thêm chương mới.
6. Muốn kết luận về toàn bộ phiên bản hiện tại: cần một đợt kiểm thử đầy đủ trên cùng commit và chạy lại suite khách hàng/người bán sau các thay đổi mới. Đây là bước xác nhận tiếp theo, chưa được thực hiện trong lượt rà soát.

## 7. Giới hạn xác minh

Không chạy lại live evaluation, không gọi nhà cung cấp mô hình, không chạy lại toàn bộ test suite. Docker Engine không truy cập được trong môi trường này, nên chưa xác nhận container đang chạy, schema thực tế, artifact/model active hiện tại hoặc kết quả huấn luyện mới trong MinIO. Trace Admin có ảnh chụp trạng thái Recommendation tại thời điểm chạy, nhưng không thay thế xác minh registry hiện thời.

Đã thử truy vấn/cập nhật GitNexus trước khi đọc nguồn: graph cũ chậm một commit, tìm kiếm FTS lỗi thư viện Windows; thao tác cập nhật kết thúc với lỗi quyền ghi registry. Các nhận định quan trọng ở trên được kiểm tra trực tiếp bằng nguồn và dữ liệu lưu trong repository, không suy diễn từ kết quả graph rỗng.

Không kiểm chứng độc lập độ đúng của mọi nhãn relevance, các tài liệu tham khảo trên Internet hoặc toàn bộ bố cục từng trang. Các định vị dùng số mục/bảng/hình; không dùng số trang chưa được render lại sau chỉnh sửa của người dùng.

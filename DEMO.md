# demo marketplace

## 1. Tài khoản

| Vai trò | Email | Mật khẩu | Phạm vi |
|---|---|---|---|
| Customer | `customer.demo@example.com` | Demo-Customer-7pQ4!29x | Khách hàng Demo - Minh Anh |
| Seller | `mock.seller1@naoh.com` | Demo-Seller-8vR6!43z | Chủ shop Công Nghệ Số TechZone |

## 2. Khởi chạy

Tại thư mục gốc, luôn dùng cùng hai Compose file:

```sh
docker compose -f docker-compose.yml up -d --build --wait
docker compose -f docker-compose.yml --all
```

- Frontend: http://localhost:5173
- Đăng nhập: http://localhost:5173/auth/login (không phải `/login`).
- Backend/OpenAPI: http://localhost:8000/docs
- Agent: http://localhost:8002/health
- Recommendation readiness: http://localhost:8001/api/v1/health/ready

Override chỉ bật agent và sửa proxy frontend sang `http://agent:8002`. Các cổng host bind loopback. Giữ nguyên cấu hình local `.env`, `ecom-agent/.env.agent`, `ecom-recommendation/.env.recommendation`; không in secret khi kiểm tra Compose.

**Không chạy `down -v`, không reset volume, không replay seed cũ lên database đang dùng.** `minio-init` exit 0 là bình thường; worker không có Docker healthcheck, cần xác nhận bằng kết quả job.

## 3. Bộ dữ liệu

File riêng: `ecom-backend/init-db/07-demo-personas.sql`. Chạy tường minh bằng **psql**, không tự chạy khi mở container. Cần migration `0011` và dữ liệu nguồn tương ứng seed 03/05/06 đã có; không phải bootstrap database trống.

Seed tạo/liên kết:

- Một customer active, CUSTOMER role, một địa chỉ mặc định giả lập tại Gò Vấp.
- Seller hiện có đúng UUID/email sở hữu TechZone; không tạo seller trùng lặp.
- Năm đơn `DEMO-HISTORY-001` đến `005`: 10 shop-order DELIVERED, 10 dòng hàng, 5 thanh toán. Giỏ đa shop với điện thoại DemoPhone và ốp DemoCase cho recommendation.
- Hai wishlist, theo dõi TechZone, một bàn phím Logitech không dây trong giỏ.
- Một hội thoại customer ↔ seller, hai tin nhắn minh họa, một review 5 sao ghi rõ giả lập, một thông báo.
- Seller tái sử dụng catalog: 134 sản phẩm đã duyệt, một bản nháp lúc kiểm tra.

Seed không sửa catalog, đơn nguồn hay tồn kho; lịch sử sao chép không trừ kho lần hai. UUID cố định, chạy lại không nhân bản dòng dữ liệu. Chạy lại **đổi hash và thu hồi refresh session của đúng hai tài khoản demo**, nên seed trước khi đăng nhập trình diễn. Access JWT đã cấp vẫn có hiệu lực đến hết hạn. Không dùng seed để reset tiến trình trình diễn.

### Nạp seed khi cần

Database hiện tại **đã nạp và kiểm tra chạy lại**; không cần seed mỗi lần mở demo. Trên môi trường local tương đương:

1. Chuẩn bị `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD`, `DEMO_SELLER_EMAIL`, `DEMO_SELLER_PASSWORD`; email khớp bảng tài khoản trên.
2. Sinh Argon2id bằng helper `app.core.security.hash_password` trong backend. Không tự đặt hash giả, không ghi plaintext vào SQL.
3. Truyền hai biến psql `customer_password_hash`, `seller_password_hash`, chạy file. Giao diện lệnh minh họa (placeholder, **không chạy nguyên văn**):

```sh
psql -X -v ON_ERROR_STOP=1 \
  -v customer_password_hash='<ARGON2ID_CUSTOMER>' \
  -v seller_password_hash='<ARGON2ID_SELLER>' \
  -f ecom-backend/init-db/07-demo-personas.sql '<LOCAL_DATABASE_CONNECTION>'
```

Ưu tiên stdin/script local để tránh hash/connection secret trong shell history. SQL quote literal bằng `:'variable'`, dùng transaction và dừng khi prerequisite sai. Thiếu dataset hoặc identity xung đột thì kiểm tra, không bỏ guard.

## 4. Kịch bản 20–25 phút

Mở hai browser profile hoặc hai trình duyệt cho customer/seller, tránh nhầm phiên.

### A. Bối cảnh — 2 phút

1. Đăng nhập customer, mở địa chỉ, wishlist, lịch sử đơn.
2. Nêu rõ dữ liệu giả lập liên kết xuyên suốt, không chỉ catalog tĩnh.
3. Mở `DEMO-HISTORY-001`, chỉ rõ hai shop và các dòng hàng/biến thể.

### B. Customer Assistant — 4 phút

1. Mở trợ lý đúng customer mode.
2. Prompt: **“Tôi cần bàn phím làm việc văn phòng dưới 700.000đ. Hãy tìm các lựa chọn còn hàng và so sánh giá, biến thể; không tự đặt hàng.”**
3. Đối chiếu sản phẩm, giá và biến thể với trang chi tiết; không hứa mọi prompt luôn trả cùng văn bản.
4. Sản phẩm neo: **Bàn phím Logitech không dây đa thiết bị**, [mở trang đã kiểm tra](http://localhost:5173/products/00000006-0000-0000-0007-000000000058); SKU `DEMO-CATALOG-0058-1`, tiêu chuẩn/bạc, giá 420.000đ lúc kiểm tra. Frontend dùng UUID trong URL, không dùng slug `demo-catalog-0058`. Ảnh catalog là placeholder minh họa, không phải ảnh sản phẩm chuẩn.

### C. COD và xử lý đơn — 6 phút

1. Customer mở giỏ, chọn một dòng bàn phím, địa chỉ demo, COD.
2. Kiểm tra quote/tổng tiền. Runtime hiện tại tính FREE_SHIPPING, bàn phím 420.000đ; đừng lấy banner khuyến mãi làm hợp đồng phí giao hàng.
3. Seller `/seller/orders`, tìm mã đơn vừa tạo/customer Minh Anh.
4. Chuyển **PENDING → CONFIRMED → PROCESSING → SHIPPED**.
5. Customer `/account/orders` nhận hàng: shop-order DELIVERED, parent COMPLETED.
6. Customer review, seller phản hồi review.

Dữ liệu sẵn để trình diễn mà không cần tạo đơn mới:

| Shop-order | Mã đơn đã chuẩn bị | Tổng tiền |
|---|---|---:|
| PENDING | `NAOH-4F43C07C820447DA` | 420.000đ |
| PROCESSING | `NAOH-342D0A58D0FF4BF1` | 440.000đ |
| SHIPPED | `NAOH-5B87BFBF1FCC4BD4` | 540.000đ |
| DELIVERED / parent COMPLETED | `NAOH-509D054DB42948B8` | 420.000đ |
| CANCELLED | `NAOH-1AB405A27264416F` | 440.000đ |

Các đơn này tạo bằng API thật trong lần chuẩn bị, không nằm trong seed lịch sử; thao tác sẽ làm trạng thái tiến tiếp. Không reset giữa buổi; tạo đơn COD mới để diễn lại.

### D. Seller Assistant và tin nhắn — 3 phút

1. Seller mở trợ lý đúng seller mode/shop TechZone.
2. Prompt: **“Tóm tắt tình hình đơn hàng và tồn kho của shop tôi. Nêu rõ khoảng thời gian được dùng; chỉ báo cáo dữ liệu có thật.”**
3. Mở hội thoại Minh Anh, trả lời tin mới; customer kiểm tra.
4. Trợ lý chỉ đọc/phân tích, không tự sửa sản phẩm, xác nhận đơn hay thanh toán.

### E. Recommendation/MLOps — 5 phút

**Điều kiện:** cần phiên/credentials admin hợp lệ hiện có. Chưa có credentials admin trong bộ hai persona; chưa chạy extraction/training/activation mới. Nếu chưa đăng nhập admin, chỉ demo phần serving customer đã kiểm chứng và giải thích quy trình, không nói đã diễn lại toàn bộ lifecycle.

1. Dùng phiên admin hiện có mở `/admin/recommendation`; không cấp ADMIN cho customer/seller.
2. Tạo dataset extraction, chờ SUCCEEDED và kiểm tra counts.
3. Training từ dataset, theo dõi worker tới SUCCEEDED, mở metrics/model artifact.
4. **Activate tường minh**; training không tự đổi model phục vụ.
5. Về customer xem gợi ý, đối chiếu lịch sử mua với người chưa có lịch sử. Hệ thống dùng delivered purchases + nội dung; không khẳng định học từ click/view/cart.
6. Metric offline trên dữ liệu giả lập không chứng minh hiệu quả kinh doanh thực tế.

## 5. Kiểm chứng đã thực hiện

- Docker: database/backend/frontend/agent/recommendation/MinIO healthy; worker chạy; minio-init exit 0.
- SQL: rehearsal rollback thành công; hash sai bị từ chối exit 3, users/orders/active sessions không đổi; apply + reapply giữ nguyên counts và checksum tồn kho.
- Login HTTP của hai persona thành công.
- Customer `GET /api/v1/recommendations/customer/me` trả 200, strategy `hybrid`, có `frequently_bought_together`/`similar_content`. Model giữ nguyên `rec-20261126T143230055600Z-494f92bd`; không train/activate mới. Operational inspection thấy model hiện tại có evaluation_status `evaluated`, job cũ succeeded; đây không thay thế kiểm thử lifecycle mới.
- Quote, checkout COD thành công; tạo đơn trả **201**, không phải 200.
- Seller fulfillment → customer received → review → seller reply thành công.
- Customer gọi seller advance bị 403.
- Direct checkout cùng idempotency key trả cùng order ID; cancel thành công.
- Đã thêm lại một dòng bàn phím vào giỏ.
- Sau chuẩn bị: 10 parent orders (6 COMPLETED, 2 IN_PROGRESS, 1 PENDING, 1 CANCELLED); 15 shop-orders (11 DELIVERED, mỗi PENDING/PROCESSING/SHIPPED/CANCELLED một); 1 địa chỉ, 2 wishlist, 1 followed shop, 2 reviews, 2 tin nhắn shop.
- Suite chạy trước seed: backend 190 passed; agent 148 passed; frontend 195 tests/39 files passed; typecheck passed. Đây không phải số liệu coverage.
- Assistant customer POST trả 200 (~22,8 giây), có product cards; GET hội thoại lưu được user/assistant turns. Conversation kiểm tra: `2eedcdb4-b907-404f-9d6e-dd2fba7632eb`.
- SSE qua frontend `/agent/api/v1/chat/messages/stream` trả 200 `text/event-stream`, có status/tool/delta, tool events `search_products`/`get_catalog_metadata`. Đây là HTTP qua proxy, không phải browser UI test.
- Assistant seller báo cáo thành công (~19,9 giây), dùng 30 ngày và dữ liệu TechZone; conversation `16080749-c6d2-4505-be63-25a5ad702748`. Một lần gọi trước đó trả 502/TypeError; retry thành công. Chưa sửa hoặc xác định đầy đủ nguyên nhân lỗi này.
- Hội thoại assistant: token tài khoản khác nhận 404; không token nhận 401. Nội dung hai vai trò được lưu. Tool-call structured metadata không có trong seller response, nên không coi tên tool suy ra từ source là bằng chứng trace runtime.
- Browser catalog/login và trang chi tiết UUID render; bước nhập password bị quyền công cụ chặn, nên chưa xác nhận browser login/checkout E2E. API pass không đồng nghĩa browser pass.

## 6. Giới hạn

- Assistant có một lần seller 502 rồi retry thành công; gợi ý customer giữa các lượt chưa hoàn toàn nhất quán. Chuẩn bị khoảng chờ 20–30 giây/lượt và phương án chuyển sang trang catalog/báo cáo thật nếu lỗi. Không nói AI ổn định tuyệt đối hoặc tự đánh giá chất lượng chỉ từ HTTP 200.
- COD giả lập, không thu tiền/giao hàng thật.
- Không trình diễn voucher/returns/flash-sale preview như backend hoàn chỉnh.
- Không xóa dữ liệu cũ để làm đẹp homepage; tìm sản phẩm theo tên neo.
- Lịch sử seed có một mốc SHIPPED → DELIVERED minh họa/shop-order, không tái dựng toàn bộ vận chuyển nguồn.
- Không reset/tạo tài khoản admin chỉ để vượt bước MLOps.
- Không đưa `.env`, password/token/provider key vào tài liệu hay slide.

# Checklist chức năng thương mại điện tử — Marketplace chỉ thanh toán COD

> **Mốc đánh giá:** 06/11/2026. **Dự án:** E-Commerce-Agentic-Mlops. **Nhánh:** `dev`, HEAD `3ee6af8`.
> **Phạm vi khảo sát:** mã nguồn backend, frontend, các bài kiểm thử và cấu hình trong repository, bao gồm thay đổi chưa commit có sẵn lúc khảo sát.
> **Ràng buộc:** khách hàng chỉ thanh toán khi nhận hàng (COD). Không triển khai thanh toán online, ví điện tử, QR chuyển khoản, thẻ, trả góp hoặc cổng thanh toán.
> **Phạm vi đăng ký/đăng nhập:** chỉ dùng tài khoản (email) và mật khẩu, phù hợp định danh hiện tại. Không yêu cầu đăng nhập/đăng ký bằng số điện thoại, OTP, mạng xã hội, liên kết không mật khẩu hoặc xác thực hai lớp. Số điện thoại chỉ dùng cho liên hệ/giao hàng; xác minh email và khôi phục mật khẩu không phải phương thức đăng nhập thay thế.
> **Trọng tâm rà soát lần hai:** mua hàng, đơn hàng, đánh giá, nhắn tin, mở/quản lý gian hàng, tạo/sửa sản phẩm, SKU/tồn kho và duyệt của admin. Xác minh email, quên/đổi mật khẩu không nằm trong danh sách triển khai ưu tiên của lần này; các mục cũ chỉ giữ để tham khảo.
> **Đọc trước:** mục **2.4–2.8** là kết quả đối chiếu frontend–backend và lỗi cụ thể; mục **5** là checklist triển khai tiếp. Phần 4 giữ danh mục rộng từ lần khảo sát đầu, không phải mọi dòng đều cần làm cho MVP.
> Đây là checklist yêu cầu và đánh giá triển khai theo mã nguồn; không phải biên bản nghiệm thu production.
> **Cập nhật triển khai checkout — 06/11/2026:** xem **5.1** bên dưới. T01–T06 đã được đối chiếu lại với thay đổi checkout mới; các mô tả B01–B05 và ma trận 2.5 phía dưới là **bằng chứng lịch sử trước thay đổi**, không phải kết luận lỗi vẫn còn. Chưa nghiệm thu trình duyệt/PostgreSQL đồng thời; không suy ra toàn hệ thống đã hoàn tất.

## Mục lục

1. [Cách đọc và cách chấm tiến độ](#1-cách-đọc-và-cách-chấm-tiến-độ)
2. [Kết luận hiện trạng](#2-kết-luận-hiện-trạng)
3. [Quy tắc nghiệp vụ COD](#3-quy-tắc-nghiệp-vụ-cod)
4. [Checklist chức năng chi tiết](#4-checklist-chức-năng-chi-tiết)
5. [Thứ tự ưu tiên thực hiện](#5-thứ-tự-ưu-tiên-thực-hiện)
6. [Kịch bản nghiệm thu và cập nhật checklist](#6-kịch-bản-nghiệm-thu-và-cập-nhật-checklist)
7. [Bằng chứng mã nguồn và giới hạn đánh giá](#7-bằng-chứng-mã-nguồn-và-giới-hạn-đánh-giá)

## 1. Cách đọc và cách chấm tiến độ

### 1.1. Phạm vi “tất cả chức năng có thể có”

Không có một danh sách hữu hạn áp dụng cho mọi mô hình thương mại điện tử. Tài liệu này bao phủ các nhóm nghiệp vụ phổ biến của **sàn nhiều người bán bán hàng hóa vật lý**, phù hợp hệ thống hiện tại: khách vãng lai, khách mua hàng, chủ shop, nhân viên shop, quản trị viên, hỗ trợ và vận hành. Các tính năng chuyên ngành như bán thuốc theo đơn, đấu giá, vé điện tử, hàng số, thuê bao và thương mại xuyên biên giới không mặc định là yêu cầu của dự án.

Các mục mở rộng là lựa chọn sản phẩm, không phải lý do để kết luận hệ thống mua bán cơ bản thất bại. Nhân viên giao hàng/đối tác vận chuyển là tác nhân nghiệp vụ đề xuất; chưa mặc định hệ thống đã có tài khoản hoặc ứng dụng dành cho họ.

### 1.2. Mức độ cần thiết

- **P0 — Bắt buộc:** cần cho luồng mua bán COD đúng, có kiểm soát truy cập và không làm sai đơn, tồn kho, tiền. Cần hoàn thiện trước khi cho người dùng thật giao dịch.
- **P1 — Nên có:** cần cho vận hành và chăm sóc khách hàng ổn định; có thể triển khai dần hoặc dùng quy trình thủ công được ghi nhận trong thời gian đầu.
- **P2 — Mở rộng:** tăng trải nghiệm, doanh thu, khả năng mở rộng hoặc phục vụ quy mô lớn; không bắt buộc cho MVP.
- **Ngoài phạm vi:** không đưa vào tiến độ của dự án COD-only.

### 1.3. Trạng thái và phần trăm

Phần trăm dưới đây là **ước lượng mức đáp ứng yêu cầu của từng dòng**, không phải code coverage, tỷ lệ số dòng code, số giờ còn lại, xác suất không có lỗi hay kết quả đo sản phẩm đang chạy. Không cộng/trung bình các dòng thành “% hoàn thành toàn hệ thống” vì phạm vi và công sức khác nhau.

| Tiến độ | Ý nghĩa đánh giá                                                                                                                                     |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0%      | Chưa thấy triển khai trong phạm vi mã nguồn khảo sát.                                                                                                |
| 10%     | Có nút, trang, dữ liệu mẫu, kiểu dữ liệu hoặc bộ khung; chưa có nghiệp vụ thực tế nối xuyên suốt.                                                    |
| 25%     | Có một phần dữ liệu/API/giao diện; phần lớn luồng còn thiếu.                                                                                         |
| 50%     | Có luồng cơ bản nhưng thiếu phần quan trọng, nối giao diện hoặc xử lý tình huống thực tế.                                                            |
| 75%     | Đã có phần chính; vẫn thiếu nghiệp vụ/ngoại lệ hoặc kiểm thử đáng kể trong phạm vi mục đó.                                                           |
| 90%     | Gần đủ phạm vi chức năng hẹp, có bằng chứng code rõ; chưa đủ bằng chứng nghiệm thu toàn luồng.                                                       |
| 100%    | Đủ tiêu chí của phạm vi hẹp được mô tả, có kiểm thử liên quan thực sự chạy đạt trong lần khảo sát. Không có nghĩa toàn hệ thống sẵn sàng production. |

- `- [x]`: hoàn tất theo **đúng phạm vi hẹp được ghi** và bằng chứng kiểm tra hiện có.
- `- [ ]`: chưa hoàn tất; có thể đã làm một phần. Xem cột hiện trạng và tiến độ.
- Trong bảng Markdown, dấu `- [ ]`/`- [x]` là nhãn để chỉnh trực tiếp bằng văn bản; một số trình xem không render thành ô bấm. Các danh sách ở phần 5–6 là task list Markdown chuẩn. Khi tạo issue/task, có thể sao chép từng dòng và dùng mã chức năng để giữ liên kết.
- **Có code** không đồng nghĩa **đã chạy kiểm tra**; **test API đạt** không đồng nghĩa **UI E2E đạt**.
- Mục ghi **chưa thấy** là kết luận trong các file đã khảo sát, không khẳng định không tồn tại ở hệ thống bên ngoài repository.
- Khi một mục chứa nhiều điều kiện, chỉ tick khi toàn bộ tiêu chí của mục đó đạt. Có thể tách thành các task nhỏ khi triển khai.

## 2. Kết luận hiện trạng

### 2.1. Bằng chứng đã thực sự kiểm tra

- Chạy lại bộ test backend trong lần rà soát hai: **13 passed, 1 warning**, thời gian **8,18 giây**. Frontend: **16 tests / 4 files passed**; **typecheck và production build thành công**. Chi tiết ở 2.8 và 7.2.
- Test dùng **SQLite in-memory** và ứng dụng API trong tiến trình kiểm thử, không gọi một môi trường production.
- Test bao phủ một số luồng: đăng ký/đăng nhập; hồ sơ bán hàng và duyệt shop; tạo SKU, duyệt sản phẩm; giỏ hàng và checkout COD; chỉ mua các dòng đã chọn; quyền truy cập đơn/shop; giữ và giải phóng tồn kho; hủy/nhận hàng; tạo đánh giá sau nhận hàng; trao đổi tin nhắn và cách ly hội thoại; danh mục ngừng hoạt động; nâng cấp schema hồ sơ bán hàng ở migration `0002`.
- Có **1 cảnh báo deprecation** liên quan `httpx`/`starlette.testclient`. Test vẫn đạt; cần theo dõi tương thích thư viện khi nâng cấp.
- Chưa chạy nghiệm thu trình duyệt, chưa chạy giao dịch đồng thời trên PostgreSQL, chưa kết nối vận chuyển thật, chưa nghiệm thu thu hộ/đối soát tiền thật.

### 2.2. Nhận định quan trọng

1. Hệ thống đã có nền tảng marketplace và nhiều nghiệp vụ lõi, không chỉ là giao diện mẫu.
2. **COD-only đã có kiểm tra ở backend**, nhưng vòng đời **thu tiền và đối soát COD** cần được đánh giá riêng với việc tạo đơn COD.
3. Không dùng số liệu mẫu, số lượng đơn hoặc trạng thái `DELIVERED` để kết luận doanh thu đã thực thu.
4. Schema SQL, model, migration hoặc trang frontend tồn tại chưa đủ chứng minh chức năng đã triển khai đầy đủ.
5. README hiện có là tài liệu tham khảo, không phải nguồn trạng thái duy nhất: thay đổi chưa commit có thể đã bổ sung tính năng mà README còn ghi là backlog.

### 2.3. Bản đồ nhanh để ưu tiên đọc

| Nhóm              | Đã có bằng chứng gì                                                    | Khoảng trống nổi bật                                                            |
| ----------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Tài khoản         | Đăng ký/đăng nhập email–mật khẩu và danh tính API. | Email/quên–đổi mật khẩu không ưu tiên lần này; chỉ kiểm tra quyền cần cho mua/bán. |
| Catalog           | Provider tải catalog, detail lấy API, SKU/tồn thật.                    | Thông số, media upload, rating tổng hợp, khả năng tìm/lọc ở quy mô lớn.         |
| Giỏ/đặt hàng      | Giỏ đăng nhập gọi API; checkout dùng địa chỉ/dòng giỏ server, chỉ COD. | Idempotency, đồng thời PostgreSQL, phí giao và breakdown cuối.                  |
| Đơn mua/bán       | Khách đọc/hủy/nhận qua API; seller tải/advance/hủy qua API.            | Giao thất bại, hàng hoàn, toàn bộ ngoại lệ và UI E2E.                           |
| Tiền COD          | Tạo bản ghi chờ, không giả lập thành đã thu.                           | Thu tiền được xác minh, đối soát đối tác, công nợ/phí và chi trả shop.          |
| Sản phẩm seller   | Backend tạo SKU/gửi duyệt; admin UI duyệt API.                         | Form tạo/sửa seller còn cập nhật bộ nhớ, revision sản phẩm sau duyệt.           |
| Tin nhắn          | API lưu hội thoại, kiểm tra quyền; customer UI gọi API và polling.     | Nghiệm thu migration DB cũ, read receipt/file, phân trang/chống spam.           |
| Marketing/hậu mãi | Có một số trang và local state minh họa.                               | Voucher tính tiền server, trả/hoàn tiền, thông báo thật, báo cáo tiền thực thu. |

Phần 4 giữ các mã chức năng từ danh mục ban đầu; ACC08/ACC09 đã bỏ khỏi phạm vi. Số lượng mã không phải số tính năng đã hoàn tất. Không có một “tổng % hệ thống” được suy ra từ các ước lượng này.

### 2.4. Kết quả rà soát nghiệp vụ lần hai — 06/11/2026

**Kết luận:** chưa thể tick hoàn tất luồng bán hàng từ giao diện. Khách đã có thể gọi API mua hàng COD, seller xử lý đơn và hai bên chat; nhưng seller chưa thể tạo/sửa sản phẩm bền vững từ form hiện tại, chưa đưa SKU/sản phẩm vào duyệt từ UI, và khách chưa đánh giá được đơn thật qua trang đánh giá. Ngoài các phần chưa nối, đã tìm thấy lỗi tổng tiền hiển thị và lỗ hổng điều kiện mua khi danh mục bị tắt.

**Thang bằng chứng dùng trong lần hai:**

- **API–DB đã kiểm tra:** test gọi ứng dụng API và xác minh trạng thái trong SQLite in-memory; không phải PostgreSQL đang triển khai.
- **Đã nối theo code:** truy được handler UI → service → endpoint → xử lý/lưu DB; chưa gọi là nghiệm thu trình duyệt.
- **Local-only:** chỉ đổi React/provider/browser state; không chứng minh lưu server dù hiện thông báo thành công.
- **Đã tái hiện:** có probe chạy cục bộ với đầu vào/kết quả ghi rõ bên dưới.
- **Xác nhận tĩnh:** đường lỗi rõ trong source, nhưng chưa chạy trình duyệt/fault injection cho tình huống đó.
- **Thiếu chức năng:** chưa có quy trình hoàn chỉnh; không tự gọi mọi phần thiếu là một API đang bị lỗi.

### 2.5. Ma trận frontend → backend → lưu dữ liệu

Ước lượng ở đây đánh giá **luồng nghiệp vụ có giao diện**, không chỉ endpoint. Không trung bình các hàng; backend 90% không làm UI local-only trở thành đã hoàn tất. Các hàng kết nối tốt vẫn chưa đạt 100% vì chưa nghiệm thu browser E2E.

| Luồng cần thiết / thời điểm sử dụng | Frontend thực tế | Backend và dữ liệu | Kết luận; mức đáp ứng ước lượng | Việc còn lại để tick |
| --- | --- | --- | --- | --- |
| Mở gian hàng: tài khoản khách gửi hồ sơ | `SellerShopPages` gọi `applySeller`, tải hồ sơ của mình | `POST /seller-applications`, `GET /seller-applications/me`; lưu hồ sơ DB | **Đã nối — 90%**. Guard cho phép khách chưa có role SELLER vào `/seller/register`; không có bằng chứng bị chặn đăng ký lần đầu | Chạy UI khách mới → gửi → chờ; bị từ chối → xem lý do/nộp lại; reload vẫn đúng |
| Admin duyệt/từ chối shop | `AdminPeoplePages` gọi API danh sách/quyết định | Duyệt tạo shop, gán role SELLER, lưu reviewer/audit; từ chối lưu lý do | **Đã nối + API test — 90%** | Browser hai tài khoản; sau duyệt cập nhật lại danh tính/quyền để vào seller center |
| Seller xem/cập nhật shop | Trang settings đọc shop nhưng **không gọi `updateShop`** | Có `GET /seller/shops`, `PATCH /seller/shops/{id}` cho tên/mô tả/tạm nghỉ | **Chỉ đọc, thiếu UI lưu — 50%** | Form thật, save/loading/error, refetch; test vacation chặn mua mới |
| Nhân viên shop | Trang nói rõ chưa nối API | Có endpoint thêm thành viên, chưa đủ vòng đời/quyền chi tiết | **Một phần — 25%** | UI mời/thêm, danh sách, thu hồi và quyền; không giả lập đã cấp quyền |
| Seller xem toàn bộ sản phẩm của mình | Lọc `MarketplaceProvider.products`, nguồn là **catalog công khai** | Có seller-only `GET /seller/shops/{shop_id}/products` | **Sai nguồn cho quản trị — 25%** | Tải seller list theo shop: draft/pending/rejected/approved; không dùng public feed thay danh sách quản trị |
| Seller tạo/sửa bản nháp | Form chỉ gọi `m.setProducts`, ID `prod-*`, sellerId `my-shop` | Có `POST /seller/products`, `PATCH /seller/products/{id}`; DB có kiểm tra quyền/trạng thái | **Đứt ở UI — 50% toàn phần chức năng**, **chưa hoàn tất thao tác lưu qua UI** | Nối API bằng UUID thật; reload giữ dữ liệu; chỉ báo thành công khi server lưu |
| SKU, giá, tồn ban đầu và điều chỉnh tồn | Form tự tạo variant `standard`, stock local | API tạo variant/SKU/inventory và movement; API điều chỉnh tồn riêng | **Backend có, UI chưa nối — 50%** | SKU editor, attributes/price, tồn đầu; adjustment có lý do; refetch số khả dụng |
| Gửi sản phẩm duyệt / nộp lại | Chưa có handler gọi submit trong seller form/list | Có `POST /seller/products/{id}/submit`; cần SKU, chuyển pending | **Backend có, seller UI thiếu — 50%** | Nút gửi, lỗi thiếu SKU, trạng thái/lý do từ chối, sửa → gửi lại |
| Admin duyệt sản phẩm | `AdminCatalogPages` tải pending và gọi moderate | Lưu trạng thái, quyết định/reason, moderation record/audit | **Đã nối + API test — 90%** | E2E từ seller tạo → admin thấy → duyệt → public thấy; hiện seller UI chưa khép kín phần đầu |
| Khách xem sản phẩm/chọn SKU | `useProduct` đọc detail, ánh xạ SKU/tồn thật | Public catalog kiểm tra điều kiện công khai | **Đã nối — 75%** | Sửa metadata brand/rating, kiểm tra giá dạng Decimal; xử lý thêm giỏ bất đồng bộ |
| Giỏ tài khoản | ShopProvider gọi GET/POST/PATCH/DELETE `/cart` | Lưu giỏ theo user; checkout chỉ lấy dòng thuộc giỏ | **Đã nối — 75%** | Chuẩn hóa tiền, loading/error khi giỏ rỗng, stock validation/feedback; test cách ly tài khoản |
| Guest thêm giỏ | Có state và hàm đọc storage | Không có giỏ server cho guest | **Chưa bền vững — 25%, P2** | Chưa thấy ghi `cartItems` về storage; detail variants không được rehydrate sau reload; có thể hoãn guest và yêu cầu login |
| Checkout COD | `useCheckout` gọi `ordersService.checkout`, ID địa chỉ/dòng giỏ thật | Server kiểm tra quyền, giữ tồn, chia shop-order, snapshot, tạo payment pending, commit | **Đã nối nhưng có blocker — 75%** | Sửa B01/B02/B03/B04/B05; tính/hiển thị tổng cuối; idempotency |
| Khách xem/hủy/nhận đơn | `useOrders`, `useOrderDetail`, cancel/received API | Chỉ chủ đơn, chuyển đúng trạng thái; hủy trả giữ tồn | **Đã nối + test nhánh chính — 90%** | E2E, đa shop, lỗi mạng/retry và race với seller gửi |
| Seller xác nhận → xử lý → gửi / hủy | Seller orders gọi list/advance/cancel và tải lại | Kiểm tra shop, trạng thái; gửi xuất tồn/tạo shipment; hủy giải phóng giữ | **Đã nối + API test — 90%** | Ngoại lệ giao thất bại/hàng hoàn; chính sách đơn cũ khi shop bị đình chỉ |
| Khách đánh giá đơn đã nhận | Trang Reviews lấy `getDemoOrders`, `m.setReviews`; không gọi service review | Có write API yêu cầu **`order_item_id` UUID**, chủ đơn, `DELIVERED`, rating 1–5 | **Đứt ở UI — 50%** | Chọn dòng đơn thật, gọi API, chống trùng, reload/thiết bị khác thấy cùng review |
| Xem review/rating trên sản phẩm | Detail gán `rating: 0, reviews: 0`; chưa nối dữ liệu review thật | Có API public list review visible | **Backend có, hiển thị thiếu — 25%** | Tải list đúng product UUID, empty state, phân trang/tổng sao thật; không lấy 0 hardcode làm tổng hợp |
| Nhắn tin khách–shop | Customer và seller inbox gọi API tải/tạo/gửi; polling 3 giây | Lưu conversation/message, kiểm tra customer hoặc quyền shop, chặn body trắng | **Đã nối + test API — 90% chat text cơ bản** | Browser hai vai trò; chạy migration 0003 trên DB nâng cấp; phân trang/loading/error/retry |
| Phí vận chuyển và thu tiền COD | Checkout ghi **“Chưa bao gồm” phí vận chuyển**, chỉ hiển thị tổng tiền sản phẩm | Order hiện tính tiền hàng; Payment COD PENDING; nhận hàng không cập nhật thành đã thu | **Chưa đủ tổng cuối/thu tiền — 25% cho vòng đời hoàn chỉnh** | Bảng phí hoặc chính sách miễn phí rõ ràng; tổng phải trả được chấp thuận; quy trình thu/xác minh/đối soát |
| Trả hàng, voucher, thông báo, yêu thích/theo dõi | Nhiều màn hình dùng local/provider; không mặc định đã nối chỉ vì có service file | Có một số API nền (favorites/follows), nhưng hậu mãi/khuyến mãi/thông báo chưa khép kín | **Không coi là đã vận hành**; xem RET/MKT/SUP/CUS | Ưu tiên sau mua bán cốt lõi; đừng hiển thị “đã lưu/đã giảm tiền” như dữ liệu server khi chưa tích hợp |

### 2.6. Các lỗi và khoảng đứt phải xử lý

P0/P1 dưới đây là mức ưu tiên **triển khai tiếp trong dự án**, không phải điểm CVSS. Dòng “xác nhận tĩnh” không có nghĩa đã quan sát lỗi trên trình duyệt đang chạy.

#### B01 — P0: Tổng tiền checkout cộng chuỗi Decimal, nhiều dòng ra NaN — ĐÃ TÁI HIỆN HÀM

- **Khi xảy ra:** giỏ đăng nhập có ít nhất hai dòng; API trả `subtotal` dạng chuỗi Decimal.
- **Đường dữ liệu:** `carts/schemas.py:15–36` khai báo Decimal → JSON; `api/client.ts:61` trả JSON nguyên trạng; `cartService.ts:13–32,54–55` chỉ khai báo `number`, không chuyển đổi; `mapCartLine.ts` chép `subtotal` vào `lineTotal`; `checkoutTotals.ts:5` dùng `sum + line.lineTotal`.
- **Thực tế:** probe chạy chính hàm `getCheckoutTotals` từ source, đầu vào `['25.00','50.00']` cho subtotal **`'025.0050.00'`**, `Number(subtotal)` là **NaN**, thay vì `75`. Một dòng `'25.00'` cho `'025.00'`, dễ che lỗi khi test một sản phẩm.
- **Tác động:** tổng tiền sản phẩm trên CheckoutSummary không đáng tin với nhiều dòng. **Không kết luận backend tính sai tiền hoặc đã thu sai tiền**; backend dùng Decimal/DB riêng.
- [ ] Chuẩn hóa hợp đồng tiền tại biên API và kiểu TS; dùng biểu diễn số tiền có quy tắc chính xác/làm tròn rõ ràng, không chỉ ép kiểu TS.
- [ ] Test response giống API thật (chuỗi), nhiều SKU/nhiều shop, số lớn, số 0; tổng UI khớp tổng server.

#### B02 — P0: Danh mục đã tắt vẫn checkout được hàng trong giỏ cũ — ĐÃ TÁI HIỆN API

- **Tái hiện:** sản phẩm được duyệt → thêm giỏ → đặt `Category.is_active=False` → GET detail trả **404**, nhưng POST checkout COD trả **201** và tạo đơn.
- **Nguyên nhân:** `orders/service.py:79–93` kiểm tra variant/product/shop/vacation và tồn, **không kiểm tra category active**. `carts/service.py` add-item cũng chưa có điều kiện danh mục.
- **Mong đợi:** điều kiện “được phép bán” nhất quán giữa public detail, thêm giỏ và checkout; không thể đi vòng bằng ID/giỏ cũ.
- [ ] Dùng quy tắc bán thống nhất; checkout phải từ chối có thông báo đúng dòng không hợp lệ.
- [ ] Regression: category off sau thêm giỏ → checkout không tạo Order/Payment, không tăng reserved, không xóa dòng giỏ; bật lại → mua được nếu điều kiện khác đạt.

#### B03 — P0: Lỗi tải lại giỏ sau khi tạo đơn bị báo thành lỗi đặt hàng — XÁC NHẬN TĨNH

- **Điều kiện:** POST checkout thành công/đã commit, GET cart tiếp theo timeout/500.
- **Source:** `useCheckout.ts:50–59` đặt `await checkout`, `await shop.refreshCart`, clear selection và navigate **chung một try/catch**; `ShopProvider.tsx:166–174` refresh có thể reject.
- **Thực tế theo code:** catch báo không tạo được đơn, không điều hướng tới order ID đã trả, dù đơn đã tồn tại. Có nguy cơ khách hiểu sai và thử đặt lại; **chưa tái hiện browser hoặc chứng minh tạo hai đơn**.
- [ ] Khi đã có order ID, giữ kết quả thành công; lỗi đồng bộ giỏ là cảnh báo phụ/retry riêng, không đảo kết luận tạo đơn.
- [ ] Fault injection: POST 201 → GET cart lỗi → vẫn mở/xem được đơn đã tạo, không khuyến khích gửi checkout mới.
- [ ] Bổ sung idempotency cho tình huống mất response POST; không coi nút disabled là thay thế server idempotency.

#### B04 — P1: Reload/mở trực tiếp checkout có thể chốt danh sách rỗng — XÁC NHẬN TĨNH

- **Điều kiện:** checkout mount khi serverCart chưa tải xong, nhưng sau đó GET cart trả có hàng.
- **Source:** `useCheckout.ts:13` giữ `const [lines] = useState(shop.selectedCheckoutLines)`; state chỉ khởi tạo một lần. Provider khởi tạo `serverCart.items=[]`, tải bất đồng bộ (`ShopProvider.tsx:117,124–139`).
- **Hệ quả:** lines vẫn rỗng sau khi giỏ đã về, trang báo không có sản phẩm để thanh toán. Đây là tình huống theo timing; chưa có browser E2E xác nhận.
- [ ] Phân biệt loading/empty/error; dựng dữ liệu checkout từ lựa chọn đã hydrate hoặc quote server, không đóng băng empty snapshot.
- [ ] Test hard reload và mở URL trực tiếp với GET cart chậm; lựa chọn cũ được giữ đúng, dòng đã xóa được cảnh báo.

#### B05 — P0: Giá được đổi nhưng chưa có bước khách chấp thuận tổng mới — ĐÃ TÁI HIỆN API + ĐỐI CHIẾU UI

- **Tái hiện:** GET cart tổng **25.00**; đổi giá SKU trong DB thành **250.00** trước checkout; POST checkout trả **201**, tổng mới **250.00**.
- **Phân biệt:** server lấy giá DB là đúng; lỗi nghiệp vụ tích hợp là **chưa phát hiện/thông báo thay đổi so với số khách đang xác nhận**. FE giữ snapshot lines; payload chỉ có address/payment/cart IDs, không có quote/version/expected amount.
- [ ] Có quote/tổng server cuối và cơ chế phát hiện hết hiệu lực; khi giá tăng/giảm hoặc phí đổi, hiển thị mới và yêu cầu xác nhận lại theo quy tắc đã chốt.
- [ ] Server vẫn tự tính, không tin giá client; test đổi giá sau tải trang và ngay trước commit.

#### B06 — P0: Seller “lưu sản phẩm” nhưng không tạo/cập nhật DB — XÁC NHẬN TĨNH

- **Source:** `SellerProductsPages.tsx:163–191`: tạo ID `prod-${Date.now()}`, sellerId `my-shop`, variant `standard`, `m.setProducts`, toast thành công rồi navigate; **không có request API**.
- **Tác động:** mất thay đổi khi reload; sản phẩm không vào DB/admin pending. Khi sửa còn thay sellerId thật thành `my-shop` trong local object.
- [ ] POST tạo draft bằng shop/category/brand UUID đúng → nhận ID server; PATCH metadata trong phạm vi server cho phép; hiển thị validation và chỉ báo lưu sau response thành công.
- [ ] Lưu ảnh/SKU/tồn bằng endpoint thích hợp, không gom mọi field vào PATCH product: schema update hiện chỉ hỗ trợ name/description cho draft/rejected.
- [ ] Test create → reload → edit → reload → đọc lại API; lỗi mạng/403/409 không báo thành công.

#### B07 — P0: Danh sách seller lấy public feed; thiếu đường SKU → gửi duyệt — XÁC NHẬN TĨNH

- **Source:** `SellerProductsPages.tsx:23–29` lọc provider public catalog; `:168–188` dựng một variant local. Backend có seller list (`catalog/router.py:89–93`), variant và submit (`:109–117`), inventory adjustment riêng.
- **Tác động:** draft/pending/rejected không xuất hiện đúng trong trang quản trị; không thể khép kín lifecycle seller tạo → SKU → submit → admin duyệt. Admin moderation **đã nối**, không phải toàn bộ duyệt đều thiếu.
- [ ] Tải danh sách seller riêng theo shop; xem được mọi trạng thái và lý do từ chối.
- [ ] UI tạo SKU/attributes/giá/tồn đầu, điều chỉnh tồn có log; submit khi đủ điều kiện; rejected sửa/nộp lại.
- [ ] Không cho editor local sửa hàng approved rồi hiểu nhầm đã qua moderation; có workflow backend phù hợp.

#### B08 — P1: Trang đánh giá dùng đơn demo, không đánh giá đơn thật — XÁC NHẬN TĨNH

- **Source:** `OrdersPages.tsx:357–365` dùng `getDemoOrders`; `:416–432` chỉ `m.setReviews`; `productId: Number(productId)` không tương thích UUID. Xóa cũng chỉ đổi state (`:445–448`).
- **Hợp đồng server:** `reviews/router.py:18–34`, `schemas.py:5–9` cần **order_item_id**, thuộc khách, đơn con DELIVERED, rating 1–5; không phải gửi product ID/demo ID.
- **Tác động:** khách vừa nhận đơn thật không được chọn đúng dòng mua qua form này; review local không xuất hiện cho khách khác/API. File service tồn tại không có nghĩa trang đã gọi.
- [ ] Dùng real order items đã nhận/chưa đánh giá; gửi `{order_item_id,rating,comment}`; đọc lại từ server.
- [ ] Nối public list review vào product detail; thay rating/reviews hardcode bằng tổng hợp đúng hoặc ghi chưa có dữ liệu.
- [ ] Test trước nhận bị chặn, người ngoài bị chặn, không trùng, reload còn review; không cung cấp xóa/sửa giả khi backend chưa hỗ trợ.

#### B09 — P1: Có API cập nhật shop nhưng trang settings chỉ xem — THIẾU UI

- `SellerShopPages.tsx:113–147` chỉ hiển thị; `sellerService.updateShop`/PATCH đã có. Staff page `:149–160` chưa nối; admin shop list chưa có nút đổi status dù backend có.
- [ ] Form tên/mô tả/tạm nghỉ gọi API thật, refetch và báo lỗi; không yêu cầu mở rộng logo/banner trước khi các trường cơ bản hoạt động.
- [ ] Test tạm nghỉ ngăn mua mới; đơn đang có vẫn có quy trình xử lý. Thêm status controls admin nếu cần vận hành, có xác nhận/lý do.
- [ ] Nhân viên shop triển khai sau owner flow, theo quyền thực server; không tick đủ vì có trang trống.

#### B10 — P1: Trang giỏ rỗng có thể che loading/lỗi API — XÁC NHẬN TĨNH

- `CartPage.tsx` render empty branch ngay khi `cartLines.length===0`; loading/error đặt trong nhánh có hàng.
- **Điều kiện:** tài khoản có giỏ nhưng GET đang chậm hoặc lỗi → dễ hiển thị “Giỏ hàng trống”, không phân biệt lỗi tải.
- [ ] Thứ tự hiển thị: loading → error/retry → empty khi tải thành công không có dữ liệu; kiểm tra mạng offline/500/401.

#### B11 — P1: Nút thêm hàng không chờ API, còn nội dung “demo” sai thực tế — XÁC NHẬN TĨNH

- `ProductPurchasePanel.tsx:9,18–19`: gọi `shop.addItem(...)` không await; nút đi tới giỏ navigate ngay. Provider có thể throw lỗi mutation.
- **Tác động:** điều hướng trước khi biết thêm hàng thành công, Promise rejection không được bắt tại handler; không khẳng định mọi lần bấm đều mất hàng.
- Nội dung “Đặt hàng demo / Chưa có giao dịch thật” đã lệch với checkout thật. “Phí giao hàng tính ở Checkout” cũng không khớp summary đang ghi chưa bao gồm.
- [ ] Await/catch, loading/disable chống bấm lặp, chỉ điều hướng theo kết quả đã định; sửa lời hứa giao dịch/phí theo nghiệp vụ thật.

#### B12 — P2: Giỏ guest chưa ghi lại/khôi phục SKU đầy đủ — XÁC NHẬN TĨNH

- `ShopProvider.tsx` có `loadCart`, nhưng effect persist hiện chỉ cho wishlist (`:141`); add/set/remove guest chỉ đổi state. Khi reload, provider catalog summary có `variants:[]`, guest mapping bỏ dòng không tìm được variant (`:148–164`).
- [ ] Hoặc hoãn guest cart và yêu cầu đăng nhập, hoặc persist item IDs/qty và rehydrate SKU qua API; không dùng summary thiếu variant để quyết định xóa hàng khỏi giỏ.
- [ ] Test guest add → reload → login/merge; không trộn giỏ hai tài khoản.

#### B13 — P1: API cho giỏ vượt tồn, checkout mới chặn — ĐÃ TÁI HIỆN, CẦN CHỐT CHÍNH SÁCH

- SKU khả dụng **1**, PATCH quantity **100** trả **200**, GET giữ quantity100/available1; checkout trả **409**.
- **Không phải bằng chứng bán vượt tồn:** checkout đã chặn. Có thể cho phép lưu mong muốn vượt tồn, nhưng UI/API phải thống nhất và giải thích rõ thay vì chỉ lỗi khi đặt.
- [ ] Chọn giới hạn ngay ở cart hoặc lưu số muốn mua + cảnh báo; xử lý available=0, tồn giảm giữa hai request, max100 và lỗi xung đột.

### 2.7. Những phần đã nối tốt nhưng chưa được gọi là hoàn tất

- **Mở/duyệt shop:** source UI/service/router và API tests tương thích. Không phát hiện blocker “khách chưa là seller không mở được shop”; guard có ngoại lệ registration rõ ràng.
- **Đơn hàng:** khách đọc/hủy/nhận và seller list/advance/cancel đã gọi server. Không đánh đồng các trang returns/reviews demo với trang order hiện tại đã tích hợp.
- **Chat text hai chiều:** customer và seller đều có API/polling, DB lưu tin; test đã kiểm tra đọc/gửi và người ngoài. **Không có lỗi gửi lặp đã được xác nhận** trong lần này; không suy diễn polling/effect là lỗi tạo hội thoại vô hạn.
- **Migration chat:** ORM đăng ký models, Alembic env import, migration0003 nối0002 và tạo bảng/index/FK. Chưa thấy lỗi cấu trúc chắc chắn; vẫn phải chạy upgrade DB thật. `metadata.create_all` trong fixture không xác nhận migration nâng cấp đã hoạt động.
- **COD-only và giữ tồn:** non-COD bị từ chối; checkout có giữ tồn, gửi có xuất, hủy trả giữ theo test hiện tại. SQLite không kiểm chứng khóa hàng/đồng thời PostgreSQL.

### 2.8. Bằng chứng kiểm tra bổ sung và giới hạn

| Kiểm tra đã chạy | Kết quả | Chứng minh / không chứng minh |
| --- | --- | --- |
| `pytest ecom-backend/tests -q` qua venv có sẵn | **13 passed, 1 warning, 8.18s** | API tests cục bộ; không browser E2E/khóa PostgreSQL |
| `npm --prefix ecom-frontend test` | **4 files, 16 tests passed** | Test hiện có; chưa bao phủ toàn luồng seller tạo hàng/review/checkout ngoại lệ |
| `npm --prefix ecom-frontend run build` | **tsc + Vite build thành công** | Không lỗi typecheck/build; **không bắt được JSON tiền dạng string nếu TS chỉ khai báo number** |
| Probe API riêng, mỗi ca SQLite in-memory mới | Category off: public404 nhưng checkout201; giá25→250: checkout201 tổng250; qty100/stock1: cart200, checkout409 | Dữ liệu kiểm thử riêng; không chỉnh DB PostgreSQL hay đơn thật |
| Probe gọi chính hàm totals từ source | Hai Decimal strings → subtotal nối chuỗi, Number là NaN | Tái hiện logic tính của FE; không phải ảnh/chạy trình duyệt |

Chưa chạy browser E2E, chưa kiểm tra CORS/token/môi trường triển khai bằng trình duyệt, chưa chạy upgrade0003 trên PostgreSQL hoặc test mua đồng thời. Các probe bổ sung nằm ở thư mục tạm, chưa thành regression tests trong repo. Lỗi seed probe ban đầu do slug chứa `_` và email `.test` không hợp lệ đã sửa ở dữ liệu kiểm thử; **không ghi chúng là lỗi sản phẩm**.

## 3. Quy tắc nghiệp vụ COD

### 3.1. Quy tắc bắt buộc

- Chỉ chấp nhận `payment_method = COD`; yêu cầu phương thức khác phải bị từ chối ở backend, không chỉ ẩn nút ở frontend.
- Khách không nhập thẻ, không nạp ví, không chuyển khoản để xác nhận đơn, không cần gọi cổng thanh toán.
- Khi checkout: xác thực khách, địa chỉ thuộc khách, các dòng giỏ được chọn, SKU còn bán, shop hợp lệ, số lượng và tồn khả dụng; tính tiền từ dữ liệu server.
- Nếu mua từ nhiều shop: một đơn của khách có nhiều đơn con theo shop; phí giao hàng và số tiền thu phải được xác định theo từng kiện/đơn con để không thu trùng.
- Trước xác nhận đơn: hiển thị tiền hàng, giảm giá hợp lệ, phí giao hàng, phụ phí/thuế nếu áp dụng, tổng cuối và số tiền cần trả khi nhận hàng. Không hiển thị miễn phí vận chuyển như một kết quả đã tính nếu thực tế chưa có bộ tính phí.
- Tạo đơn phải có giao dịch dữ liệu nhất quán; lỗi không để lại đơn nửa chừng hoặc giữ tồn sai.
- Khi tạo đơn: tiền COD ở trạng thái chờ thu. **Tạo đơn không phải đã thu tiền.**
- Khi chuyển sang giao hàng: xuất kho theo quy tắc; có người chịu trách nhiệm và mốc thời gian giao nhận.
- Khi khách xác nhận nhận hàng: cập nhật giao hàng theo quyền và trạng thái cho phép. **Nhận hàng không tự động chứng minh đơn vị giao hàng đã chuyển tiền cho sàn/shop.**
- Thu hộ, chuyển tiền thu hộ và đối soát phải có số tiền, người/đối tác xác nhận, thời điểm, bằng chứng và lịch sử; không cho sửa tùy ý để “làm đẹp doanh thu”.
- Hủy trước khi thu tiền: giải phóng tồn phù hợp; không tạo “hoàn tiền” cho một khoản chưa thu.
- Sau khi đã thu tiền, trả hàng/hoàn tiền là nghiệp vụ hậu mãi có phê duyệt và bằng chứng riêng. Hoàn tiền thủ công sau COD **không có nghĩa mở thêm phương thức thanh toán lúc checkout**.
- Không bắt buộc ví nội bộ hay tài khoản ngân hàng khách hàng cho việc mua hàng COD. Kênh hoàn trả tiền, nếu triển khai, phải được chủ hệ thống lựa chọn và công bố riêng.

### 3.2. Tách các vòng đời

**Luồng đơn con hiện có trong mã nguồn:**

```text
PENDING -> CONFIRMED -> PROCESSING -> SHIPPED -> DELIVERED
     \          \            \
      +----------+------------+-> CANCELLED (chỉ khi còn đủ điều kiện)
```

**Vòng đời tài chính cần bổ sung/chuẩn hóa khi vận hành COD:**

```text
Chờ thu -> Đã xác minh thu tiền -> Chờ nhận tiền thu hộ -> Đã đối soát
             \-> Sai lệch/thiếu tiền -> Điều tra, xử lý có lưu vết
```

**Quyền hủy hiện tại:** khách chỉ hủy `PENDING`/`CONFIRMED`; seller có thể hủy thêm `PROCESSING`. Một đơn tổng có thể mang `IN_PROGRESS`, `COMPLETED` hoặc `CANCELLED` dựa trên các đơn con; `COMPLETED` ở đây không xác nhận tài chính COD đã đối soát.

Các nhãn tài chính trên là **đề xuất nghiệp vụ**, không khẳng định enum/model hiện tại đã có các trạng thái đó. Cần phân biệt thêm giao thất bại, từ chối nhận, hoàn về kho và trả hàng sau nhận; không dùng một trạng thái hủy để thay thế mọi tình huống.

## 4. Checklist chức năng chi tiết

Các phần dưới là checklist theo tác nhân và vòng đời nghiệp vụ. Mã mỗi dòng dùng để tạo task và liên kết với kịch bản nghiệm thu. Cột “cần để hoàn tất” là tiêu chí nghiệm thu và phần việc còn lại, không phải khẳng định đã có.

**Đi nhanh đến nhóm cần làm:**

- [Tài khoản và bảo mật](#41-tài-khoản-xác-thực-và-bảo-mật-tài-khoản)
- [Marketing/khuyến mãi](#42-khuyến-mãi-giữ-chân-khách-và-tiếp-thị)
- [Đổi trả/hoàn tiền](#43-đổi-trả-hoàn-tiền-bảo-hành-và-tranh-chấp)
- [Thông báo và hỗ trợ](#44-thông-báo-trung-tâm-trợ-giúp-và-chính-sách)
- [Vận hành kỹ thuật](#45-vận-hành-kỹ-thuật-và-chất-lượng-nền-tảng)
- [Catalog](#46-khám-phá-sản-phẩm-và-cửa-hàng)
- [Địa chỉ, yêu thích và giỏ](#47-địa-chỉ-yêu-thích-theo-dõi-và-giỏ-hàng)
- [Checkout và tiền COD](#48-checkout-và-tài-chính-cod)
- [Đơn, giao hàng và kho](#49-đơn-hàng-giao-hàng-và-tồn-kho)
- [Đánh giá và tin nhắn](#410-đánh-giá-và-trao-đổi-kháchshop)
- [Shop và nhân viên](#411-đăng-ký-bán-hàng-quản-lý-shop-và-nhân-viên)
- [Sản phẩm seller](#412-quản-lý-sản-phẩm-của-seller)
- [Admin](#413-quản-trị-sàn)
- [AI/MLOps tùy chọn](#414-ai-phân-tích-nâng-cao-và-mlops--tùy-chọn)

### 4.1. Tài khoản, xác thực và bảo mật tài khoản

| Checklist                                                        | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                                                 | Hiện trạng; tiến độ ước lượng                                                                                                  | Cần để hoàn tất                                                                                   |
| ---------------------------------------------------------------- | ------- | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| - [x] **ACC01 — Đăng ký email/mật khẩu: phạm vi API cơ bản**     | P0      | Khách chưa có tài khoản gửi email, họ tên và mật khẩu; chuẩn hóa email, kiểm tra trùng/định dạng, lưu mật khẩu băm và gán CUSTOMER. | **Đủ phạm vi API được test — 100%**. Có test đăng ký hợp lệ, trùng email, sai xác nhận và dữ liệu không hợp lệ. [E01]          | Duy trì test. Xác minh email và chống đăng ký tự động là mục riêng, không nằm trong tick này.     |
| - [x] **ACC02 — Đăng nhập và xem danh tính: phạm vi API cơ bản** | P0      | Khách nhập email/mật khẩu; hợp lệ nhận bearer token; gọi `me` để lấy hồ sơ/quyền; sai thông tin hoặc thiếu token bị từ chối.        | **Đủ phạm vi API được test — 100%**. Không suy ra đã có quản lý phiên nâng cao. [E01]                                          | Duy trì test và kiểm tra UI E2E riêng trước nghiệm thu sản phẩm.                                  |
| - [ ] **ACC03 — Làm mới phiên, đăng xuất và thu hồi token**      | P1      | Khi token hết hạn hoặc người dùng đăng xuất; xoay vòng refresh token, vô hiệu phiên cũ, chấm dứt phiên phía server.                 | **Một phần — 25%**: có access token; chưa có bằng chứng refresh/revoke hoàn chỉnh. [E02]                                       | Logout thực sự có thể vô hiệu phiên; test token hết hạn, refresh lặp lại và mất cắp token.        |
| - [ ] **ACC05 — Quên và đặt lại mật khẩu**                       | P1      | Người dùng quên mật khẩu; gửi yêu cầu không làm lộ tài khoản, dùng token một lần để đặt mật khẩu mới.                               | **Chưa có backend — 0%**. Một trang/nút quên mật khẩu, nếu có, không đủ hoàn thành. [E02]                                      | Gửi link, TTL, chống lạm dụng, thu hồi phiên liên quan và test token sai/hết hạn.                 |
| - [ ] **ACC06 — Đổi mật khẩu khi đã đăng nhập**                  | P1      | Người dùng chủ động đổi mật khẩu; xác minh mật khẩu cũ hoặc bước tái xác thực, kiểm tra chính sách mới.                             | **Chưa thấy nghiệp vụ server — 0%**. [E02]                                                                                     | API/UI, xác thực lại, lưu vết, xử lý các phiên khác và kiểm thử.                                  |
| - [ ] **ACC07 — Hồ sơ cá nhân, email và số điện thoại**          | P1      | Khách sửa họ tên, thông tin liên hệ và avatar; server kiểm tra quyền, định dạng và trùng thông tin.                                 | **Cần phân biệt đọc hồ sơ với cập nhật — 25%**: đã có hồ sơ tài khoản và `me`; chưa đủ căn cứ cho chỉnh sửa đầy đủ. [E01, E02] | Lưu bền vững, xác minh lại khi đổi email/điện thoại; không coi form chỉ đổi state là đã lưu.      |
| - [ ] **ACC12 — Xuất/xóa dữ liệu, đóng tài khoản**               | P1      | Khi người dùng yêu cầu quyền dữ liệu; xác thực danh tính, xuất hoặc ẩn/xóa dữ liệu theo chính sách lưu giữ.                         | **Chưa có luồng — 0%**. [E02]                                                                                                  | Phân biệt đóng tài khoản với xóa chứng từ giao dịch; xử lý đơn đang mở và lưu bằng chứng yêu cầu. |

### 4.2. Khuyến mãi, giữ chân khách và tiếp thị

Các mục ở nhóm này không phải điều kiện để đặt được đơn COD. Mọi ưu đãi tác động số tiền thu vẫn phải được xác thực tại server trước khi sử dụng thật.

| Checklist                                                             | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                       | Hiện trạng; tiến độ ước lượng                                                                                          | Cần để hoàn tất                                                                                                |
| --------------------------------------------------------------------- | ------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| - [ ] **MKT01 — Voucher của sàn và của shop**                         | P1      | Khách áp mã trước checkout; kiểm tra thời gian, shop/SKU, giá trị tối thiểu, mức giảm, trần và lượt dùng. | **Khung UI/local state — 10%**; chưa có bộ tính giá backend, giao diện minh họa không làm giảm tiền hợp lệ. [E02, E10] | Áp trên server, phân bổ giảm giá theo shop, chống dùng vượt lượt khi đồng thời và hoàn lượt theo chính sách.   |
| - [ ] **MKT02 — Lưu mã và kho voucher cá nhân**                       | P2      | Khách nhận/lưu mã; xem điều kiện và tình trạng dùng được/hết hạn.                                         | **Khung giao diện/local state — 10%**; chưa có nghiệp vụ bền vững ở server. [E02, E09]                                 | Quan hệ người dùng–voucher, giới hạn nhận và đồng bộ trạng thái sau mua/hủy.                                   |
| - [ ] **MKT03 — Giảm giá theo lịch và flash sale**                    | P2      | Đến khung giờ khuyến mãi; bật giá sự kiện với hạn mức từng SKU và từng khách.                             | **Chưa có nghiệp vụ backend — 0%**. [E02]                                                                              | Giá hiệu lực do server quyết định, thời gian chuẩn, lượng hàng dành riêng và test đồng thời.                   |
| - [ ] **MKT04 — Miễn/giảm phí vận chuyển**                            | P1      | Khách đáp ứng điều kiện giá trị/vùng/shop; giảm phí sau khi đã tính phí gốc.                              | **Chưa có bộ tính phí/ưu đãi — 0%**. [E02]                                                                             | Tách phí gốc và trợ giá, hạn mức, đối tượng chịu chi phí; không mặc định phí bằng 0 là miễn phí đã triển khai. |
| - [ ] **MKT05 — Combo, mua kèm, quà tặng**                            | P2      | Khách mua đủ điều kiện; server thêm ưu đãi hoặc dòng quà và kiểm tra tồn.                                 | **Chưa thấy — 0%**. [E02]                                                                                              | Điều kiện, chống cộng dồn sai, xử lý hủy/trả một phần và snapshot giá/quà.                                     |
| - [ ] **MKT06 — Điểm thưởng, hạng thành viên**                        | P2      | Sau đơn đủ điều kiện; ghi sổ điểm, lên hạng và đổi ưu đãi theo chính sách.                                | **Minh họa cục bộ — 10%**: UI có tính từ đơn local; chưa có sổ điểm server. [E02, E10]                                 | Không cộng điểm cho đơn chỉ mới tạo; chờ mốc hoàn tất/đối soát, có bút toán đảo khi hoàn trả.                  |
| - [ ] **MKT07 — Giới thiệu bạn bè/affiliate**                         | P2      | Có đơn được giới thiệu; gắn nguồn và chỉ ghi thưởng khi đủ điều kiện.                                     | **Chưa thấy — 0%**.                                                                                                    | Theo dõi attribution, chống tự giới thiệu, tính thưởng sau đối soát và chính sách thu hồi.                     |
| - [ ] **MKT08 — Email/push tiếp thị và nhắc giỏ bỏ quên**             | P2      | Người dùng đồng ý nhận tin hoặc bỏ dở giỏ; gửi nội dung theo lịch và phân khúc.                           | **Chưa có gửi tin thật — 0%**. [E02]                                                                                   | Opt-in/opt-out, giới hạn gửi, mẫu tin, hàng đợi và đo hiệu quả không lạm dụng dữ liệu.                         |
| - [ ] **MKT09 — Quản lý banner, nội dung chiến dịch và landing page** | P2      | Nhân sự marketing lên chiến dịch; lên lịch hiển thị banner/link theo kênh.                                | **Chưa chứng minh có CMS backend — 0%**; nội dung tĩnh không tính là quản trị chiến dịch.                              | CRUD có quyền, lịch hiệu lực, xem trước, liên kết hợp lệ và lưu lịch sử thay đổi.                              |

### 4.3. Đổi trả, hoàn tiền, bảo hành và tranh chấp

| Checklist                                               | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                          | Hiện trạng; tiến độ ước lượng                                                                        | Cần để hoàn tất                                                                                         |
| ------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| - [ ] **RET01 — Tạo yêu cầu trả hàng**                  | P1      | Khách đã nhận hàng trong thời hạn cho phép; chọn dòng/số lượng, lý do, gửi yêu cầu theo đơn con.             | **Khung UI/local state — 10%**; chưa có backend lưu/xử lý yêu cầu. [E02, E09, E10]                   | Kiểm tra sở hữu, hạn trả, lượng đã trả trước đó, mặt hàng không được trả và lưu yêu cầu.                |
| - [ ] **RET02 — Bằng chứng ảnh/video cho hậu mãi**      | P1      | Khi tạo hoặc bổ sung yêu cầu; tải bằng chứng gắn với đúng hồ sơ.                                             | **Khung UI — 10%**: có chọn/tên file cục bộ nhưng chưa có pipeline upload/lưu bằng chứng. [E02, E09] | Giới hạn loại/kích thước, quyền xem, quét nội dung phù hợp và thời hạn lưu.                             |
| - [ ] **RET03 — Shop tiếp nhận, duyệt/từ chối yêu cầu** | P1      | Shop nhận yêu cầu hậu mãi; phản hồi có lý do trong thời hạn, chuyển cấp nếu tranh chấp.                      | **Khung UI/local state — 10%**; seller returns chưa có workflow server. [E02, E10]                   | Trạng thái có điều kiện, SLA, thông báo và lịch sử không thể sửa tùy ý.                                 |
| - [ ] **RET04 — Vận chuyển ngược và kiểm hàng hoàn**    | P1      | Yêu cầu được chấp thuận; tạo hướng dẫn trả, ghi nhận vận đơn, nhận và kiểm hàng.                             | **Chưa có — 0%**. [E02]                                                                              | Người chịu phí, mất hàng hoàn, kết quả kiểm, ảnh/bằng chứng và trạng thái riêng.                        |
| - [ ] **RET05 — Nhập lại kho sau hoàn trả**             | P1      | Kho đã nhận và chấp nhận hàng trả; tăng hàng có thể bán hoặc chuyển kho lỗi.                                 | **Chưa có quy trình hàng hoàn — 0%**; giải phóng giữ hàng khi hủy không phải mục này. [E02, E03]     | Chỉ tăng tồn sau kiểm nhận; ghi movement và chống nhập lại hai lần.                                     |
| - [ ] **RET06 — Hoàn tiền sau COD**                     | P1      | Đã xác minh tiền thực thu và đủ điều kiện hoàn; phê duyệt, chi hoàn bằng kênh được công bố rồi lưu chứng từ. | **Chưa có — 0%**. [E02]                                                                              | Hoàn toàn/một phần, chống vượt tiền thực thu, phân quyền duyệt/chi; không giả lập hoàn qua cổng online. |
| - [ ] **RET07 — Đổi hàng và bảo hành**                  | P2      | Hàng lỗi/khách muốn đổi theo chính sách; tạo hồ sơ, nhận kiểm, cấp hàng thay thế hoặc xử lý bảo hành.        | **Chưa có — 0%**. [E02]                                                                              | Liên kết SKU mới/đơn thay thế, chênh lệch tiền, phí giao và lịch sử bảo hành.                           |
| - [ ] **RET08 — Khiếu nại và can thiệp của sàn**        | P1      | Khách/shop bất đồng, thiếu hàng hoặc giao sai; mở ticket, thu bằng chứng và đưa quyết định có thẩm quyền.    | **Chưa có backend xử lý vụ việc — 0%**. [E02]                                                        | Mã vụ việc, phân công, SLA, chống sửa chứng cứ và quyết định ảnh hưởng tiền/tồn có kiểm toán.           |
| - [ ] **RET09 — Tra cứu tiến trình hậu mãi**            | P1      | Sau gửi yêu cầu; khách/shop xem trạng thái, lịch sử, hướng dẫn và kết quả.                                   | **Chưa có dữ liệu nghiệp vụ — 0%**. [E02]                                                            | UI kết nối hồ sơ thật, phân quyền từng bên và thông báo khi thay đổi.                                   |

### 4.4. Thông báo, trung tâm trợ giúp và chính sách

| Checklist                                                     | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                    | Hiện trạng; tiến độ ước lượng                                                           | Cần để hoàn tất                                                                                    |
| ------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| - [ ] **SUP01 — Thông báo nghiệp vụ trong ứng dụng**          | P1      | Đơn đổi trạng thái, hồ sơ được duyệt, có tin nhắn hoặc yêu cầu hỗ trợ; tạo thông báo thuộc người nhận. | **Khung UI/local state — 10%**; chưa có dịch vụ thông báo bền vững ở server. [E02, E10] | Lưu thông báo, đã đọc/chưa đọc, phân trang, link đúng đối tượng và chống người khác đọc.           |
| - [ ] **SUP02 — Email/SMS/push giao dịch**                    | P1      | Cần báo xác nhận đơn, giao hàng, hậu mãi hoặc bảo mật; gửi qua hàng đợi và theo dõi kết quả.           | **Chưa có gửi thật — 0%**. [E02]                                                        | Mẫu tin, retry, chống gửi trùng và không gửi dữ liệu nhạy cảm dư thừa.                             |
| - [ ] **SUP03 — Tùy chọn nhận thông báo**                     | P2      | Người dùng chọn kênh và loại tin muốn nhận; lưu tùy chọn với ngoại lệ thông báo bắt buộc.              | **Chưa có backend — 0%**. [E02]                                                         | Phân biệt giao dịch với tiếp thị, đồng bộ lựa chọn và cơ chế hủy nhận.                             |
| - [ ] **SUP04 — FAQ, hướng dẫn mua/bán và chính sách COD**    | P1      | Khách/shop cần tra cứu quy trình; hiển thị nội dung có phiên bản và ngày hiệu lực.                     | **Chưa chứng minh nội dung/quản trị đầy đủ — 0%**.                                      | Chính sách giao, kiểm hàng, từ chối nhận, đổi trả, hoàn tiền COD và đầu mối hỗ trợ phải nhất quán. |
| - [ ] **SUP05 — Liên hệ hỗ trợ/ticket**                       | P1      | Người dùng cần sàn xử lý, không chỉ trao đổi với shop; tạo ticket và theo dõi xử lý.                   | **Chưa có backend ticket — 0%**. [E02]                                                  | Phân công, ưu tiên, đính kèm, SLA và lịch sử trao đổi.                                             |
| - [ ] **SUP06 — Điều khoản, quyền riêng tư và chấp thuận**    | P0      | Trước đăng ký/giao dịch hoặc khi chính sách đổi; cho xem điều khoản và ghi nhận chấp thuận cần thiết.  | **Chưa chứng minh cơ chế lưu chấp thuận — 0%**.                                         | Nội dung phù hợp mô hình sàn, phiên bản chính sách, thời điểm đồng ý và quyền dữ liệu.             |
| - [ ] **SUP07 — Báo cáo nội dung/tài khoản/sản phẩm vi phạm** | P1      | Người dùng phát hiện lừa đảo, hàng cấm hoặc nội dung sai; gửi báo cáo cho hàng đợi kiểm duyệt.         | **Chưa có luồng xử lý báo cáo — 0%**. [E02]                                             | Lý do, bằng chứng, chống spam, kết quả xử lý và quy trình khiếu nại quyết định.                    |

### 4.5. Vận hành kỹ thuật và chất lượng nền tảng

Những mục này không phải nút trên giao diện nhưng là chức năng vận hành cần có để giao dịch đáng tin cậy.

| Checklist                                                        | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                            | Hiện trạng; tiến độ ước lượng                                                                                                                                   | Cần để hoàn tất                                                                                                             |
| ---------------------------------------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| - [ ] **OPS01 — Quản lý schema và nâng cấp dữ liệu**             | P0      | Triển khai phiên bản mới; chạy migration có thứ tự, giữ dữ liệu cũ, kiểm tra tương thích.                      | **Một phần — 50%**: có Alembic và test nâng cấp `0002`; chưa kiểm chứng đầy đủ PostgreSQL và migration tin nhắn mới. [E02, E06]                                 | Kiểm tra baseline SQL khởi tạo so với migration, backup trước nâng cấp, diễn tập upgrade/rollback theo chính sách.          |
| - [ ] **OPS02 — Đóng gói và khởi động ứng dụng**                 | P1      | Cài môi trường mới; dựng DB, API và frontend có kiểm tra sức khỏe và cấu hình rõ ràng.                         | **Một phần — 25%**: có Dockerfile/Compose, nhưng Compose gốc chỉ bật PostgreSQL, API/migrate đang comment. [E07]                                                | Luồng triển khai đầy đủ, cấu hình môi trường không chứa bí mật mặc định, dependency đúng và tài liệu đã thử chạy.           |
| - [ ] **OPS03 — CI và kiểm thử tự động**                         | P0      | Khi thay đổi code; chạy test, kiểm tra build và migration để phát hiện hồi quy.                                | **Một phần — 50%**: 13 test backend chạy đạt cục bộ; workflow nằm dưới `ecom-backend/.github/workflows`, chưa phải bằng chứng CI gốc repo đang chạy. [E06, E08] | Workflow ở vị trí được nền tảng CI đọc, chạy backend/frontend, môi trường sạch, công bố kết quả và chặn merge khi thất bại. |
| - [ ] **OPS04 — Test đồng thời tồn kho và giao dịch PostgreSQL** | P0      | Hai khách mua SKU cuối, vừa hủy vừa xuất kho hoặc sửa tồn; kiểm tra bất biến trong giao dịch thật.             | **Một phần — 25%**: có thiết kế giữ tồn/khóa hàng; SQLite không chứng minh hành vi đồng thời PostgreSQL. [E03, E06]                                             | Test nhiều kết nối đồng thời, rollback, deadlock/retry có giới hạn; không bán vượt tồn hoặc giữ tồn âm.                     |
| - [ ] **OPS05 — Log có cấu trúc, tracing và audit vận hành**     | P1      | Có lỗi hoặc khiếu nại; tra cứu từ request đến đơn, tác nhân và thay đổi dữ liệu.                               | **Chưa đủ — 25%**: có audit một số tác vụ quản trị; chưa có bằng chứng correlation ID/structured logging đầy đủ. [E02, E03]                                     | Log không lộ token/dữ liệu nhạy cảm; truy vết, quyền đọc và thời hạn lưu.                                                   |
| - [ ] **OPS06 — Giám sát, cảnh báo và health check thực chất**   | P1      | Dịch vụ lỗi/chậm/DB mất kết nối; phát hiện và cảnh báo người trực.                                             | **Một phần — 25%**: có mô tả health endpoint và healthcheck DB; chưa chứng minh metrics/alert. [E02, E07]                                                       | Liveness/readiness, tỷ lệ lỗi, độ trễ, dung lượng, job lỗi và quy trình xử lý cảnh báo.                                     |
| - [ ] **OPS07 — Backup, khôi phục và phục hồi thảm họa**         | P0      | Mất dữ liệu, nâng cấp hỏng hoặc sự cố hạ tầng; khôi phục theo mục tiêu mất dữ liệu/thời gian.                  | **Chưa có quy trình đã xác minh — 0%**. Volume DB không phải backup. [E07]                                                                                      | Backup mã hóa ngoài máy chạy, lịch lưu, kiểm tra khôi phục và người chịu trách nhiệm.                                       |
| - [ ] **OPS08 — Bảo mật triển khai và bí mật**                   | P0      | Triển khai thật; dùng HTTPS, cấu hình secret riêng, phân quyền DB/storage và giới hạn truy cập quản trị.       | **Cần xác minh môi trường thật — 25%**: có nền tảng xác thực và cấu hình, chưa đủ bằng chứng hardening. [E02, E07]                                              | Không dùng mật khẩu mẫu, không commit secret; kiểm tra CORS, header, TLS, cấu hình production và dependency.                |
| - [ ] **OPS09 — File upload và kho media**                       | P1      | Shop/người dùng tải ảnh sản phẩm, avatar, bằng chứng; lưu file thật và trả URL an toàn.                        | **Chưa có media backend hoàn chỉnh — 0%**; trường URL ảnh không phải upload. [E02]                                                                              | Kiểm tra file, dung lượng/quota, quyền truy cập, xóa mồ côi, ảnh thumbnail và sao lưu.                                      |
| - [ ] **OPS10 — Hàng đợi, retry và chống xử lý sự kiện trùng**   | P1      | Gửi thông báo, tạo vận đơn hoặc nhận kết quả xử lý nền; lưu tác vụ và retry có kiểm soát.                      | **Chưa có cơ chế đầy đủ — 0%**. [E02]                                                                                                                           | Ghi sự kiện cùng giao dịch hoặc outbox, idempotency ở consumer, dead-letter và giám sát.                                    |
| - [ ] **OPS11 — Hiệu năng, phân trang và chịu tải**              | P1      | Danh mục/đơn/tin nhắn tăng lớn; giới hạn dữ liệu mỗi lần và giữ thời gian phản hồi hợp lý.                     | **Một phần — 25%**: test đã xác nhận phân trang catalog, chưa là test tải toàn hệ thống. [E06]                                                                  | Phân trang các danh sách lớn, index phù hợp, đo tải, kiểm tra N+1 và giới hạn kết quả.                                      |
| - [ ] **OPS12 — Kiểm thử bảo mật, phân quyền và quyền riêng tư** | P0      | Trước phát hành và khi đổi chức năng nhạy cảm; kiểm tra truy cập chéo tài khoản/shop, input và dữ liệu trả về. | **Một phần — 50%**: test có các trường hợp từ chối truy cập chéo; chưa là audit bảo mật đầy đủ. [E01, E06]                                                      | Bộ test cho từng tài nguyên, tài khoản bị khóa, file, dữ liệu cá nhân; không suy ra an toàn từ một test thành công.         |
| - [ ] **OPS13 — Tương thích mobile và khả năng tiếp cận**        | P1      | Dùng trên điện thoại, bàn phím hoặc trình đọc màn hình; thao tác mua và quản lý đơn không bị chặn.             | **Chưa nghiệm thu — 0% được xác minh**; không kết luận UI chưa có responsive.                                                                                   | Chạy test breakpoint, focus, nhãn lỗi, tương phản, modal và luồng checkout trên thiết bị thật.                              |
| - [ ] **OPS14 — Đa ngôn ngữ, tiền tệ và múi giờ**                | P2      | Mở rộng đối tượng dùng; thống nhất định dạng giá VND, thời gian và nội dung dịch thuật.                        | **Chưa chứng minh cơ chế tập trung — 0%**.                                                                                                                      | Một đơn có một tiền tệ, quy tắc làm tròn, lưu thời gian chuẩn; không đổi giá bằng định dạng UI.                             |

### 4.6. Khám phá sản phẩm và cửa hàng

| Checklist                                                               | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                   | Hiện trạng; tiến độ ước lượng                                                                                                                                                                     | Cần để hoàn tất                                                                                                     |
| ----------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| - [ ] **CAT01 — Trang chủ và các khối sản phẩm**                        | P1      | Khách vào sàn; xem danh mục, sản phẩm nổi bật/mới, banner và điều hướng.              | **Một phần — 50%**: có trang chủ và backbone catalog từ API; chưa đủ bằng chứng các khối marketing được quản trị bằng dữ liệu thật. [E09]                                                         | Tách nội dung tĩnh và động; không gắn nhãn “bán chạy/flash sale” nếu không có dữ liệu tương ứng.                    |
| - [ ] **CAT02 — Danh mục, thương hiệu và danh sách sản phẩm công khai** | P0      | Khách duyệt hàng; API chỉ trả sản phẩm đủ điều kiện công khai và phân trang.          | **Có API và UI đọc dữ liệu — 75%**; test xác nhận phân trang API và ẩn hàng khi danh mục ngừng hoạt động. [E06, E09]                                                                              | Kiểm tra UI nhiều trang, không chỉ tập sản phẩm đã tải; loading/error và liên kết danh mục chính xác.               |
| - [ ] **CAT03 — Tìm kiếm từ khóa**                                      | P0      | Khách nhập tên/từ khóa; tìm sản phẩm đúng điều kiện bán và trả kết quả có phân trang. | **Có luồng client-side — 75%**: provider gọi `loadAllListingProducts` rồi frontend tìm/lọc trên tập đã tải, không chỉ mặc định một trang. [E09]                                                   | Test tiếng Việt/kết quả rỗng và tải lỗi giữa chừng; ở quy mô lớn cần server search thay tải toàn catalog.           |
| - [ ] **CAT04 — Lọc và sắp xếp nâng cao**                               | P1      | Khách thu hẹp theo giá, danh mục, hãng, rating, shop, tồn; sắp giá/mới/bán chạy.      | **Một phần — 50%**: UI có xử lý client-side; backend chưa có bộ lọc/giá nâng cao đầy đủ. [E02, E09]                                                                                               | Áp dụng trên toàn bộ tập kết quả, không lọc riêng trang đã tải; chỉ dùng số bán/rating thật.                        |
| - [ ] **CAT05 — Chi tiết sản phẩm đầy đủ và dữ liệu trung thực**        | P0      | Khách mở sản phẩm; xem mô tả, ảnh, SKU, giá, tồn, shop và điều kiện mua chính xác.    | **Gần đủ dữ liệu lõi — 90%**: ProductDetailPage dùng `useProduct`; map mô tả/ảnh/variant và tồn khả dụng từ response chi tiết. Rating/review tổng hợp và thông số còn chưa hoàn chỉnh. [E06, E09] | Nghiệm thu UI, rating thật, thuộc tính và thông tin thương hiệu chính xác; không biến shop name thành brand thực.   |
| - [ ] **CAT06 — Chọn SKU, giá và tồn theo biến thể**                    | P0      | Khách chọn màu/kích thước; giá và lượng có thể mua đổi theo SKU thực.                 | **Có tích hợp dữ liệu — 75%**: detail map ID, giá chênh và stock từ variant server; giỏ đăng nhập dùng API. [E06, E09]                                                                            | Nghiệm thu chọn SKU/thêm giỏ, giới hạn số lượng và SKU không bán; kiểm tra lại lúc checkout.                        |
| - [ ] **CAT07 — Ảnh, video và thông số sản phẩm**                       | P1      | Khách cần xem kỹ hàng; thư viện media, thuộc tính và mô tả gắn đúng sản phẩm.         | **Một phần — 50%**: detail đọc gallery/mô tả server; video, highlights/specifications và upload chưa đầy đủ. [E09]                                                                                | Thứ tự ảnh, alt text, thông số chuẩn và upload an toàn; phân biệt URL ảnh có sẵn với tính năng tải ảnh.             |
| - [ ] **CAT08 — Trang công khai của shop**                              | P1      | Khách xem người bán; thông tin shop, sản phẩm được duyệt, đánh giá và chính sách.     | **Một phần — 50%**: có API shop và giao diện công khai; chưa đủ chính sách/chỉ số thật. [E02, E09]                                                                                                | Lọc sản phẩm đúng shop và trạng thái; công khai liên hệ/chính sách cần thiết, không lộ thông tin nội bộ.            |
| - [ ] **CAT09 — Xem đánh giá đã xác minh**                              | P1      | Khách cân nhắc mua; xem nhận xét từ đơn đủ điều kiện và tổng hợp sao.                 | **Một phần — 25%**: có API public review, nhưng detail chưa nối list và hardcode rating/count0; trang viết dùng demo/local. Xem B08. [E06, E09]                                                                                                 | UI lấy review thật, rating tổng hợp đúng, phân trang và xử lý sản phẩm chưa có đánh giá.                            |
| - [ ] **CAT10 — Lịch sử tìm kiếm và sản phẩm đã xem**                   | P2      | Khách quay lại tìm hàng; lưu lịch sử theo lựa chọn và cho xóa.                        | **Khung giao diện/local state — 10%**; chưa có nghiệp vụ bền vững ở server. [E02, E09]                                                                                                            | Quyền riêng tư, giới hạn lịch sử, đồng bộ khi đăng nhập nếu cần.                                                    |
| - [ ] **CAT11 — So sánh sản phẩm**                                      | P2      | Khách chọn nhiều hàng; so thông số cùng nhóm theo dữ liệu chuẩn.                      | **Chưa chứng minh hoàn chỉnh — 0%**.                                                                                                                                                              | Giới hạn số hàng, chuẩn hóa đơn vị/thuộc tính và không so thông số tự bịa.                                          |
| - [ ] **CAT12 — Liên quan, bán kèm và gợi ý cá nhân**                   | P2      | Khách xem hàng hoặc mua xong; gợi ý từ danh mục/hành vi nhưng vẫn lọc hàng hợp lệ.    | **Chưa có bộ gợi ý thực — 0%**. [E02]                                                                                                                                                             | Rule baseline trước, đo hiệu quả, xử lý khách mới và không gợi ý hàng bị khóa/hết bán.                              |
| - [ ] **CAT13 — SEO và chia sẻ sản phẩm**                               | P2      | Công cụ tìm kiếm/người dùng mở link trực tiếp; có URL và metadata đúng.               | **Chưa nghiệm thu — 0% được xác minh**.                                                                                                                                                           | Title/description/canonical, sitemap, preview chia sẻ, link chi tiết không phụ thuộc tập dữ liệu tải ở trang trước. |

### 4.7. Địa chỉ, yêu thích, theo dõi và giỏ hàng

| Checklist                                                 | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                              | Hiện trạng; tiến độ ước lượng                                                                                                               | Cần để hoàn tất                                                                                               |
| --------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| - [ ] **CUS01 — Sổ địa chỉ và địa chỉ mặc định**          | P0      | Khách thêm/chọn địa chỉ nhận; lưu người nhận, điện thoại và địa chỉ, chỉ chủ tài khoản thao tác. | **Gần đủ cơ bản — 90%**: có API/UI thêm/xóa, checkout tải địa chỉ từ server và ưu tiên mặc định. [E06, E09]                                 | Kiểm tra sửa địa chỉ, tối đa một mặc định và địa chỉ bị xóa trong lúc checkout; chạy UI E2E.                  |
| - [ ] **CUS02 — Chuẩn hóa địa chỉ và vùng phục vụ**       | P1      | Khách nhập địa chỉ; kiểm tra cấp hành chính, số điện thoại, vùng giao và thông tin bắt buộc.     | **Một phần — 25%**: có trường/validation cơ bản; chưa có danh mục địa lý hoặc khả năng giao thực tế. [E06]                                  | Dữ liệu địa lý được duy trì, chọn cấp phụ thuộc, cảnh báo không giao được.                                    |
| - [ ] **CUS03 — Yêu thích sản phẩm**                      | P1      | Khách lưu hàng để mua sau; lưu theo tài khoản, tải lại và bỏ lưu được.                           | **Một phần — 50%**: backend có favorites; frontend lưu wishlist cục bộ, chưa nối xuyên suốt. [E02, E09]                                     | Tích hợp API, đồng bộ nhiều thiết bị và xử lý hàng ẩn/ngừng bán.                                              |
| - [ ] **CUS04 — Theo dõi shop**                           | P2      | Khách muốn quay lại shop; lưu theo tài khoản và bỏ theo dõi.                                     | **Một phần — 50%**: backend có followed shops; UI tương tác provider cục bộ. [E02, E09]                                                     | Nối API, danh sách theo dõi thật, không tự gửi tiếp thị khi chưa được đồng ý.                                 |
| - [ ] **CRT01 — Giỏ hàng khách chưa đăng nhập**           | P2      | Guest thêm SKU; lưu giỏ trình duyệt và giữ khi quay lại.                                         | **Một phần — 25%**: có đọc storage nhưng chưa persist thay đổi cartItems; summary thiếu variant khiến reload không khôi phục đủ. Xem B12. [E09]                                                     | Xác định chính sách guest, xác thực lại giá/tồn khi đăng nhập; không tin dữ liệu trình duyệt.                 |
| - [ ] **CRT02 — Giỏ hàng theo tài khoản**                 | P0      | Khách đã đăng nhập thêm/sửa/xóa SKU; giỏ lưu DB và dùng được trên nhiều thiết bị.                | **Đã nối — 75%**: tài khoản dùng API lưu giỏ; lỗi kiểu tiền/loading cần sửa. Guest chủ yếu state, chưa persist đầy đủ. [E06, E09]             | Kiểm tra UI E2E, tải lại sau đăng nhập/reload và cách ly tài khoản trên cùng máy; gộp giỏ guest là mục riêng. |
| - [ ] **CRT03 — Đổi số lượng, xóa dòng và chọn dòng mua** | P0      | Khách điều chỉnh giỏ, chỉ mua vài dòng; số lượng hợp lệ và dòng không chọn vẫn giữ.              | **Gần đủ cơ bản — 90%**: backend có test checkout dòng chọn; UI giỏ đăng nhập dùng API, checkout gửi cart item IDs thật. [E06, E09]         | Nghiệm thu giới hạn tồn, phản hồi lỗi, chọn tất cả theo shop và reload lựa chọn.                              |
| - [ ] **CRT04 — Nhóm hàng theo shop và tạm tính**         | P0      | Giỏ có nhiều shop; hiển thị từng nhóm và tổng theo dòng được chọn.                               | **Một phần — 50%**: có mô hình đơn con/API dữ liệu shop và giỏ UI; chưa nghiệm thu kết quả xuyên suốt. [E06, E09]                           | Tính server-side lúc đặt, không lẫn phí/giảm giữa shop; xử lý dòng mất hiệu lực.                              |
| - [ ] **CRT05 — Gộp giỏ guest khi đăng nhập**             | P2      | Guest có giỏ rồi đăng nhập; gộp theo SKU và giới hạn số lượng, không nhân đôi.                   | **Chưa chứng minh có luồng API — 0%**. [E02, E09]                                                                                           | Quy tắc xung đột, dữ liệu cũ, sản phẩm hết bán và xác nhận của khách khi cần.                                 |
| - [ ] **CRT06 — Cảnh báo đổi giá, hết hàng và ngừng bán** | P0      | Giá/tồn thay đổi từ lúc thêm giỏ; đánh dấu dòng và yêu cầu xác nhận lại nếu cần.                 | **Một phần — 50%**: backend kiểm tra tại checkout, giỏ đăng nhập dùng API; chưa nghiệm thu cảnh báo thay đổi giữa hai thời điểm. [E03, E09] | Hiển thị giá mới, lý do không mua được; server vẫn là nơi quyết định cuối.                                    |

### 4.8. Checkout và tài chính COD

| Checklist                                                     | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                        | Hiện trạng; tiến độ ước lượng                                                                                                                                                                                        | Cần để hoàn tất                                                                                             |
| ------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| - [x] **COD01 — Chỉ chấp nhận COD: phạm vi kiểm tra backend** | P0      | Mỗi lần gọi checkout; server từ chối phương thức khác COD kể cả client tự sửa payload.     | **Đủ phạm vi test — 100%**: test `VNPAY` trả lỗi và COD tạo được đơn. [E06]                                                                                                                                          | Giữ regression; kết nối checkout UI là mục COD02 riêng.                                                     |
| - [ ] **COD02 — Checkout UI tạo đơn server thật**             | P0      | Khách bấm đặt hàng; gửi ID địa chỉ/dòng giỏ thật, nhận order ID từ backend rồi mở kết quả. | **Đã nối nhưng còn blocker — 75%**: gọi checkout thật, nhưng tổng Decimal strings, empty snapshot và lỗi refresh sau commit cần sửa (B01/B03/B04). Không dùng `placeDemoOrder` cho checkout hiện tại. [E09] | Chạy UI E2E với API/DB thật, kiểm tra lỗi mạng và giá/phí hiển thị; chưa có idempotency phía server.        |
| - [ ] **COD03 — Kiểm tra chủ sở hữu và điều kiện checkout**   | P0      | Trước tạo đơn; xác thực địa chỉ, dòng giỏ, SKU, shop, số lượng và giá từ DB.               | **Có backend lõi nhưng lỗi điều kiện bán — 50%**: có test quyền/tồn; đã tái hiện category inactive vẫn checkout201 (B02). [E06]                                                                                                                      | Mở rộng test khóa shop/sản phẩm/giá thay đổi và UI hiển thị nguyên nhân chính xác.                          |
| - [ ] **COD04 — Bảng tính giá cuối cùng và số cần thu**       | P0      | Trước xác nhận; server tính tiền hàng, phí giao, giảm giá/thuế nếu có rồi trả breakdown.   | **Một phần — 50%**: hiện chủ yếu subtotal hàng; chưa tính shipping/voucher/tax/commission. [E02]                                                                                                                     | Chốt thành phần áp dụng; snapshot giá/tổng theo shop, quy tắc làm tròn và số tiền COD phải khớp.            |
| - [ ] **COD05 — Chia đơn nhiều shop trong một checkout**      | P0      | Giỏ chứa nhiều shop; tạo đơn khách và các đơn con theo shop trong một giao dịch.           | **Có thiết kế/backend — 75%**; chưa có bằng chứng test đầy đủ nhiều shop và UI thực. [E02, E03]                                                                                                                      | Test hủy/giao một phần, tổng hợp trạng thái, phí/thu từng shop và rollback khi một phần lỗi.                |
| - [ ] **COD06 — Chống đặt trùng khi retry**                   | P0      | Khách nhấn hai lần, mạng timeout hoặc client gửi lại; cùng khóa checkout trả cùng kết quả. | **Chưa có — 0%**. [E03]                                                                                                                                                                                              | Idempotency key gắn khách, payload và kết quả; khóa/unique DB; test đồng thời và retry sau timeout.         |
| - [ ] **COD07 — Giữ hàng và hết hạn chờ xử lý**               | P0      | Đơn tạo giữ tồn; hết hạn/chưa được chấp nhận thì giải phóng theo chính sách.               | **Một phần — 50%**: đã giữ tồn và trả khi hủy; chưa có cơ chế hết hạn chờ được xác minh. [E03, E06]                                                                                                                  | Thời hạn rõ, job hết hạn an toàn và không giải phóng đơn đã xuất kho.                                       |
| - [ ] **COD08 — Bản ghi tiền COD chờ thu**                    | P0      | Khi tạo đơn COD; tạo bản ghi phương thức và số tiền chưa thu.                              | **Có backend nền — 75%**: tài liệu xác nhận payment pending, không giả trạng thái thu thành công. [E02]                                                                                                              | UI đọc trạng thái thật, gắn số cần thu từng đơn con/kiện và test nhất quán khi hủy.                         |
| - [ ] **COD09 — Xác minh đã thu tiền mặt**                    | P0      | Bên giao/nhân sự có quyền xác nhận tiền thực nhận; ghi số tiền, thời điểm và bằng chứng.   | **Chưa có quy trình — 0%**. [E02]                                                                                                                                                                                    | Không cho khách tự đánh dấu tài chính đã thu; chống xác nhận trùng, thiếu/thừa và sửa lịch sử.              |
| - [ ] **COD10 — Đối soát tiền thu hộ và sai lệch**            | P0      | Nhận tiền từ đơn vị giao; đối chiếu từng đơn, phí thu hộ, tiền nộp và chênh lệch.          | **Chưa có — 0%**. [E02]                                                                                                                                                                                              | Lô đối soát, tách thu hộ/đã nộp, bằng chứng, duyệt điều chỉnh và báo cáo công nợ.                           |
| - [ ] **COD11 — Đối soát với shop và hoa hồng sàn**           | P1      | Sàn cần thanh toán tiền hàng cho shop sau thu hộ; tính phí/hoàn trả và số phải trả.        | **Chưa có tính commission/payout — 0%**. [E02]                                                                                                                                                                       | Chọn mô hình shop thu trực tiếp hay sàn thu hộ; sổ công nợ và phiếu chi xác nhận, không bắt buộc ví online. |
| - [ ] **COD12 — Hạn mức và vùng cho phép COD**                | P1      | Đơn vượt trần tiền, địa chỉ không phục vụ hoặc rủi ro cao; chặn/đề nghị xử lý thủ công.    | **Chưa có policy engine — 0%**.                                                                                                                                                                                      | Khi COD bị chặn phải giải thích, không tự chuyển sang thanh toán online.                                    |
| - [ ] **COD13 — Phiếu đặt hàng, biên nhận và hóa đơn**        | P1      | Sau đặt/thu tiền; khách/shop nhận chứng từ phản ánh đúng giai đoạn.                        | **Một phần — 25%**: có snapshot dòng mua; chưa có phát hành chứng từ/hóa đơn. [E02, E06]                                                                                                                             | Phân biệt xác nhận đơn với biên nhận đã thu và hóa đơn theo nghĩa vụ thực tế; tải/in có quyền.              |

### 4.9. Đơn hàng, giao hàng và tồn kho

| Checklist                                               | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                         | Hiện trạng; tiến độ ước lượng                                                                                                                | Cần để hoàn tất                                                                                        |
| ------------------------------------------------------- | ------- | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| - [ ] **ORD01 — Khách xem danh sách/chi tiết đơn thật** | P0      | Sau đặt hàng hoặc mở lịch sử; truy vấn đơn thuộc tài khoản với items, shop, địa chỉ và tiền.                | **Gần đủ cơ bản — 90%**: API có test; OrdersPages hiện dùng `useOrders`/`useOrderDetail`, hiển thị dữ liệu server, loading/error. [E06, E09] | Chạy UI E2E, filter/phân trang đầy đủ và kiểm tra mở trực tiếp bằng ID thật.                           |
| - [ ] **ORD02 — Lịch sử trạng thái và lý do**           | P1      | Cần theo dõi/tra soát; hiển thị mốc chuyển, người thực hiện và lý do.                                       | **Một phần — 50%**: backend có mô hình lịch sử và luồng trạng thái; UI chưa nghiệm thu dữ liệu server. [E02, E03]                            | Bao phủ mọi chuyển trạng thái, không để timeline demo thay lịch sử thật.                               |
| - [ ] **ORD03 — Khách hủy trước khi giao**              | P0      | Khách không muốn mua khi còn trạng thái cho phép; server hủy và trả giữ tồn.                                | **Gần đủ cơ bản — 90%**: test API đạt, chặn hủy sau gửi; UI gọi `cancelShopOrder` và tải lại chi tiết. [E06, E09]                            | Nghiệm thu UI, lý do hủy và test đua với shop xuất kho; không “hoàn tiền” khi chưa thu.                |
| - [ ] **ORD04 — Khách xác nhận nhận hàng**              | P0      | Hàng đã giao; chỉ chủ đơn con ở trạng thái phù hợp xác nhận nhận.                                           | **Gần đủ cơ bản — 90%**: API/test có; UI gọi `confirmReceived` rồi refetch dữ liệu server. [E06, E09]                                        | Chạy UI E2E, test xác nhận sai/lặp; tách tiền đã thu và cơ chế xác minh giao thực tế.                  |
| - [ ] **ORD05 — Yêu cầu sửa địa chỉ/ghi chú đơn**       | P1      | Khách phát hiện thông tin sai trước mốc khóa; shop chấp thuận nếu còn thay đổi được.                        | **Chưa có workflow — 0%**.                                                                                                                   | Không sửa snapshot sau giao tùy tiện; tính lại phí nếu địa chỉ thay đổi và lưu lịch sử.                |
| - [ ] **ORD06 — Mua lại từ đơn cũ**                     | P2      | Khách chọn mua lại; thêm SKU đang bán vào giỏ với giá/tồn hiện tại.                                         | **Chưa chứng minh luồng server — 0%**.                                                                                                       | Không lấy giá snapshot cũ làm giá mới; báo dòng không còn bán.                                         |
| - [ ] **ORD07 — Seller tiếp nhận/xử lý/gửi đơn**        | P0      | Shop có đơn con mới; xác nhận, đóng gói, gửi theo thứ tự và chỉ được thao tác shop của mình.                | **Gần đủ cơ bản — 90%**: API/test có; seller orders UI hiện tải đơn server, gọi advance và refetch. [E06, E10]                               | Nghiệm thu UI dữ liệu thật, các nhánh sai trạng thái và thông tin giao hàng đầy đủ.                    |
| - [ ] **ORD08 — Seller hủy trước giao**                 | P0      | Shop hết khả năng giao khi còn đủ điều kiện; hủy đơn con và giải phóng giữ tồn.                             | **Gần đủ cơ bản — 90%**: test hủy lần hai và advance sau hủy bị chặn; seller UI gọi cancel API và refetch. [E06, E10]                        | Nghiệm thu UI, lý do và thông báo khách, test cạnh tranh với gửi hàng.                                 |
| - [ ] **SHP01 — Phí giao hàng, hình thức giao và ETA**  | P0      | Khách chọn địa chỉ; tính phí/thời gian theo shop, kiện, vùng và dịch vụ.                                    | **Chưa có backend thật — 0%**; lựa chọn shipping frontend là dữ liệu tĩnh. [E02, E09]                                                        | Bảng phí thủ công có thể đủ MVP; không bắt buộc hãng tích hợp nhưng phải tính/hiển thị đúng trước đặt. |
| - [ ] **SHP02 — Tạo kiện/vận đơn và bàn giao**          | P1      | Shop đóng gói/gửi; tạo bản ghi kiện, mã theo dõi, người bàn giao và tiền thu hộ.                            | **Một phần — 25%**: có shipment khi chuyển SHIPPED; chưa có tích hợp/vận đơn đầy đủ. [E02, E03]                                              | Mã vận đơn, nhãn, kiện đa shop và số COD; quy trình thủ công có chứng từ nếu chưa tích hợp hãng.       |
| - [ ] **SHP03 — Theo dõi hành trình giao thực tế**      | P1      | Kiện di chuyển; nhận cập nhật đối tác hoặc cập nhật có phân quyền, hiển thị cho khách.                      | **Một phần — 25%**: có trạng thái đơn, chưa có hành trình hãng giao thực. [E02]                                                              | Mốc thực tế, chống sự kiện trùng/đến muộn, không đồng nhất SHIPPED với đã giao.                        |
| - [ ] **SHP04 — Giao thất bại, giao lại, từ chối nhận** | P0      | Không liên hệ được hoặc khách từ chối; ghi lý do và quyết định giao lại/hoàn về.                            | **Chưa có nghiệp vụ đầy đủ — 0%**. [E02]                                                                                                     | Trạng thái riêng, phí theo chính sách, tồn đang đi đường và không ghi tiền đã thu giả.                 |
| - [ ] **SHP05 — Tích hợp hãng vận chuyển**              | P2      | Quy mô cần tự động tạo vận đơn/tính phí/theo dõi; gọi API đối tác với xác thực.                             | **Chưa có — 0%**. [E02]                                                                                                                      | Hợp đồng tích hợp, sandbox, webhook đáng tin cậy và fallback thủ công; không cần cho MVP giao nội bộ.  |
| - [ ] **INV01 — Tồn theo SKU và lượng khả dụng**        | P0      | Hiển thị/mua/điều chỉnh hàng; khả dụng = tồn thực có trừ phần giữ hợp lệ.                                   | **Có backend và detail UI — 75%**: test đọc tồn/giữ tồn; detail dùng `available_quantity` từ server. [E03, E06, E09]                         | Kiểm tra tất cả màn hình phản ánh tồn thật, bất biến không âm và test PostgreSQL đồng thời.            |
| - [ ] **INV02 — Giữ, xuất và trả giữ đúng một lần**     | P0      | Checkout giữ hàng; gửi hàng trừ thực có và giải phóng giữ; hủy trước gửi chỉ trả giữ.                       | **Có test API — 90%** cho trường hợp cơ bản; chưa chứng minh các race condition. [E06]                                                       | Giao dịch đồng thời và retry; không trừ tồn hai lần khi gọi lại.                                       |
| - [ ] **INV03 — Nhập/điều chỉnh tồn và sổ movement**    | P0      | Shop nhập hàng hoặc sửa sai kho; điều chỉnh số lượng, ghi lý do/tác nhân, không làm thấp hơn hàng đang giữ. | **Có backend nền — 50%**; chưa nghiệm thu toàn luồng UI và kiểm kê. [E02, E03]                                                               | Quyền riêng, lý do, log, test ràng buộc hàng giữ và không chỉnh biến mất hàng đang giao.               |
| - [ ] **INV04 — Cảnh báo sắp hết và kiểm kê**           | P1      | SKU dưới ngưỡng hoặc đến kỳ; cảnh báo, đối chiếu thực tế và lập phiếu điều chỉnh.                           | **Chưa có quy trình hoàn chỉnh — 0%**.                                                                                                       | Ngưỡng theo SKU/shop, người nhận cảnh báo và lịch sử kiểm kê.                                          |
| - [ ] **INV05 — Nhiều kho, lô/serial/hạn sử dụng**      | P2      | Hàng cần truy xuất hoặc nhiều địa điểm; phân bổ tồn và xuất theo quy tắc.                                   | **Chưa có — 0%**; hiện nền một số dư theo variant. [E03]                                                                                     | Chỉ đưa vào nếu loại hàng yêu cầu; thiết kế reservation theo kho/lô và điều chuyển.                    |

### 4.10. Đánh giá và trao đổi khách–shop

| Checklist                                              | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                      | Hiện trạng; tiến độ ước lượng                                                                                                | Cần để hoàn tất                                                                                                    |
| ------------------------------------------------------ | ------- | -------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| - [ ] **REV01 — Đánh giá từ đơn đã nhận**              | P1      | Khách nhận hàng; chấm 1–5 sao và bình luận cho dòng mua đủ điều kiện, không tạo trùng.                   | **Một phần — 50%**: backend có rule/test; UI dùng đơn demo và local reviews, không gọi API. Xem B08. [E03, E06, E09]                             | UI gắn order item thật; test người ngoài/chưa nhận/trùng, tổng hợp rating đúng.                                    |
| - [ ] **REV02 — Sửa đánh giá và ảnh/video**            | P2      | Khách muốn bổ sung trong hạn; thay đổi được lưu phiên bản hoặc lịch sử.                                  | **Chưa có backend đầy đủ — 0%**. [E02]                                                                                       | Chính sách hạn sửa, upload và kiểm duyệt không làm mất bằng chứng gốc.                                             |
| - [ ] **REV03 — Shop phản hồi và báo cáo đánh giá**    | P1      | Shop cần giải thích hoặc người dùng phát hiện vi phạm; phản hồi/báo cáo không được tự xóa review hợp lệ. | **Chưa có nghiệp vụ server — 0%**. [E02]                                                                                     | Quyền, moderation, lý do ẩn và lịch sử; chống trả đũa khách.                                                       |
| - [ ] **MSG01 — Hội thoại khách–shop lưu DB**          | P1      | Khách hỏi trước/sau mua; tạo hoặc mở hội thoại đúng shop, hai bên gửi và đọc tin.                        | **Gần đủ chat text cơ bản — 90%**: backend/test có, customer inbox hiện gọi API tạo/tải/gửi hội thoại và polling. [E06, E10] | Nghiệm thu UI và migration trên DB đã dùng; không suy ra đã có read receipt/file hoặc realtime push.               |
| - [ ] **MSG02 — Hộp thư và phân quyền hội thoại**      | P1      | Khách/seller mở inbox; chỉ thấy hội thoại được phép, nhân sự ngoài shop bị chặn.                         | **Có API/test — 75%**. [E06, E10]                                                                                            | Test gửi tin trái phép, shop member bị thu hồi, tài khoản khóa và dữ liệu cá nhân tối thiểu.                       |
| - [ ] **MSG03 — Cập nhật tin mới, đã đọc và đính kèm** | P2      | Có tin mới; cập nhật không cần thao tác tải lại, báo chưa đọc và file an toàn.                           | **Một phần — 25%**: inbox khách có polling 3 giây; chưa đủ trạng thái đọc/file hoặc realtime push. [E10]                     | Phân trang tin cũ, chống request chồng, unread/read, upload an toàn; không gọi polling là WebSocket đã triển khai. |
| - [ ] **MSG04 — Chặn/báo cáo spam và chuyển hỗ trợ**   | P1      | Hội thoại bị lạm dụng hoặc cần sàn xử lý; chặn và tạo báo cáo/ticket có bằng chứng.                      | **Chưa có workflow — 0%**.                                                                                                   | Giới hạn tần suất/độ dài, lưu chứng cứ có quyền và khả năng xem lại để xử lý tranh chấp.                           |

### 4.11. Đăng ký bán hàng, quản lý shop và nhân viên

| Checklist                                                 | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                          | Hiện trạng; tiến độ ước lượng                                                                                                               | Cần để hoàn tất                                                                                               |
| --------------------------------------------------------- | ------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| - [ ] **SEL01 — Nộp hồ sơ mở shop và xem kết quả**        | P0      | Tài khoản đăng ký bán; nhập shop/slug/loại hình, gửi chờ duyệt, xem duyệt/từ chối.           | **Đã nối UI/API và có test — 90%**. Hồ sơ gửi/tải và admin duyệt lưu DB; chưa browser E2E. [E06]                                                                                                            | Nghiệm thu UI với hồ sơ thật, lý do từ chối và chính sách nộp lại.                                            |
| - [ ] **SEL02 — Xác minh hồ sơ kinh doanh/KYC**           | P1      | Sàn cần xác nhận người bán trước hoạt động; thu giấy tờ tối thiểu và kiểm tra có phân quyền. | **Một phần — 25%**: có loại hình cá nhân/doanh nghiệp, chưa có upload/xác minh đầy đủ. [E02, E06]                                           | Quy tắc theo mô hình pháp lý, bảo vệ giấy tờ và audit quyết định; không gọi trường nhập text là KYC hoàn tất. |
| - [ ] **SEL03 — Hồ sơ shop, logo/banner và liên hệ**      | P1      | Chủ shop cập nhật thông tin; lưu tên, mô tả, media và liên hệ công khai thích hợp.           | **Một phần — 50%**: có nền shop/API; media upload/chính sách đầy đủ còn thiếu. [E02, E03]                                                   | UI lưu thật, kiểm tra quyền chủ shop, bảo vệ slug và ảnh.                                                     |
| - [ ] **SEL04 — Địa chỉ lấy/trả hàng và chính sách shop** | P1      | Shop chuẩn bị giao/nhận hoàn; thiết lập địa chỉ và chính sách phù hợp sàn.                   | **Chưa đủ nghiệp vụ — 25%** theo nền thông tin shop hiện có.                                                                                | Dữ liệu được luồng shipping/return sử dụng thực, kiểm tra vùng phục vụ và phiên bản chính sách.               |
| - [ ] **SEL05 — Tạm nghỉ, ngừng bán và mở lại shop**      | P1      | Shop nghỉ hoặc sàn đình chỉ; chặn mua mới nhưng vẫn xử lý đơn/hậu mãi cũ.                    | **Một phần — 75%**: admin kiểm soát status; checkout đã chặn `is_on_vacation`. Chưa nghiệm thu thao tác UI và mở lại/kháng nghị. [E02, E12] | Phân biệt nghỉ chủ động với đình chỉ, ngày hiệu lực, thông báo và tồn tại trách nhiệm đơn cũ.                 |
| - [ ] **SEL06 — Thành viên shop và phân quyền chi tiết**  | P1      | Chủ shop phân việc; mời/thêm nhân viên, giới hạn quyền đơn/kho/sản phẩm/tài chính.           | **Một phần — 50%**: có owner/active-member scope; chưa granular RBAC. [E02, E03]                                                            | Vai trò rõ, thu hồi hiệu lực ngay, không cho nhân viên tự nâng quyền hoặc đọc tài chính ngoài phạm vi.        |
| - [ ] **SEL07 — Nhật ký hoạt động nhân viên**             | P1      | Cần tra cứu ai sửa giá/tồn/đơn; ghi hành động theo shop và tác nhân.                         | **Chưa đầy đủ — 0%**; audit admin một phần không thay log nhân viên. [E02]                                                                  | Log các thao tác nhạy cảm, lọc theo thời gian/nhân sự và chống sửa.                                           |
| - [ ] **SEL08 — Dashboard và báo cáo bán hàng**           | P1      | Chủ shop xem hiệu quả; số đơn theo trạng thái, hàng bán, tồn, tiền thực thu/đối soát.        | **Chưa chứng minh báo cáo server đầy đủ — 25%**: có nền dữ liệu đơn, không được coi số liệu demo là báo cáo thật. [E02, E09]                | Khoảng thời gian/múi giờ, loại đơn hủy, tách GMV với tiền thu; số liệu drill-down khớp đơn.                   |
| - [ ] **SEL09 — Xuất báo cáo, nhập hàng loạt**            | P2      | Shop nhiều SKU/đơn; nhập/xuất có mẫu, kiểm tra dữ liệu và phản hồi lỗi từng dòng.            | **Chưa có luồng hoàn chỉnh — 0%**.                                                                                                          | Quyền/quota, chống trùng SKU, preview, rollback thích hợp và không lộ dữ liệu shop khác.                      |
| - [ ] **SEL10 — Chất lượng shop và cảnh báo vi phạm**     | P2      | Sàn theo dõi tỷ lệ hủy, giao đúng hạn, review và khiếu nại; cảnh báo có bằng chứng.          | **Chưa có engine chỉ số/vi phạm — 0%**. [E02]                                                                                               | Công thức công khai phù hợp, nguồn số thật, ngưỡng, quyền khiếu nại và audit.                                 |

### 4.12. Quản lý sản phẩm của seller

| Checklist                                                       | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                           | Hiện trạng; tiến độ ước lượng                                                                    | Cần để hoàn tất                                                                                         |
| --------------------------------------------------------------- | ------- | --------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| - [ ] **PRD01 — Tạo/sửa bản nháp sản phẩm**                     | P0      | Shop nhập tên, slug, danh mục, mô tả; lưu bản nháp chưa công khai.                            | **Một phần — 50%**: backend có tạo; editor frontend còn cập nhật provider in-memory. [E06, E09]  | Nối API create/update, reload giữ dữ liệu, báo validation và scope shop.                                |
| - [ ] **PRD02 — Tạo SKU, thuộc tính và giá**                    | P0      | Sản phẩm có biến thể; tạo SKU, attributes, giá và tồn đầu hợp lệ.                             | **Có backend/test — 50% cho luồng có UI**; form chỉ tạo variant `standard` local, chưa gọi API SKU/tồn. Xem B07. [E06, E09]                        | Chống SKU trùng, giá âm, tổ hợp biến thể trùng và test chỉnh sửa khi đã có đơn.                         |
| - [ ] **PRD03 — Ảnh/video và thông số chuẩn theo danh mục**     | P1      | Shop hoàn thiện nội dung; upload và chọn thuộc tính theo danh mục.                            | **Một phần — 25%**: có cấu trúc dữ liệu, chưa pipeline media/thuộc tính chuẩn đầy đủ. [E02]      | Upload thật, thứ tự, trường bắt buộc và không cho URL không an toàn.                                    |
| - [ ] **PRD04 — Gửi duyệt và xem lý do từ chối**                | P0      | Shop muốn bán công khai; gửi trạng thái chờ, admin duyệt/từ chối có lý do.                    | **Có backend/test — 50% cho luồng có UI**; chưa có nút/handler seller gọi submit; admin moderation đã nối. Xem B07. [E06, E09]                             | Nút gửi gọi API, trạng thái/lý do thật, sửa và nộp lại theo quy tắc.                                    |
| - [ ] **PRD05 — Sửa sản phẩm đã duyệt không bỏ qua moderation** | P0      | Shop đổi nội dung quan trọng sau duyệt; tạo revision hoặc đưa về duyệt theo chính sách.       | **Chưa có revision workflow hoàn chỉnh — 25%**: kiến trúc đã nêu không cho sửa lách duyệt. [E03] | Chốt phần nào được sửa, bản đang bán/bản chờ, ảnh hưởng đơn cũ và lịch sử duyệt.                        |
| - [ ] **PRD06 — Ẩn, ngừng bán và lưu trữ**                      | P1      | Shop dừng SKU/sản phẩm; không cho mua mới nhưng giữ snapshot/đơn cũ.                          | **Một phần — 25%**: có status nền, chưa nghiệm thu luồng quản lý đủ. [E02]                       | Không xóa mất tham chiếu đơn/review; phân biệt seller ẩn và admin gỡ.                                   |
| - [ ] **PRD07 — Chất lượng nội dung và hiệu quả sản phẩm**      | P2      | Shop muốn cải thiện thông tin; kiểm tra thiếu trường, lượt xem/thêm giỏ/mua có nguồn dữ liệu. | **Chưa có nghiệp vụ đầy đủ — 0%**. [E02]                                                         | Bộ kiểm tra và telemetry thật; không lấy rating 0 của summary hoặc giá trị mẫu trong form để chấm điểm. |

### 4.13. Quản trị sàn

| Checklist                                                    | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                          | Hiện trạng; tiến độ ước lượng                                                                                        | Cần để hoàn tất                                                                                 |
| ------------------------------------------------------------ | ------- | -------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| - [ ] **ADM01 — Duyệt/từ chối hồ sơ người bán**              | P0      | Có hồ sơ chờ; admin xem và quyết định, tạo shop khi duyệt, lưu lý do khi từ chối.            | **Có backend/test — 90%**: kiểm tra sai quyền và xét duyệt lặp; chưa nghiệm thu UI đầy đủ. [E06]                     | Kiểm tra danh sách/detail và bằng chứng giấy tờ nếu áp dụng; lưu audit.                         |
| - [ ] **ADM02 — Kiểm duyệt sản phẩm**                        | P0      | Seller gửi duyệt; admin xem nội dung và phê duyệt/từ chối có lịch sử.                        | **Gần đủ cơ bản — 90%**: API/test và UI pending/moderation gọi server. [E06, E09]                                    | Nghiệm thu UI, lý do, trường hợp sản phẩm đã thay đổi và quy tắc hàng cấm.                      |
| - [ ] **ADM03 — Danh mục cha/con và thương hiệu**            | P0      | Sàn định nghĩa cấu trúc catalog; tạo/sửa/trạng thái và kiểm tra ràng buộc.                   | **Một phần — 75%**: có API, frontend đọc; test slug dài/danh mục inactive; CRUD nâng cao chưa nghiệm thu. [E06, E09] | UI lưu thật, chống vòng danh mục, xóa có tham chiếu và tác động tới sản phẩm đang bán.          |
| - [ ] **ADM04 — Bộ thuộc tính và danh sách hàng hạn chế**    | P1      | Một danh mục cần thông số bắt buộc hoặc hàng có điều kiện; cấu hình và kiểm tra trước duyệt. | **Chưa có đầy đủ — 0%**. [E02]                                                                                       | Từ điển thuộc tính/đơn vị, rule theo danh mục và lịch sử cập nhật chính sách.                   |
| - [ ] **ADM05 — Quản lý tài khoản và trạng thái**            | P0      | Phát hiện vi phạm hoặc cần hỗ trợ; tra cứu, khóa/mở theo quyền, lưu lý do.                   | **Có backend nền — 75%**: endpoint quản lý trạng thái và audit; chưa nghiệm thu mọi tác động phiên/đơn. [E02]        | Người bị khóa không tiếp tục thao tác nhạy cảm; bảo vệ admin cuối, lịch sử và quy trình mở lại. |
| - [ ] **ADM06 — Quản lý shop, đình chỉ và mở lại**           | P0      | Shop vi phạm hoặc cần kiểm soát; đổi trạng thái có audit, ngừng nhận mua mới.                | **Có backend nền — 75%**. [E02]                                                                                      | Nghiệm thu ảnh hưởng catalog/cart/checkout, không bỏ mặc đơn cũ và luồng kháng nghị.            |
| - [ ] **ADM07 — Giám sát đơn toàn sàn**                      | P1      | Sàn hỗ trợ/điều tra; tìm theo đơn, shop, khách, trạng thái và thời gian.                     | **Một phần — 25%**: có dữ liệu đơn nhưng chưa chứng minh màn hình/API giám sát hoàn chỉnh. [E02]                     | Quyền riêng, lọc/phân trang, lịch sử; không cho sửa tiền/trạng thái ngoài workflow.             |
| - [ ] **ADM08 — Dashboard toàn sàn**                         | P1      | Admin theo dõi vận hành; thống kê người dùng, shop, sản phẩm và đơn.                         | **Có dashboard cơ bản — 50%**; chưa báo cáo tài chính/analytics đầy đủ. [E02]                                        | Số liệu truy ngược được, thời gian/định nghĩa rõ, tách tổng giá trị đặt với tiền COD đã thu.    |
| - [ ] **ADM09 — Audit log và truy vết quyết định**           | P0      | Có thao tác nhạy cảm; ghi ai/lúc nào/đối tượng/lý do và cho admin có quyền tra cứu.          | **Một phần — 50%**: có audit duyệt seller/product và đổi trạng thái user/shop; chưa bao phủ mọi thao tác. [E02]      | Đặc biệt thêm giá/tồn/tài chính/quyền; bảo vệ log và dữ liệu cá nhân.                           |
| - [ ] **ADM10 — Vai trò admin và quyền hỗ trợ/tài chính**    | P1      | Nhiều nhân sự quản trị; phân quyền tối thiểu thay vì tất cả cùng toàn quyền.                 | **Một phần — 25%**: có ADMIN và mô hình quyền nền, chưa chứng minh phân quyền vận hành chi tiết. [E02]               | Nhóm quyền, tách duyệt/chi tiền, cấp quyền có audit và bảo vệ đặc quyền cao.                    |
| - [ ] **ADM11 — Cấu hình phí, COD, chính sách và tính năng** | P1      | Sàn đổi bảng phí/hạn mức/chính sách; lưu phiên bản hiệu lực và tác động đơn mới.             | **Chưa có quản trị cấu hình đầy đủ — 0%**.                                                                           | Không sửa ngầm giá của đơn cũ; phân quyền, kiểm tra, lịch sử và rollback cấu hình.              |
| - [ ] **ADM12 — Xử lý báo cáo, gian lận và khiếu nại**       | P1      | Có dấu hiệu vi phạm hoặc tranh chấp; hàng đợi xử lý, bằng chứng, quyết định và kháng nghị.   | **Chưa có workflow đầy đủ — 0%**. [E02]                                                                              | Quy tắc minh bạch, chống báo cáo giả, SLA, audit và liên kết ORD/RET/MSG.                       |

### 4.14. AI, phân tích nâng cao và MLOps — tùy chọn

Tên repository có “Agentic-Mlops” không chứng minh đã có các chức năng sau. Nhóm này là **hướng mở rộng**, không thuộc yêu cầu bắt buộc để mua bán COD.

| Checklist                                               | Ưu tiên | Khi nào dùng; hoạt động như thế nào                                                                 | Hiện trạng; tiến độ ước lượng              | Cần để hoàn tất                                                                                         |
| ------------------------------------------------------- | ------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| - [ ] **EXT01 — Trợ lý tư vấn và tra cứu đơn**          | P2      | Khách hỏi sản phẩm/chính sách/đơn của mình; trợ lý dùng dữ liệu được phép và hành động có xác nhận. | **Chưa có luồng được chứng minh — 0%**.    | Không lộ đơn người khác, không tự sửa tiền/trạng thái; fallback hỗ trợ người thật, đánh giá chất lượng. |
| - [ ] **EXT02 — Gợi ý sản phẩm bằng mô hình**           | P2      | Có đủ dữ liệu hành vi; xếp hạng hàng còn bán và đo chuyển đổi.                                      | **Chưa có pipeline được chứng minh — 0%**. | Dữ liệu hợp lệ, baseline so sánh, cold start, chống rò rỉ dữ liệu và A/B có kiểm soát.                  |
| - [ ] **EXT03 — Dự báo nhu cầu và bổ sung tồn**         | P2      | Shop lập kế hoạch nhập; dự báo theo SKU/thời gian, có khoảng bất định.                              | **Chưa có — 0%**.                          | Dữ liệu đơn hoàn/hủy đúng, backtest, không tự đặt mua hay điều chỉnh tồn thực.                          |
| - [ ] **EXT04 — Phát hiện rủi ro đơn COD**              | P2      | Đơn có dấu hiệu bất thường; chấm rủi ro để hỗ trợ kiểm tra, không tự kết tội khách.                 | **Chưa có — 0%**.                          | Tối thiểu dữ liệu, giải thích, kiểm tra thiên lệch, quyền xem xét thủ công và đo false positive.        |
| - [ ] **EXT05 — Dữ liệu phân tích và quản trị mô hình** | P2      | Huấn luyện/phát hành mô hình; có phiên bản dữ liệu, thí nghiệm, registry, theo dõi và rollback.     | **Chưa có pipeline được chứng minh — 0%**. | Chất lượng dữ liệu, phân quyền, theo dõi drift, test trước triển khai và đo tác động nghiệp vụ.         |

## 5. Thứ tự ưu tiên thực hiện

Thứ tự dưới đây thay thế ưu tiên rộng của lần đầu: **khép kín mua–bán–đánh giá–chat trước**. Không đưa xác minh email/quên–đổi mật khẩu vào các đợt này. Mỗi ô chỉ tick khi có API persistence + UI handling + regression phù hợp.

### Đợt 1 — Sửa sai tiền và điều kiện mua (làm trước)

- [x] **T01 / B01 / CRT04–COD04 — đạt phạm vi kiểm thử cục bộ:** tiền Decimal được normalize tại adapter, cộng bằng đơn vị phần trăm nguyên; test nhiều dòng, số lẻ/0/lớn và báo giá nhiều shop không nối chuỗi/NaN. Báo giá server cung cấp cả giá/tổng từng dòng để không hiển thị dòng giỏ cũ khác tổng cuối.
- [x] **T02 / B02 / COD03 — đạt API/DB SQLite:** danh mục inactive chặn thêm giỏ và checkout; kiểm thử không tạo Order/Payment, không giữ tồn/xóa giỏ; bật lại mua được.
- [x] **T03 / B03 / COD02–COD06 — đạt API + unit/hook cục bộ:** POST thành công không bị lỗi refresh giỏ đổi thành đặt thất bại; idempotency UUID theo user lưu cùng đơn và unique index, retry cùng payload trả cùng đơn; khác payload bị 409. Frontend giữ yêu cầu chưa rõ kết quả trong bộ nhớ/sessionStorage theo user và có nút kiểm tra lại kể cả giỏ rỗng/reload. Chưa nghiệm thu race PostgreSQL.
- [ ] **T04 / B04 / COD02 — đã triển khai, chưa nghiệm thu browser:** không đóng băng snapshot rỗng; có loading/error; test hook giỏ tải chậm, quote lỗi và remount pending đạt. **Còn lại:** hard reload/mở URL trực tiếp trong trình duyệt với lựa chọn đã hydrate và GET cart chậm; không thay test hook bằng tuyên bố E2E.
- [x] **T05 / B05 / CRT06–COD04 — đạt API + unit/hook cục bộ:** `POST /checkout/quote` tính tổng server; commit bắt buộc quote_token, expected_total và idempotency_key. Token HMAC ràng buộc user/địa chỉ/nội dung địa chỉ/từng SKU–giá–số lượng/shop/chính sách phí; server tính và kiểm tra lại, 409 trước mutation khi đổi giá kể cả tổng vẫn bằng nhau; UI tải quote mới và đợi click xác nhận riêng.
- [x] **T06 / SHP01–COD04 — đạt chính sách MVP cục bộ:** miễn phí giao hàng mọi shop, phí `0.00` do server trả và kiểm tra tại commit; UI hiển thị **Tổng cần trả khi nhận**; đơn mới lưu shipping policy/amount. Không tích hợp hãng vận chuyển hoặc phụ phí ngoài báo giá. Đơn cũ được migration đánh dấu `LEGACY_UNSPECIFIED`, không giả định khách đã đồng ý miễn phí.

### 5.1. Bằng chứng bổ sung cho đợt checkout — 06/11/2026

**Phạm vi:** giữ các thay đổi có sẵn, bổ sung báo giá/consent, idempotency, phí giao miễn phí rõ ràng và regression; không tick các luồng seller/review/chat chỉ vì test chung đạt.

**Thay đổi hợp đồng API (cần cập nhật đồng thời client):**
- `POST /api/v1/checkout/quote`: `{address_id, payment_method: "COD", cart_item_ids}` → quote token, subtotal/shipping/total dạng Decimal string, breakdown từng shop và từng dòng. Quote không giữ tồn hoặc xóa giỏ.
- `POST /api/v1/checkout`: bắt buộc danh sách dòng đã chọn, `expected_total`, `quote_token` và `idempotency_key` UUID. Thiếu consent/key → 422; quote không khớp → 409; không chấp nhận client tự quyết giá. COD là phương thức duy nhất.
- Retry cùng user/key/nội dung trả cùng đơn đã commit kể cả giỏ đã rỗng; dùng key cho nội dung khác → 409. Payment COD vẫn `PENDING`, không giả lập đã thu tiền.
- Migration mới: `alembic/versions/0004_checkout_safety.py`, sau `0003`. Chỉ bổ sung cột/index ở upgrade, giữ order/payment cũ; không chạy migration lên database đang vận hành trong lần này.

**Kiểm thử và giới hạn:**
- Backend: API integration SQLite; thêm test quote không mutation, retry không tạo payment/giữ tồn lần hai, cách ly user/key, thiếu/giả quote, giá tăng/giảm/0, đổi giá từng dòng nhưng tổng không đổi, multi-shop, và upgrade bảng orders có payment tham chiếu/unique key theo user.
- Frontend: unit/hook runner và static markup, không phải trình duyệt thật; test quote Decimal và từng dòng, loading, quote lỗi, xác nhận lại, POST201/GET cart500, double click, mất response/remount, pending theo user, browser storage bị chặn.
- Bộ lệnh chạy: `PYTHONPATH=ecom-backend ecom-backend/.venv/Scripts/python.exe -m pytest ecom-backend/tests -q`; `npm --prefix ecom-frontend test`; `npm --prefix ecom-frontend run typecheck`; `npm --prefix ecom-frontend run build`. **Kết quả lần cuối: backend 52 passed / 1 warning (43,66s); frontend 49 passed / 8 files; typecheck đạt và production build đạt (3,63s).** Warning backend: deprecation `httpx`/Starlette TestClient; build cảnh báo chunk JS khoảng 517,72 kB, không làm build thất bại.
- Chưa chạy E2E browser hoặc stress/race PostgreSQL; row lock/unique index là cơ chế đã triển khai, chưa phải bằng chứng concurrency production. sessionStorage có thể mất/bị chặn; khi đó không bảo đảm phục hồi pending qua reload (retry trong phiên vẫn giữ bằng ref). Không lưu auth token trong pending storage.
- Postman CLI hiện có **không hỗ trợ `postman status`** (`unknown command 'status'`); không có kết quả chạy Postman collection/live API trong đợt này, không cài/nâng cấp hay publish workspace.

### Đợt 2 — Khép kín seller mở shop → tạo hàng → được bán

- [ ] **T07 / SEL01–ADM01:** E2E tài khoản khách mới gửi hồ sơ → admin duyệt → tải lại role/shop; từ chối có lý do, reload còn hồ sơ.
- [ ] **T08 / B06 / PRD01:** form create/update gọi API, UUID đúng; validation, loading/error; reload giữ sản phẩm thật.
- [ ] **T09 / B07 / PRD01–PRD04:** danh sách riêng của seller theo shop với draft/pending/rejected/approved; bỏ phụ thuộc public feed cho quản trị.
- [ ] **T10 / B07 / PRD02–INV03:** UI tạo nhiều SKU/attributes/giá/tồn đầu; adjustment có lý do, không thấp hơn reserved; đọc lại tồn server.
- [ ] **T11 / PRD03:** lưu media qua API có sẵn theo đúng hợp đồng; phân biệt nhập URL với upload file. Không bắt làm video trước ảnh cần thiết.
- [ ] **T12 / B07 / PRD04–ADM02:** submit → admin pending → approve/reject → seller thấy kết quả → public đúng; sửa rejected và gửi lại.
- [ ] **T13 / PRD05:** chốt sửa approved: trường nào cho sửa, trường nào cần duyệt lại; không cho local editor làm giả trạng thái đã lưu.
- [ ] **T14 / B09 / SEL03–SEL05:** settings lưu tên/mô tả/tạm nghỉ thật; vacation chặn mua mới nhưng không bỏ mặc đơn cũ.

### Đợt 3 — Mua hàng, xử lý đơn và nhận hàng ổn định

- [ ] **T15 / B10–B11 / CRT02:** giỏ có loading/error/empty đúng; thêm hàng await/catch, không điều hướng thành công giả; bỏ lời “demo” ở luồng giao dịch thật.
- [ ] **T16 / B13 / CRT03:** thống nhất giỏ vượt tồn; cảnh báo rõ, server vẫn chặn oversell; test tồn thay đổi sau tải giỏ.
- [ ] **T17 / ORD01–ORD08:** browser khách đặt nhiều SKU → seller xác nhận/xử lý/gửi → khách nhận; test người ngoài và mọi trạng thái cấm/lặp.
- [ ] **T18 / COD05:** nhiều shop: mua một phần giỏ, một shop hủy, shop kia gửi; tồn/tổng/trạng thái tổng đúng; không xóa dòng chưa mua.
- [ ] **T19 / INV02–OPS04:** test PostgreSQL nhiều kết nối mua SKU cuối, hủy đua gửi, retry; số dư/reserved không âm và không xử lý hai lần.
- [ ] **T20 / COD07–SHP04:** hết hạn đơn chờ, giao thất bại/từ chối nhận/hoàn về kho; không giữ hàng/SHIPPED vô hạn.
- [ ] **T21 / COD08–COD10:** quy trình ghi nhận thu tiền mặt, bằng chứng/người xác nhận và đối soát phù hợp cách vận hành; `DELIVERED` không tự là đã thu/đối soát.

### Đợt 4 — Đánh giá và nhắn tin hoạt động cùng dữ liệu thật

- [ ] **T22 / B08 / REV01:** trang đánh giá lấy delivered order_item thật, gọi API write; không Number(UUID), không đơn demo; reload vẫn thấy review.
- [ ] **T23 / CAT09:** product detail đọc public review; rating/count từ nguồn thật; test người chưa mua/chưa nhận/người ngoài/đánh giá trùng.
- [ ] **T24 / MSG01–MSG02:** browser hai tài khoản khách/shop gửi và trả lời, reload thấy lịch sử; người ngoài không đọc/gửi được.
- [ ] **T25 / OPS01:** nâng DB từ0002 lên0003 có dữ liệu cũ; kiểm tra FKs/unique và chat sau upgrade; không thay bằng create_all.
- [ ] **T26 / MSG03:** loading/error/retry/polling không ghi đè tin mới; phân trang trước khi lượng hội thoại tăng. Read receipt/file là nâng cấp, không blocker chat text MVP.

### Đợt 5 — Vận hành cần thiết sau khi luồng chính đạt

- [ ] **T27 / RET01–RET05:** trả hàng/hoàn tiền COD thật theo chính sách; không tạo hoàn tiền cho đơn chưa thu.
- [ ] **T28 / SUP01–SUP05:** thông báo thay đổi đơn và hỗ trợ; không báo đã gửi thật khi chỉ set state.
- [ ] **T29 / ADM06–SEL06:** UI admin đổi trạng thái shop, nhân viên theo quyền/thao tác audit nếu cần nhiều người vận hành.
- [ ] **T30 / SEL08:** báo cáo server, tách giá trị đặt hàng/đã giao/đã thu/đối soát; không dùng đơn demo làm doanh thu.
- [ ] **T31 / OPS03–OPS07:** CI đúng vị trí repo, regression FE/BE/migration; backup và khôi phục thử; cấu hình triển khai và CORS đúng.

### Có thể hoãn, không chặn nghiệm thu mua bán cơ bản

- [ ] Giỏ guest + merge, yêu thích/theo dõi đồng bộ nếu cần; guest cart hiện có lỗi B12, có thể yêu cầu login thay vì ưu tiên sửa trước seller/review.
- [ ] Voucher/flash sale, điểm thưởng, chiến dịch marketing; khi làm phải tính tiền ở server.
- [ ] Upload review video/read receipt nâng cao, tích hợp hãng vận chuyển tự động, affiliate, đa ngôn ngữ.
- [ ] AI/MLOps khi phù hợp mục tiêu; không dùng để thay hoàn thiện CRUD sản phẩm/đơn/review/chat.

**Cổng nghiệm thu tối thiểu:** một người bán tạo shop và sản phẩm bằng UI → admin duyệt → khách chọn SKU/địa chỉ, thấy đúng tổng COD và đặt → seller giao → khách nhận/đánh giá → người khác xem review → khách và shop chat; mọi dữ liệu vẫn đúng sau reload và bị chặn khi truy cập chéo. Hiện chưa có bằng chứng đạt toàn cổng này. Đợt checkout đã xử lý T01–T03/T05–T06 trong phạm vi test cục bộ; T04 còn browser E2E. T08–T12 và T22–T23 không được đánh giá lại/đánh dấu hoàn tất trong đợt checkout này.

**Không nằm trong backlog:** thanh toán MoMo/VNPay, thẻ, ví, QR/chuyển khoản lúc checkout, trả góp, “thử thanh toán online lại”. Việc backend từ chối phương thức khác COD là yêu cầu đã kiểm thử, không phải tính năng thiếu.

## 6. Kịch bản nghiệm thu và cập nhật checklist

### 6.1. Kịch bản nghiệp vụ cần chạy

| Mã   | Kịch bản và kết quả mong đợi                                                                                | Bằng chứng lần khảo sát                                                                        |
| ---- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| AT01 | Đăng ký, email chuẩn hóa, trùng email/sai xác nhận bị chặn; đăng nhập sai/thiếu token bị từ chối.           | Có test API chạy đạt. Chưa chạy UI E2E.                                                        |
| AT02 | Người bán nộp hồ sơ; chỉ admin duyệt/từ chối; sản phẩm chỉ công khai sau duyệt và danh mục/shop còn hợp lệ. | Có test API chạy đạt cho các nhánh chính; không thay kiểm thử toàn bộ ngoại lệ.                |
| AT03 | Khách chọn một phần giỏ, checkout COD, chỉ các dòng đã mua bị xóa; giá lấy từ DB.                           | Có test dòng giỏ chọn và tổng tiền; cần bổ sung kiểm tra gian lận payload riêng.               |
| AT04 | Gửi phương thức không phải COD.                                                                             | Test gửi `VNPAY` bị từ chối đạt. Cần giữ kiểm tra khi đổi UI/API.                              |
| AT05 | Dùng địa chỉ/đơn/shop/hội thoại của người khác.                                                             | Có test truy cập chéo ở một số tình huống; chưa bao phủ mọi tài nguyên.                        |
| AT06 | Hai kết nối PostgreSQL cùng mua SKU còn 1; chỉ một giao dịch thành công, tồn không âm.                      | **Chưa chạy**; SQLite không xác nhận điều này.                                                 |
| AT07 | Client timeout sau khi server tạo đơn; gửi lại cùng yêu cầu không tạo đơn thứ hai.                          | **Chưa có bằng chứng idempotency; cần bổ sung**.                                               |
| AT08 | Khách/shop hủy trước giao; giải phóng giữ tồn đúng một lần. Sau giao không được hủy bằng luồng trước giao.  | Có test API chạy đạt cho hủy và giải phóng tồn; cần thêm race condition.                       |
| AT09 | Shop xác nhận, xử lý, gửi hàng; xuất tồn đúng; khách nhận; chỉ đơn đã nhận được đánh giá.                   | Luồng API thuận chạy đạt. Cần thêm test bỏ bước/lặp bước và UI E2E.                            |
| AT10 | Một đơn nhiều shop: một shop hủy, một shop giao; tổng/thu COD/tồn mỗi shop chính xác.                       | **Chưa thấy test đầy đủ**; thiết kế chia đơn không thay bằng chứng nghiệm thu.                 |
| AT11 | Giao thất bại, từ chối nhận, giao lại, trả về kho và thu phí nếu chính sách cho phép.                       | **Chưa nghiệm thu**; cần bổ sung luồng.                                                        |
| AT12 | Khách xác nhận nhận nhưng bên giao chưa nộp tiền: giao hàng hoàn tất, tài chính chưa đối soát.              | Hiện trạng tiền COD còn chờ là hợp lý; **thiếu quy trình hoàn tất thu/đối soát**.              |
| AT13 | Ghi nhận thu COD thiếu/thừa; đối soát một lần; thao tác lặp không tăng doanh thu lần hai.                   | **Chưa có bằng chứng triển khai**.                                                             |
| AT14 | Trả một phần sau nhận: chỉ số lượng hợp lệ được trả, hoàn không vượt thực thu, nhập kho sau kiểm nhận.      | **Chưa có bằng chứng triển khai**.                                                             |
| AT15 | Khách và shop trao đổi tin nhắn; người khác không đọc/gửi được; kiểm tra migration với dữ liệu cũ.          | Phần nhắn tin/quyền có test API chạy đạt; **migration mới chưa được nghiệm thu ở PostgreSQL**. |
| AT16 | Tắt danh mục/đổi giá/hết tồn sau khi thêm giỏ; không mua hàng ngừng bán, không âm thầm chốt tổng mới. | **Probe:** inactive public404 nhưng checkout201 (lỗi B02); giá25→250 tạo đơn250 chưa có reconfirm (B05); qty vượt tồn bị409, không oversell trong ca này. |
| AT17 | Sao lưu và phục hồi một DB có đơn/tin nhắn, sau đó chạy lại các truy vấn kiểm tra.                          | **Chưa chạy**.                                                                                 |
| AT18 | Trình duyệt mobile/desktop: khách mua, seller xử lý, admin duyệt; reload vẫn giữ dữ liệu đúng.              | **Chưa chạy UI E2E**.                                                                          |

### 6.2. Kịch bản bổ sung bắt buộc sau lần rà soát hai

| Mã | Tình huống / kết quả để nghiệm thu | Trạng thái hiện tại |
| --- | --- | --- |
| AT19 | Hai dòng cart trả Decimal strings → subtotal UI75 cho25+50; tổng server/UI khớp | Probe hàm hiện thất bại, B01 |
| AT20 | POST checkout201 rồi GET cart500 → vẫn mở đơn thành công, chỉ cảnh báo tải giỏ | Chưa chạy fault injection; đường lỗi tĩnh B03 |
| AT21 | Reload/direct checkout, cart GET chậm → loading rồi đủ dòng đã chọn | Chưa browser test; empty snapshot B04 |
| AT22 | Seller create/edit draft bằng UI → reload/API vẫn giữ; 403/409 không toast thành công | Handler hiện local-only, B06 |
| AT23 | Draft có SKU → submit → admin reject → sửa/nộp lại → approve → public thấy | API có, seller UI chưa khép kín, B07 |
| AT24 | Khách nhận đơn thật → chọn order_item thật viết review → reload và khách khác thấy trên detail | Trang hiện dùng demo/local, B08 |
| AT25 | Shop sửa tên/mô tả/vacation → refetch và buyer bị chặn mua mới khi nghỉ | API có, settings UI chưa lưu, B09 |
| AT26 | Cart GET lỗi khi chưa có local lines → báo lỗi/retry, không báo giỏ trống | Đường lỗi tĩnh B10 |
| AT27 | Add-to-cart timeout/409 → không báo thêm thành công, handler bắt lỗi, điều hướng có kiểm soát | Đường lỗi tĩnh B11 |
| AT28 | Hai browser customer/seller chat, reload và outsider403; DB nâng0002→0003 giữ dữ liệu | API có test; browser/upgrade PostgreSQL chưa chạy |

### 6.3. Điều kiện tick một chức năng

Một task nghiệp vụ hoàn chỉnh nên có:

- [ ] Yêu cầu, tác nhân, điều kiện trước và điều kiện sau được thống nhất.
- [ ] Dữ liệu/model và migration phù hợp DB thật.
- [ ] Backend kiểm tra quyền, dữ liệu, tiền và chuyển trạng thái.
- [ ] Giao diện gọi dữ liệu thật, có loading/error/empty state; không chỉ dùng mock hoặc local state.
- [ ] Test luồng đúng, sai quyền, dữ liệu sai, lặp thao tác và lỗi giữa chừng.
- [ ] Đã chạy test phù hợp; chức năng phụ thuộc khóa DB phải có test PostgreSQL.
- [ ] Chạy xuyên suốt UI–API–DB đối với mục có giao diện.
- [ ] Có log/audit và phương án xử lý khi thất bại đối với nghiệp vụ nhạy cảm.
- [ ] Ghi rõ bằng chứng, ngày và người xác nhận trước khi chuyển 100%.

Mẫu cập nhật khi triển khai tiếp:

```text
Mã chức năng:
Phạm vi đã chốt:
Trạng thái cũ -> trạng thái mới:
Tiến độ ước lượng cũ -> mới:
File/PR/commit bằng chứng:
Lệnh kiểm tra và kết quả thực tế:
Đã kiểm tra UI / PostgreSQL / tích hợp thật chưa:
Điều còn thiếu và người chịu trách nhiệm:
Ngày xác nhận:
```

## 7. Bằng chứng mã nguồn và giới hạn đánh giá

### 7.1. Danh mục bằng chứng

Đường dẫn được tính từ gốc repository. Các mốc dòng chỉ đúng tại thời điểm khảo sát và có thể đổi khi sửa code.

| Mã  | Nguồn                                                                                                                                                                                                                                                                                 | Giá trị chứng minh / giới hạn                                                                                                                                               |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| E01 | [`ecom-backend/tests/test_auth.py`](ecom-backend/tests/test_auth.py), dòng 1–73                                                                                                                                                                                                       | Test chuẩn hóa email, đăng ký, trùng email, xác nhận mật khẩu, đăng nhập, `me` và dữ liệu sai.                                                                              |
| E02 | [`ecom-backend/README.md`](ecom-backend/README.md), dòng 30–78; đối chiếu service/router thực tế                                                                                                                                                                                      | Phạm vi backend nền và backlog. README có thể chậm hơn thay đổi chưa commit; không dùng riêng tài liệu này để phủ nhận chức năng mới.                                       |
| E03 | [`ecom-backend/docs/architecture.md`](ecom-backend/docs/architecture.md), dòng 5–15 và 28–34                                                                                                                                                                                          | Ranh giới module, giữ tồn, COD pending và các khoảng trống production được ghi nhận.                                                                                        |
| E06 | [`ecom-backend/tests/test_marketplace_flow.py`](ecom-backend/tests/test_marketplace_flow.py), dòng 50–267, 270–335, 385–450; [`tests/conftest.py`](ecom-backend/tests/conftest.py); [`test_seller_application_migration.py`](ecom-backend/tests/test_seller_application_migration.py) | Test lifecycle marketplace, tin nhắn, checkout COD, chọn dòng giỏ, tồn kho, phân quyền, danh mục và migration `0002`. Fixture SQLite không xác nhận concurrency PostgreSQL. |
| E07 | [`docker-compose.yml`](docker-compose.yml), dòng 1–47                                                                                                                                                                                                                                 | DB có volume/healthcheck; API/migrate đang comment. Không chứng minh đã triển khai toàn ứng dụng.                                                                           |
| E08 | [`ecom-backend/.github/workflows/tests.yml`](ecom-backend/.github/workflows/tests.yml)                                                                                                                                                                                                | Có cấu hình test/migration SQLite, nhưng nằm trong thư mục backend; không mặc định GitHub Actions của repo gốc đã khám phá/chạy workflow này.                               |

| E09 | [`ecom-frontend/src/features/checkout/hooks/useCheckout.ts`](ecom-frontend/src/features/checkout/hooks/useCheckout.ts), dòng 20–57; [`app/providers/ShopProvider.tsx`](ecom-frontend/src/app/providers/ShopProvider.tsx); [`pages/customer/OrdersPages.tsx`](ecom-frontend/src/pages/customer/OrdersPages.tsx), dòng 47–129; [`pages/ProductDetailPage.tsx`](ecom-frontend/src/pages/ProductDetailPage.tsx), dòng 12–46; [`app/providers/MarketplaceProvider.tsx`](ecom-frontend/src/app/providers/MarketplaceProvider.tsx), dòng 107–177 | **Worktree hiện tại:** checkout gọi API thật, dùng địa chỉ server và cart IDs; giỏ đăng nhập gọi API, guest local; đơn khách gọi hooks/service thật; detail đọc dữ liệu chi tiết và tồn SKU thật. Provider dùng `loadAllListingProducts`, nhưng một số tương tác phụ vẫn local state. Không dùng sự tồn tại của `placeDemoOrder` để kết luận checkout hiện tại là demo. |
| E10 | [`ecom-frontend/src/pages/customer/CustomerExtrasPages.tsx`](ecom-frontend/src/pages/customer/CustomerExtrasPages.tsx), dòng 251–326; [`pages/seller/SellerOperationsPages.tsx`](ecom-frontend/src/pages/seller/SellerOperationsPages.tsx), dòng 18–119; [`lib/api/services/sellerService.ts`](ecom-frontend/src/lib/api/services/sellerService.ts), dòng 82–131; backend sellers/orders và migration [`0003_shop_messaging.py`](ecom-backend/alembic/versions/0003_shop_messaging.py) | Seller tải đơn thật, advance/cancel API; customer chat tải/tạo/gửi API và polling 3 giây. Seller returns/vouchers và customer follows/vouchers/notices còn local/provider. Test có nhắn tin nhưng dùng metadata tạo bảng, không thay nghiệm thu migration `0003`. |
| E11 | [`ecom-frontend/src/pages/seller/SellerProductsPages.tsx`](ecom-frontend/src/pages/seller/SellerProductsPages.tsx), dòng 141–191; [`pages/admin/AdminCatalogPages.tsx`](ecom-frontend/src/pages/admin/AdminCatalogPages.tsx) | Form seller tạo/sửa sản phẩm gọi `m.setProducts`, không lưu server trong handler đã đọc; UI admin pending/moderation có gọi API. Hai phạm vi này không được đánh đồng. |
| E12 | [`ecom-backend/app/modules/orders/service.py`](ecom-backend/app/modules/orders/service.py), dòng 45–129, 227–308 | Checkout COD, khóa giỏ/tồn, chia đơn, snapshot và payment pending; seller gửi/hủy, khách hủy/nhận; không có chuyển payment thành đã thu ở `customer_received`. Khách chỉ hủy PENDING/CONFIRMED; seller có thể hủy thêm PROCESSING. Shop inactive bị chặn advance, cần chính sách riêng cho đơn cũ. |

Các kết luận frontend quan trọng đã đối chiếu lại với **đường dẫn worktree gốc**, không lấy trạng thái từ bản checkout tách biệt. Những trường hợp chưa đọc đủ đường đi được ghi là chưa nghiệm thu/chưa chứng minh, không coi là hoàn thành.

### 7.2. Lệnh và kết quả kiểm tra thực sự

Chạy từ gốc repo bằng PowerShell, dùng môi trường Python sẵn có:

```powershell
$env:PYTHONPATH = "$PWD/ecom-backend"
& "./ecom-backend/.venv/Scripts/python.exe" -m pytest ecom-backend/tests -q
```

Kết quả:

```text
13 passed, 1 warning in 8.18s
StarletteDeprecationWarning:
Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

Frontend đã chạy từ gốc repo:

```powershell
npm --prefix ecom-frontend test
npm --prefix ecom-frontend run build
```

```text
Test Files  4 passed (4)
Tests       16 passed (16)
tsc -b && vite build: exit 0
Vite 6.4.5: 1690 modules transformed, built in 21.51s
```

Các probe bổ sung (ngoài repo) chạy local bằng fixture API và chính hàm tính frontend:

```text
inactive_category: public_status=404, checkout_status=201, total_amount='25.00'
changed_price: displayed_cart_total_before='25.00', checkout_status=201, created_total_after='250.00'
excess_cart_quantity: update_status=200, cart_quantity=100, available=1, checkout_status=409
checkoutTotals(['25.00','50.00']): subtotal='025.0050.00', Number(subtotal)=NaN, expected=75
```

Probe API dùng helper test hiện có, mỗi trường hợp một DB SQLite in-memory mới; thay category/giá/tồn chỉ trên fixture riêng. Probe totals transpile và gọi hàm từ source, không sửa source. Chưa thêm các probe thành test regression bền vững trong repo; T01/T02/T05/T16 yêu cầu bổ sung.

Không sửa dependency trong tác vụ viết tài liệu này. Các test tạo DB SQLite trong bộ nhớ, không chỉnh sửa dữ liệu PostgreSQL đang sử dụng. Không chạy gửi email/SMS, thanh toán, vận chuyển hoặc dữ liệu thật đến dịch vụ ngoài.

### 7.3. Giới hạn cần giữ khi đọc tiến độ

- GitNexus được gắn đúng repo `E-Commerce-Agentic-Mlops`, index lúc `2026-11-05T15:33:50Z`, commit index trùng HEAD `3ee6af8`. Tuy nhiên index không đủ để xác nhận thay đổi chưa commit: đã đọc mã nguồn worktree hiện tại, đặc biệt đơn hàng và tin nhắn.
- Truy vấn concept của GitNexus gặp lỗi nạp extension FTS trên Windows và trả kết quả rỗng; kết quả đó **không được dùng làm bằng chứng “không có chức năng”**. Dùng context/nguồn trực tiếp để đối chiếu.
- Đã yêu cầu impact trước tạo tài liệu mới: file chưa tồn tại trong graph nên công cụ trả `UNKNOWN`/không tìm thấy target. Đã kiểm tra không có file hay tham chiếu cùng tên; không suy diễn UNKNOWN là rủi ro thấp. Tác vụ chỉ thêm tài liệu, không sửa hàm/class/API.
- Chưa kiểm tra môi trường triển khai, dữ liệu DB đang chạy, tài khoản người dùng thật hoặc dịch vụ ngoài. Không khẳng định hệ thống sẵn sàng production từ kết quả test cục bộ.
- Đã chạy lại **16 test frontend và build/typecheck thành công**; vẫn **chưa nghiệm thu trình duyệt**. Lỗi Decimal cho thấy typecheck đạt không xác nhận response JSON khớp kiểu khai báo.
- Tài liệu Pydantic v2 xác nhận Decimal serialize JSON dạng string; tài liệu React xác nhận initial state chỉ dùng ở render đầu. Đã đối chiếu Context7: [Pydantic standard types](https://docs.pydantic.dev/latest/api/standard_library_types/#decimals), [React useState](https://react.dev/reference/react/useState). Kết luận lỗi vẫn dựa trên source/probe của repo, không chỉ tài liệu thư viện.
- `postman status` đã được thử theo hướng dẫn plugin nhưng CLI hiện có báo `unknown command 'status'`; không dùng Postman để xác nhận API và không tạo/publish workspace. Kết quả 13 test nêu trên là từ pytest, không phải Postman.
- Mọi tiến độ là ảnh chụp tại ngày đánh giá. Khi code đổi, cần cập nhật từng dòng cùng bằng chứng, không giữ phần trăm cũ như một cam kết.

---

**Phạm vi bàn giao:** một file Markdown checklist; không sửa nghiệp vụ, database khởi tạo, migration hoặc các thay đổi đang có của người dùng; không commit và không công bố tài liệu lên dịch vụ bên ngoài.

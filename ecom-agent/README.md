# E-Commerce Assistant — Customer & Seller Workflow

> **Trạng thái hiện tại:** service FastAPI chạy độc lập, dùng LLM tương thích OpenAI và các tool tra cứu chỉ đọc cho customer/seller. Catalog, tài khoản và hội thoại được truy cập qua backend; lịch sử chat không lưu trong SQLite cục bộ. Phần **Định hướng kiến trúc — Hybrid Assistant** bên dưới là thiết kế mở rộng; Text-to-SQL và query boundary chưa được triển khai.
>
> Các hướng dẫn bên dưới mô tả code/config hiện có; chúng chưa phải xác nhận kiểm thử runtime hay bảo đảm các dịch vụ phụ thuộc đang chạy.

## Định hướng kiến trúc — Hybrid Assistant

> Phần này là thiết kế mục tiêu được giữ lại để tham khảo; chỉ các mục được nêu rõ là hiện tại ở phần “Hiện trạng đã triển khai” mô tả chức năng đang có.

### 1. Quyết định và phạm vi

Thiết kế mục tiêu giữ service `ecom-agent` và vòng tool-calling hiện có. Một agent hiểu câu hỏi, sử dụng ngữ cảnh, chọn nguồn dữ liệu và diễn giải kết quả. Code thực thi chịu trách nhiệm validation, phân quyền và giới hạn tài nguyên. Chưa cần multi-agent, framework điều phối mới hoặc vector database.

| Loại câu hỏi | Nguồn thực thi được chọn | Ví dụ |
| --- | --- | --- |
| Dữ liệu công khai, truy vấn linh hoạt | **Định hướng:** Text-to-SQL có kiểm soát trên các view dành cho assistant (chưa triển khai) | Shop nào bán điện thoại dưới 5 triệu? Shop nào bán cả điện thoại và tai nghe? |
| Tra cứu chi tiết và tìm kiếm phổ biến | **Hiện tại:** API/tool catalog được đăng ký trong service | Xem biến thể của máy này; tìm Samsung còn hàng |
| Dữ liệu cá nhân | **Hiện tại:** một số tool đọc qua API nghiệp vụ với danh tính đã xác thực | Giỏ của tôi có gì? Đơn gần nhất đang ở trạng thái nào? |
| Gợi ý cá nhân hóa | **Hiện tại:** tool recommendation gọi qua backend; backend áp dụng eligibility/fallback | Gợi ý sản phẩm theo lịch sử mua của tôi |
| Chính sách và hướng dẫn | **Hiện tại:** policy tool tra cứu nội dung đóng gói trong service | Cách hủy đơn; điều kiện đổi trả |
| Hành động thay đổi dữ liệu | Chưa cung cấp trong registry hiện tại | Thêm vào giỏ, đặt hàng, hủy đơn |
| Thiếu dữ liệu hoặc ngoài khả năng | Hỏi làm rõ hoặc nêu giới hạn | Shop gần tôi đang mở cửa; giá rẻ nhất toàn thị trường |

**Định hướng thiết kế:** không tạo một tool cho từng cách hỏi, nhưng cũng không cấp quyền SQL tự do. Nếu được triển khai, SQL do model đề xuất chỉ được đọc dữ liệu công khai qua ranh giới kiểm soát; đơn hàng, tài khoản, địa chỉ, thanh toán, tin nhắn riêng và seller analytics không thuộc phạm vi đó.

Nếu được triển khai, Text-to-SQL sẽ bổ sung tính linh hoạt, không thay thế `search_products` hoặc mọi API đang hoạt động. Tác vụ phổ biến tiếp tục dùng API; câu hỏi kết hợp hoặc tổng hợp công khai có thể dùng SQL giới hạn. Không chạy hai đường rồi chọn kết quả thuận tiện nhất.

### 2. Hiện trạng đã triển khai và phần còn là thiết kế

Các nhận định dưới đây dựa trên mã nguồn/config đã đối chiếu, không phải kiểm thử runtime:

- `ChatService` chọn tool registry theo chế độ `customer` hoặc `seller`; request mặc định là `customer`: [chat_service.py](app/application/chat_service.py), [chat.py](app/domain/chat.py).
- **Customer tools:** đăng ký các tool tìm/duyệt sản phẩm, chi tiết, so sánh, đánh giá công khai, tìm shop, metadata danh mục/brand, recommendation; đọc giỏ, đơn hàng, địa chỉ, checkout quote, wishlist, shop đang theo dõi và chính sách. Các thao tác tài khoản gọi backend bằng bearer token.
- **Seller tools:** đăng ký tool đọc shop và hồ sơ seller của người dùng hiện tại, analytics, sản phẩm/chi tiết, tồn kho thấp, đơn shop đã loại thông tin liên hệ nhạy cảm, hội thoại, đánh giá, catalog metadata và chính sách. Các tool seller là tra cứu; chúng không tự sửa sản phẩm, tồn kho hay trạng thái đơn.
- **Chat mode thực tế:** backend/frontend phải gửi `mode: "seller"` để `ChatService` chọn seller registry; mặc định `customer`. Các tools được đăng ký không đồng nghĩa mọi công cụ luôn được model chọn hoặc lời gọi sẽ thành công.
- Registry và schema của các tool được định nghĩa trong [catalog.py](app/application/tools/catalog.py), [customer.py](app/application/tools/customer.py) và [seller.py](app/application/tools/seller.py). Việc tool được đăng ký không bảo đảm gọi thành công nếu backend/LLM chưa cấu hình hoặc dữ liệu/API phụ thuộc không khả dụng.
- Hội thoại và telemetry liên quan được đọc/ghi qua backend API bằng [BackendConversationStore](app/infrastructure/conversation_store.py); agent không dùng SQLite cục bộ. Yêu cầu hội thoại dùng bearer token người dùng và `X-Agent-API-Key`; các yêu cầu list/detail/delete dùng bearer token, backend enforce quyền owner.
- Backend đã có API chi tiết sản phẩm, giỏ hàng, đơn hàng và recommendation; agent chỉ dùng các API được bọc bởi catalog client/tools hiện tại, không phải mọi API backend.
- Text-to-SQL, assistant views, validator/executor SQL và query boundary trong các mục dưới đây **chưa được triển khai**; đây là đề xuất thiết kế.

### 3. Luồng xử lý và ranh giới trách nhiệm

```text
Luồng hiện tại
Frontend -> ecom-agent: bearer token + chat request (customer/seller)
                         |
                         v
        xác thực JWT -> chọn tool registry theo mode
                         |
             +-----------+------------+
             |                        |
             v                        v
       LLM tool calling       tool gọi backend/policy client
             |                        |
             +------> kết quả <--------+
                         |
                         v
        trả lời + lưu hội thoại qua backend API

Định hướng chưa triển khai
Agent -> query boundary -> SQL validator/DB role -> public assistant views
```

- **Định hướng chưa triển khai:** Agent chỉ nên thấy schema công khai được phép; backend sẽ sở hữu assistant views, query boundary, SQL validator/executor; database sẽ dùng role giới hạn riêng. Agent hiện không có kết nối trực tiếp tới DB commerce và chưa có Text-to-SQL.
- **Frontend hiện tại:** gọi chat qua API agent và hiển thị phản hồi; các thẻ shop/product đề xuất cho kết quả SQL là thiết kế mở rộng, không phải cam kết về toàn bộ UI hiện có.
- **Lưu hội thoại hiện tại:** backend sở hữu dữ liệu hội thoại trong PostgreSQL; agent truy cập qua API có xác thực, không dùng database cục bộ.

### 4. Lớp dữ liệu công khai có ý nghĩa nghiệp vụ

Tên view sau là **đề xuất**, chưa tồn tại và không phải DDL cuối cùng:

| View | Mức dữ liệu và quy tắc |
| --- | --- |
| `assistant_public_shops` | Một dòng/shop active, thông tin công khai và `is_on_vacation`; không chứa owner ID, thông tin riêng hay thanh toán |
| `assistant_public_products` | Một dòng/sản phẩm hợp lệ để chào bán; liên kết shop/danh mục/thương hiệu; sản phẩm approved, danh mục active, shop active và không nghỉ bán, có biến thể active |
| `assistant_public_variants` | Một dòng/biến thể active của sản phẩm hợp lệ; giá, thuộc tính và tồn khả dụng = tồn trên kệ trừ lượng giữ chỗ |
| `assistant_product_metrics` | Một dòng/sản phẩm công khai; đánh giá visible và lượng bán từ đơn DELIVERED, tổng hợp trước để tránh nhân dòng khi join |

View và API phải dùng cùng định nghĩa, được kiểm thử đối chiếu để không lệch luật nghiệp vụ. Không chỉ lặp điều kiện trong prompt rồi coi đó là bảo đảm. Giữ Decimal cho tiền; không gọi giá trị hàng đã giao là lợi nhuận hoặc tiền thực thu.

Cung cấp cho model tên view/cột, kiểu, quan hệ, mức dữ liệu mỗi dòng, định nghĩa chỉ số và ánh xạ danh mục/thuộc tính có thật. Không đưa toàn schema gốc hoặc toàn catalog vào prompt. Model không được tự nghĩ ra category ID. Trường thiếu nghĩa là chưa có thông tin, không phải không có tính năng.

**Ví dụ “cửa hàng bán điện thoại đang hoạt động”:** xác định danh mục điện thoại từ dữ liệu thật, tìm shop active có sản phẩm hợp lệ thuộc danh mục đó, mặc định không nghỉ bán đối với yêu cầu đang nhận bán hàng; chỉ buộc còn hàng khi người dùng yêu cầu. Đếm shop riêng biệt và phân trang ở mức shop, không gom một trang sản phẩm thành danh sách shop. Công bố điều kiện áp dụng. Nếu chỉ hỏi trạng thái tài khoản shop active, dùng view shop, không đồng nhất với đang nhận bán hàng. Quy tắc bao gồm danh mục con cần được định nghĩa rõ.

`active`, không nghỉ bán và mở cửa lúc này là ba khái niệm khác nhau. Schema shop hiện chưa có giờ mở cửa hoặc tọa độ; không suy ra cửa hàng gần người dùng hay đang mở cửa. “Nhiều điện thoại nhất” phải hỏi rõ số mẫu, số biến thể, lượng tồn hay lượng đã bán nếu ngữ cảnh chưa xác định.

### 5. Rào chắn bắt buộc cho Text-to-SQL

1. Model đề xuất truy vấn đọc và giá trị tham số; backend coi toàn bộ đề xuất là đầu vào không tin cậy. Dùng bind parameters cho giá trị; identifiers phải thuộc allowlist, không thể thay bằng bind parameters.
2. Parse SQL thành AST và kiểm tra toàn bộ cây: chỉ một truy vấn đọc thuộc tập cú pháp cho phép, view/cột/hàm/operator được duyệt; kiểm tra cả CTE và subquery. Không chỉ dùng tiền tố `SELECT` hoặc regex. Từ chối cấu trúc không hiểu, DML/DDL, ghi trong CTE, bảng gốc/system catalog, file/network, hàm gây side effect và nhiều statement.
3. DB role chỉ có quyền cần thiết trên các view công khai; không có quyền ghi, tạo object hoặc truy cập bảng nền/schema khác. Migration phải kiểm tra quyền mặc định, quyền kế thừa, quyền hàm và semantics của view trên phiên bản DB thực tế. Một view tự thân không bảo đảm cách ly dữ liệu.
4. Transaction chỉ đọc; đặt timeout truy vấn/lock, giới hạn kết nối đồng thời, số dòng và byte kết quả. `LIMIT` không bảo đảm truy vấn rẻ: tổng hợp/join vẫn có thể quét nhiều dữ liệu. Giới hạn độ phức tạp, đo tải trước khi mở rộng; chỉ cân nhắc replica khi có nhu cầu đo được.
5. Chỉ trả cột cho phép, metadata phân trang/tổng số đã tính đúng và thời điểm đọc. Không gửi lỗi DB thô, credentials hoặc dữ liệu nội bộ vào model. Sửa truy vấn lỗi với số lần giới hạn, không tự bỏ điều kiện để có kết quả.
6. Chặn truy vấn ngoài phạm vi dù người dùng hoặc nội dung sản phẩm yêu cầu. Nội dung truy xuất là dữ liệu, không phải chỉ dẫn. Rate limit theo người dùng, giới hạn số vòng tool và thời gian toàn lượt chat.
7. Chưa bật SQL cho khách hàng đến khi kiểm thử quyền và truy vấn đối kháng đạt yêu cầu. Khi validator từ chối hoặc dịch vụ lỗi, báo đúng trạng thái; không chạy lại bằng tài khoản quyền rộng hoặc trả dữ liệu giả.

### 6. API riêng, chính sách và hành động

- **Hiện tại:** các customer tools tra cứu giỏ/đơn/địa chỉ/checkout quote/wishlist/followed shops và seller tools gọi backend theo danh tính của bearer token đã xác thực. Không cho model tự chọn danh tính người dùng; quyền truy cập đối tượng phải do backend kiểm tra.
- Phí giao hàng và tổng thanh toán lấy từ checkout quote, không để model tự ước tính thành số tiền cam kết. Trạng thái đơn không chứng minh có định vị vận chuyển hoặc ngày giao dự kiến.
- Policy tools hiện tra cứu nội dung chính sách được đóng gói trong service; chúng chưa phải kho FAQ có version/ngày hiệu lực hoặc retrieval có nguồn như mục tiêu thiết kế.
- Tool registry hiện tại chỉ cung cấp thao tác tra cứu; không tự đặt hàng, thanh toán, hủy đơn, sửa sản phẩm, tồn kho hay trạng thái đơn. Nếu bổ sung hành động ghi sau này, phải qua service nghiệp vụ và xác nhận gắn với đối tượng/tham số cụ thể.
- Seller analytics hiện có tool đọc số liệu theo shop được backend cho phép; không dùng SQL công khai. Quyền và định nghĩa chỉ số vẫn cần được kiểm thử theo backend/API thực tế.

### 7. Ngữ cảnh, kết quả và xử lý thiếu thông tin

Mở rộng state theo tác vụ: bộ lọc sản phẩm/cửa hàng riêng, ID và thứ tự kết quả gần nhất theo loại, đối tượng đang chọn và câu hỏi chờ trả lời. Không lưu SQL như nguồn sự thật hoặc dùng kết quả cũ thay giá/tồn kho mới. “Shop thứ hai” phải trỏ đúng danh sách shop đang nhắc tới; chuyển chủ đề không mang theo bộ lọc không liên quan.

Giữ tương thích trường response hiện có; bổ sung shop cards và dữ liệu có kiểu khác khi triển khai. Kết quả tool cần trạng thái, nguồn, thời điểm, điều kiện áp dụng và phân trang. SQL thô và chi tiết DB không xuất hiện trong response khách hàng. Kết quả tổng hợp dùng cấu trúc bảng được kiểm soát, không ép mọi truy vấn thành product cards.

| Tình huống | Phản hồi bắt buộc |
| --- | --- |
| Truy vấn thành công, không có kết quả | Nêu điều kiện; đề nghị nới nhưng chờ người dùng đồng ý |
| Dịch vụ lỗi/timeout | Nói chưa kiểm tra được, không kết luận dữ liệu không tồn tại |
| Chưa hỗ trợ/không có dữ liệu | Nêu giới hạn và hướng tiếp theo; không bịa |
| Tham chiếu hoặc chỉ số mơ hồ | Hỏi ngắn để làm rõ; không tự chọn đối tượng/nghĩa |
| Không đủ quyền | Chặn, không tiết lộ dữ liệu đối tượng bị cấm |
| Thiếu một phần dữ liệu | Trả phần có căn cứ và chỉ rõ phần chưa có thông tin |

### 8. Thứ tự triển khai và tiêu chí nghiệm thu

| Giai đoạn | Công việc | Điều kiện đạt |
| --- | --- | --- |
| 1 — Nền dữ liệu an toàn | View/metrics, role DB, query boundary, validator, executor và bộ câu hỏi chuẩn; giữ tìm sản phẩm hiện tại | Chặn quyền bảng nền, truy vấn lỗi dừng có kiểm soát, kết quả khớp truy vấn chuẩn trên dữ liệu kiểm thử |
| 2 — Customer xuyên suốt | Nối truy vấn công khai với agent, chi tiết catalog, ngữ cảnh nhiều loại, shop cards và phân trang | Tìm điện thoại → tìm shop bán → xem shop thứ hai → tìm sản phẩm shop đó, không mất điều kiện hoặc sai tham chiếu |
| 3 — Mở rộng chỉ đọc | Đơn/giỏ/báo giá/recommendation theo quyền, đánh giá công khai và nguồn chính sách | Không truy cập chéo tài khoản; chi phí từ quote; câu trả lời có nguồn và nêu dữ liệu thiếu |
| 4 — Sau MVP | Hành động có xác nhận hoặc seller analytics nếu có nhu cầu | Kiểm thử quyền, xác nhận, giao dịch và chống lặp trước khi mở tính năng |

Không chốt thời hạn mới bằng lịch 4 tuần của tài liệu lịch sử. Nếu Text-to-SQL chưa đạt an toàn hoặc độ đúng, không bật cho khách hàng; giữ API/tool có kiểm soát và nêu phạm vi hỗ trợ.

Bộ kiểm thử gồm: shop theo tên và mặt hàng; shop nghỉ bán; sản phẩm chưa duyệt; cùng biến thể thỏa giá/thuộc tính/tồn; đếm không nhân dòng; danh mục con; phân trang shop; “cái thứ hai”; chuyển chủ đề; câu hỏi mơ hồ; kết quả rỗng; API/DB timeout; SQL ngoài allowlist và prompt injection; truy cập chéo hội thoại/đơn; thiếu nguồn chính sách. Kiểm thử trực tiếp quyền DB, không chỉ mock validator.

Đo riêng chọn nguồn/tool, kết quả SQL so với truy vấn chuẩn, tuân thủ điều kiện, căn cứ câu trả lời, quyền truy cập, độ trễ và chi phí. Unit/integration dùng LLM mock không thay thế evaluation với model/gateway thật. Code mới cần coverage tối thiểu 80% theo quy định dự án; không công bố kết quả khi chưa đo. Chạy hồi quy khi đổi schema/view, prompt hoặc model.

### 9. Phân biệt với đề xuất/lịch sử

Các phần thiết kế mục tiêu và proposal phía dưới chỉ có giá trị tham khảo; chúng không mô tả trạng thái đã triển khai. Nếu nội dung lịch sử mâu thuẫn với code/config hiện tại, ưu tiên phần **Hiện trạng đã triển khai** và source code:

- Phần proposal cũ cấm SQL, chuyển orchestration vào backend hoặc yêu cầu tạo một cấu trúc Clean Architecture đầy đủ chỉ là lịch sử; không dùng chúng để suy ra chức năng hiện tại.
- Thiết kế Hybrid Assistant mô tả khả năng Text-to-SQL đọc công khai trong tương lai; SQL tùy ý, shell, Python và URL tùy ý vẫn không được cung cấp cho model.
- Service hiện giữ vòng LLM/tool-calling; backend API sở hữu lưu hội thoại và dữ liệu commerce. Customer/seller tool hiện hữu được liệt kê ở phần trên; các tính năng trong roadmap không phải cam kết đã chạy.

## Chạy service chat hiện tại

> `ecom-agent` hiện chưa được bật trong Docker Compose của repository. Chạy local theo hướng dẫn dưới đây; muốn chạy bằng Compose cần bỏ comment/cấu hình service `agent` trong `docker-compose.yml` trước.

### Docker Compose (chỉ sau khi bật service agent)

Từ repository root, tạo file cấu hình agent và đặt endpoint tương thích OpenAI, model và API key. `JWT_SECRET` được lấy từ root `.env` dùng chung với commerce API; không chép secret này vào file env của agent.

```bash
cp ecom-agent/.env.agent.example ecom-agent/.env.agent
```

Set at least `OPENAI_API_BASE`, `OPENAI_API_KEY`, and `OPENAI_MODEL` in `ecom-agent/.env.agent`. When the LLM gateway runs on the host, use `http://host.docker.internal:<port>/v1` for `OPENAI_API_BASE`; `localhost` inside the agent container refers to the container itself. Set the same strong `JWT_SECRET` in the root `.env` that the commerce API uses.

Sau khi bật service agent trong Compose, khởi chạy từ repository root:

```bash
docker compose up --build agent
```

Backend mặc định được publish tại `http://localhost:8000`, agent tại `http://localhost:8002`. Compose hiện chạy frontend riêng trong container nếu bật toàn stack; Vite dev proxy `/agent` mặc định nhắm `localhost:8002`. Compose root thực hiện migration backend qua service migration trước khi chạy backend.

### Chạy agent trực tiếp

Từ thư mục `ecom-agent/`, tạo môi trường và cài dependencies:

```bash
python -m venv .venv
# Kích hoạt .venv theo shell đang dùng
pip install -e ".[dev]"
```

Tạo `.env.agent` từ `.env.agent.example`, rồi điền cấu hình (hoặc truyền environment variables):

```dotenv
OPENAI_API_BASE=
OPENAI_API_KEY=your-openai-compatible-api-key
OPENAI_MODEL=your-model-name
BACKEND_API_URL=http://localhost:8000/api/v1
JWT_SECRET=the-same-secret-used-by-ecom-backend
AGENT_API_KEY=the-same-internal-agent-api-key-used-by-ecom-backend
# EVAL_JUDGE_API_BASE=  # optional, evaluation only
# EVAL_JUDGE_API_KEY=
# EVAL_JUDGE_MODEL=
```

Chạy với `uvicorn app.main:app --host 0.0.0.0 --port 8002`. Health check là `GET /health`; endpoint chat `POST /api/v1/chat/messages` yêu cầu `Authorization: Bearer <backend access token>`. Request có thể chọn `mode` là `customer` (mặc định) hoặc `seller`; ví dụ:

```json
{"message":"Tìm điện thoại dưới 5 triệu","conversation_id":null,"mode":"customer"}
```

Response includes `conversation_id`, `answer` and product results where relevant; send the returned conversation ID on subsequent messages. Invalid or foreign conversation IDs are rejected. Service endpoints validate JWT signature/type/expiry; account status and per-object permissions are also enforced by backend API calls where applicable. Customer and seller conversation history is stored by `ecom-backend` (PostgreSQL) and accessed through its API; the agent has no local conversation database. Configure the same `AGENT_API_KEY` in both services. Keep `.env.agent` private and never commit secrets.

Run tests with `pytest` and lint with `ruff check app tests` from `ecom-agent/`. The deterministic tests do not call external LLM/backend services. Optional LLM-as-a-judge evaluation settings are only needed when running the evaluation runner with `--judge`.

Keep `.env.agent` private and out of version control. Compose's agent service is currently commented out, so creating this file alone does not start the service.

---

**Historical design proposal — retained for reference:**

**Original status:** design proposal, not a claim that the customer and seller workflows below are implemented. This proposal is historical and does not override the implemented-scope notes above.

---

# Historical design proposal — E-Commerce Assistant — Customer & Seller Workflow

> **Tài liệu lịch sử:** giữ nguyên để tham khảo. Các đề xuất cấm mọi SQL, chuyển agent vào backend, cấu trúc module assistant và kế hoạch 4 tuần bên dưới không còn là phương án triển khai hiện hành. Xem phần kiến trúc chốt phía trên.

**Status:** The sections below retain the original design proposal and include out-of-scope/future work; they do not describe implemented functionality unless stated above.

---

> **Trạng thái:** Thiết kế đề xuất, không phải xác nhận chức năng đã triển khai.
> **Mục tiêu:** Chatbot phục vụ khóa luận trong 4 tuần, ưu tiên mua sắm hội thoại cho customer; seller analytics là phạm vi bổ sung có giới hạn.
> **Giới hạn MVP:** Chỉ đọc dữ liệu và tư vấn, không tự đặt hàng, thanh toán, hủy đơn, sửa sản phẩm hoặc thay đổi giá.

## 1. Mục tiêu và phạm vi

Xây dựng một nền tảng chatbot dùng chung với hai chế độ và hai bộ công cụ:

- **Customer:** Tìm sản phẩm bằng ngôn ngữ tự nhiên, hỏi chi tiết/biến thể, tinh chỉnh yêu cầu và so sánh qua nhiều lượt.
- **Seller:** Hỏi số liệu shop được phép truy cập, xem sản phẩm bán chạy và so sánh hai kỳ báo cáo.

“Mọi sản phẩm” nghĩa là mọi sản phẩm được phép hiển thị trong catalog hệ thống, không phải mọi sản phẩm ngoài thị trường. Dữ liệu càng đầy đủ thì mức độ tư vấn càng sâu; không loại bỏ cả danh mục chỉ vì dữ liệu chưa phong phú.

### Nguyên tắc bắt buộc

1. LLM hiểu yêu cầu, đề xuất gọi công cụ và diễn giải. Backend kiểm tra quyền, tìm kiếm và tính toán.
2. Giá, tồn kho, thông số và số liệu kinh doanh phải có nguồn. Thiếu dữ liệu thì nói rõ, không tự bổ sung như sự thật.
3. Lịch sử hội thoại phục vụ ngữ cảnh, không thay thế dữ liệu giá/tồn kho mới nhất.
4. Không cung cấp công cụ SQL, shell, Python hoặc gọi URL tùy ý cho mô hình.
5. Một bộ điều phối với công cụ có cấu trúc là đủ cho MVP; hai vai trò người dùng không đòi hỏi multi-agent.

### Ngoài phạm vi 4 tuần

- Phân tích đối thủ, thị phần và xu hướng toàn thị trường từ nguồn bên ngoài.
- Dự báo doanh thu/nhu cầu, tính lợi nhuận khi thiếu dữ liệu giá vốn và đối soát.
- Dashboard sinh tùy ý bằng mã do LLM tạo.
- Fine-tuning LLM, multi-agent hoặc vector database như điều kiện tiên quyết.
- Hành động ghi dữ liệu thương mại hoặc giao dịch tự động.

## 2. Nền tảng hiện có và phần cần bổ sung

Các nhận định dưới đây dựa trên mã nguồn đã đọc, không phải kết quả kiểm thử runtime.

| Thành phần        | Hiện trạng và hướng tái sử dụng                                                                                                                                                               |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Backend           | Python, FastAPI, Pydantic, SQLAlchemy và PostgreSQL; xem [pyproject.toml](../ecom-backend/pyproject.toml).                                                                                    |
| Catalog           | Có tên, mô tả, danh mục, thương hiệu; biến thể có giá và JSON attributes; xem [models.py](../ecom-backend/app/modules/catalog/models.py). Chất lượng nội dung cần kiểm tra riêng.             |
| Tìm kiếm          | Có tìm theo tên, lọc giá, đánh giá, lượng bán và sắp xếp; xem [repository.py](../ecom-backend/app/modules/catalog/repository.py). Chưa chứng minh đáp ứng tốt tìm kiếm theo mục đích sử dụng. |
| Seller overview   | Hiện hiển thị gian hàng và trạng thái, chưa phải dashboard doanh số; xem [SellerOverviewPage.tsx](../ecom-frontend/src/pages/seller/SellerOverviewPage.tsx).                                  |
| Tiền và đơn hàng  | Backend mô tả đơn đa shop, snapshot order items, Decimal và giới hạn đối soát COD; xem [README backend](../ecom-backend/README.md). Cần đối chiếu schema/code trước khi triển khai analytics. |
| Recommendation service | Là phần tích hợp riêng; không phải điều kiện để chatbot tìm sản phẩm hoạt động.                                                                                                              |
| Chatbot           | Bộ điều phối, công cụ, lưu trạng thái, giao diện chat và analytics bên dưới đều là đề xuất cần triển khai và kiểm thử.                                                                        |

## 3. Kiến trúc và framework

### 3.1. Stack đề xuất

| Lớp            | Lựa chọn                            | Trách nhiệm                                                                               |
| -------------- | ----------------------------------- | ----------------------------------------------------------------------------------------- |
| Giao diện      | React hiện tại                      | Chat, product cards, bảng so sánh, báo cáo seller theo mẫu cố định.                       |
| API/phân quyền | FastAPI hiện tại                    | Xác thực, quyền hội thoại/shop, validation và giới hạn yêu cầu.                           |
| Điều phối      | SDK chính thức của nhà cung cấp LLM | Tool-calling, timeout, giới hạn vòng xử lý và lỗi upstream. Nhà cung cấp/model chưa chốt. |
| Contract       | Pydantic                            | Kiểm tra tham số công cụ, cập nhật trạng thái và kết quả có cấu trúc.                     |
| Nghiệp vụ      | Service/repository backend          | Catalog, biến thể, tồn kho và analytics đã lập trình.                                     |
| Lưu trữ        | PostgreSQL hiện tại                 | Dữ liệu thương mại và hội thoại; dữ liệu hội thoại mới cần migration.                     |
| Biểu đồ        | Thành phần frontend cố định         | Vẽ dữ liệu backend, không thực thi HTML/JavaScript do LLM sinh.                           |

**Ưu tiên cho 4 tuần:** FastAPI + SDK tool-calling trực tiếp, với vòng điều phối nhỏ có giới hạn. Nếu chọn Claude thì dùng SDK chính thức `anthropic`; đây chưa phải quyết định chọn nhà cung cấp.

**LangGraph là lựa chọn thay thế:** phù hợp khi cần nhiều nhánh, checkpoint và biểu diễn workflow rõ bằng graph. Luồng có thể là `interpret → clarify/tool → validate result → respond`. Không cần dùng đồng thời cả hai cách điều phối. Checkpoint/thread ID không thay thế quyền sở hữu hội thoại và quyền truy cập shop.

### 3.2. Ranh giới triển khai

Đề xuất MVP đặt logic chatbot trong backend hiện tại để gọi business services và tái sử dụng phân quyền. Đây là đề xuất, chưa phải quyết định đã triển khai. Thư mục `ecom-agent/` không tự đồng nghĩa với một service mạng độc lập.

Nếu tách service sau này:

- Backend thương mại vẫn quyết định quyền và là nguồn dữ liệu nghiệp vụ.
- Agent gọi API hẹp đã xác thực; không dùng database toàn quyền để bỏ qua backend.
- Không đưa JWT, khóa API hoặc bí mật vào prompt.
- Phải bổ sung xác thực giữa service, timeout và kiểm thử contract.

### 3.3. Luồng tổng thể

```text
Customer UI / Seller UI
          |
          v
FastAPI: xác thực + quyền hội thoại + chế độ hợp lệ
          |
          v
Nạp lịch sử và trạng thái từ server
          |
          v
LLM: hiểu yêu cầu, hỏi làm rõ hoặc đề xuất tool call
          |
          v
Dispatcher: allowlist + validation + kiểm tra quyền
          |
          v
Business services / analytics service -> PostgreSQL
          |
          v
Kết quả có cấu trúc + nguồn + thời điểm đọc
          |
          v
Diễn giải + kiểm tra dữ liệu hiển thị
          |
          v
Văn bản + product cards / comparison / analytics
```

Giới hạn số vòng gọi công cụ, thời gian và kích thước kết quả bằng cấu hình. Chọn giá trị sau khi đo baseline, không để vòng lặp vô hạn.

### 3.4. Cấu trúc code đề xuất theo Clean Architecture

Cấu trúc dưới đây là **đích tổ chức khi triển khai trong `ecom-backend`**, không phải các file đã có. Tổ chức theo module chatbot (`assistant`) để cô lập nghiệp vụ agent, nhưng vẫn dùng chung FastAPI app, xác thực, session/database và business services hiện tại. Không cần tạo microservice hay dựng đủ mọi abstraction ngay từ đầu.

```text
ecom-backend/
└── app/
    └── modules/
        └── assistant/
            ├── domain/                         # Quy tắc/ngữ nghĩa cốt lõi, không phụ thuộc framework
            │   ├── entities/
            │   │   ├── conversation.py         # Conversation, trạng thái customer/seller
            │   │   └── message.py              # Message và trạng thái xử lý
            │   ├── value_objects/
            │   │   ├── assistant_mode.py       # CUSTOMER | SELLER
            │   │   └── tool_result.py          # Kết quả có cấu trúc, nguồn và thời điểm đọc
            │   └── errors.py                   # Lỗi nghiệp vụ của assistant
            ├── application/                    # Use case điều phối nghiệp vụ
            │   ├── use_cases/
            │   │   └── send_message.py         # Kiểm tra context, chạy agent, lưu kết quả
            │   ├── ports/                      # Interface do application sở hữu
            │   │   ├── llm_gateway.py          # Gửi lượt hội thoại/tool definitions tới LLM
            │   │   ├── conversation_repository.py
            │   │   └── tool.py                 # Contract tool: tên, schema, execute
            │   ├── tools/                      # Tool nghiệp vụ được allowlist
            │   │   ├── customer/
            │   │   │   ├── search_products.py
            │   │   │   ├── get_product_details.py
            │   │   │   └── compare_products.py
            │   │   └── seller/
            │   │       ├── get_sales_summary.py
            │   │       └── compare_sales_periods.py
            │   ├── tool_dispatcher.py           # Allowlist, validate input, authorize, execute
            │   └── policies/
            │       ├── conversation_access.py
            │       └── shop_access.py
            ├── infrastructure/                 # Adapter cho SDK, database và hệ thống hiện có
            │   ├── llm/
            │   │   ├── provider_gateway.py      # Adapter SDK; provider openai
            │   │   └── prompts.py               # System prompt/version theo mode
            │   ├── persistence/
            │   │   ├── models.py                # ORM model hội thoại/tin nhắn
            │   │   └── conversation_repository.py
            │   └── services/
            │       ├── catalog_adapter.py       # Gọi catalog service hiện có
            │       └── analytics_adapter.py     # Gọi analytics service dùng chung dashboard
            ├── presentation/                    # Biên HTTP; không đặt nghiệp vụ agent ở router
            │   └── api/
            │       ├── routes.py
            │       ├── schemas.py               # Pydantic request/response
            │       └── dependencies.py          # Wiring use case và xác thực
            └── tests/
                ├── unit/
                │   ├── test_tool_dispatcher.py
                │   └── test_send_message.py
                ├── integration/
                │   ├── test_conversation_repository.py
                │   └── test_assistant_tools.py
                └── e2e/
                    └── test_customer_seller_chat.py
```

#### Trách nhiệm và chiều phụ thuộc

- `presentation` chuyển HTTP request thành lệnh use case và ánh xạ kết quả thành response; router không gọi trực tiếp SDK LLM hoặc viết truy vấn analytics.
- `application` điều phối luồng `load conversation → build trusted context → call LLM → dispatch allowlisted tool → validate result → persist → respond`. Tool gọi service/repository nghiệp vụ, không tự truy vấn database tùy ý.
- `domain` chứa trạng thái và quy tắc độc lập với FastAPI, SQLAlchemy và nhà cung cấp LLM.
- `infrastructure` hiện thực các port bằng SDK, SQLAlchemy và adapter gọi catalog/analytics hiện có.
- Chiều phụ thuộc: `presentation → application → domain`; `infrastructure → application/domain` để implement port. `domain` không import ngược các lớp bên ngoài.
- Danh tính người dùng, quyền conversation và shop được lấy từ context tin cậy do backend xác thực; không lấy quyền từ prompt hay tool arguments do LLM tạo. Dispatcher kiểm tra quyền lại trước mỗi tool execution.

#### Cách bắt đầu gọn cho MVP

1. Bắt đầu với `send_message`, một `llm_gateway`, `tool_dispatcher` và chỉ các tool customer cần cho luồng tìm kiếm; thêm seller tools khi schema và định nghĩa analytics được xác minh.
2. Khai báo schema input/output bằng Pydantic tại biên; kiểm tra giới hạn ID, số lượng, thời gian và quyền trước khi gọi business service.
3. Chỉ tạo interface/adapter cho ranh giới có khả năng thay đổi hoặc cần mock (LLM, persistence, business service); không tạo repository/service wrapper trùng lặp nếu backend đã có abstraction phù hợp.
4. Mock gateway LLM trong unit/integration tests; kiểm thử quyền và dữ liệu qua service thật trong integration tests. Đánh giá chất lượng câu trả lời bằng bộ evaluation riêng, không coi test LLM mock là đánh giá chất lượng.
5. Lưu prompt/config phiên bản hóa và cấu hình timeout, giới hạn vòng tool, kích thước kết quả ở server; không lưu khóa/bí mật trong prompt hoặc hội thoại.

Nếu cấu trúc backend hiện tại dùng tên layer khác, giữ nguyên convention của backend và ánh xạ trách nhiệm tương ứng thay vì tạo song song một kiến trúc mới.

## 4. Workflow customer

### C1. Nhận câu hỏi và nạp ngữ cảnh

Ví dụ: “Tìm điện thoại dưới 5 triệu, ưu tiên pin tốt.”

1. Kiểm tra cấu trúc và độ dài yêu cầu.
2. Kiểm tra chủ sở hữu hội thoại trước khi đọc lịch sử.
3. Nạp điều kiện tìm kiếm, danh sách kết quả gần nhất và sản phẩm đang được nhắc đến.
4. Chỉ gửi ngữ cảnh cần thiết cho LLM.

MVP có thể yêu cầu đăng nhập để đơn giản hóa lịch sử. Nếu hỗ trợ guest, phải dùng phiên khách do server quản lý, không tin user ID do trình duyệt tự khai báo.

### C2. Phân tích tác vụ và điều kiện

Phân loại: tìm sản phẩm, chi tiết, biến thể/tồn kho, so sánh, tinh chỉnh hoặc ngoài phạm vi.

Tách thành:

- **Điều kiện cứng:** danh mục, ngân sách, màu/size/dung lượng, điều kiện hiển thị.
- **Ưu tiên mềm:** pin tốt, nhỏ gọn, học online, mua làm quà.
- **Tham chiếu:** “mẫu đầu”, “sản phẩm này”, “hai cái vừa rồi”.
- **Thông tin thiếu:** điểm có thể làm thay đổi đáng kể kết quả.

Không hỏi lại mọi tiêu chí khi đã đủ để tìm. Tham chiếu mơ hồ thì hỏi lại, không chọn ngẫu nhiên.

### C3. Hỏi làm rõ khi cần

“Mua đồ cho bé” cần làm rõ loại sản phẩm/độ tuổi. “Tìm điện thoại dưới 5 triệu” đủ để tìm ban đầu, có thể hỏi thêm sau.

Lưu câu hỏi đang chờ trả lời. Lượt tiếp theo cập nhật đúng trường, không xóa các điều kiện không liên quan.

### C4. Tìm ứng viên trong catalog

1. Ánh xạ loại hàng sang danh mục/thuộc tính có thật.
2. Truy vấn sản phẩm được phép công khai qua business service.
3. Lọc điều kiện cứng, phân trang và giới hạn ứng viên trước khi gửi LLM.
4. Xếp hạng ưu tiên mềm dựa trên mô tả/thuộc tính có căn cứ.
5. Không có kết quả thì giải thích và đề nghị nới điều kiện; không âm thầm tăng ngân sách hoặc đổi loại hàng.

Tìm theo tên hiện tại chưa phải tìm kiếm ngữ nghĩa. Các yêu cầu “quà cho mẹ” hoặc “pin tốt” cần ánh xạ nhu cầu và bằng chứng từ thuộc tính/mô tả. Đo baseline trước; chỉ bổ sung truy xuất mô tả/embedding khi thấy bỏ sót đáng kể.

Không đưa toàn catalog vào prompt và không để LLM tự nghĩ ra product ID.

### C5. Kiểm tra đúng biến thể

Với “áo trắng size L dưới 300 nghìn”, cùng một biến thể phải thỏa màu, size, ngân sách và điều kiện tồn kho được yêu cầu.

Không lấy giá rẻ nhất của sản phẩm để khẳng định biến thể đang chọn cũng có giá đó. Lọc giá mức sản phẩm hiện tại có thể cần mở rộng; phải kiểm tra trước khi tái sử dụng.

### C6. Trả kết quả có căn cứ

Frontend nhận:

- Tóm tắt điều kiện đang áp dụng.
- Product cards từ backend: ID, tên, ảnh, giá/biến thể, tình trạng hàng và đường dẫn.
- Lý do phù hợp gắn với trường dữ liệu cụ thể.
- Thông tin còn thiếu và thời điểm đọc giá/tồn kho.

Giá cuối cùng vẫn được kiểm tra khi mua. Validation cấu trúc không bảo đảm mọi câu văn của LLM đúng; cần kiểm thử lời giải thích không mâu thuẫn với dữ liệu thẻ.

### C7. Tinh chỉnh nhiều lượt

```text
“Tìm điện thoại dưới 5 triệu”
  -> lưu danh mục + ngân sách + thứ tự kết quả
“Chỉ lấy Samsung”
  -> thêm thương hiệu, giữ ngân sách
“Tăng lên 6 triệu”
  -> thay ngân sách, giữ thương hiệu
“So sánh hai mẫu đầu”
  -> dùng ID/thứ tự của danh sách hiện hành, đọc lại chi tiết
```

Khi đổi loại hàng, không mang thuộc tính không liên quan sang danh mục mới. Nếu chưa rõ là đổi chủ đề hay thêm yêu cầu, hỏi ngắn để xác nhận.

### C8. Chi tiết và so sánh

- Đọc lại trạng thái/chi tiết các sản phẩm được tham chiếu.
- Chuẩn hóa thuộc tính chung cùng ý nghĩa và đơn vị.
- Trường thiếu ghi “chưa có thông tin”, không hiểu là không có tính năng.
- Sản phẩm khác loại khó so sánh thì hỏi tiêu chí hoặc giải thích giới hạn.
- Không suy ra chất lượng/công dụng chỉ từ giá hoặc rating.

### Công cụ customer đề xuất

| Công cụ                | Tham số nghiệp vụ                                   | Kết quả                                                  |
| ---------------------- | --------------------------------------------------- | -------------------------------------------------------- |
| `search_products`      | Từ khóa, danh mục, giá/thuộc tính, sort, phân trang | Ứng viên, biến thể phù hợp nếu có, điều kiện đã áp dụng. |
| `get_product_details`  | Product ID                                          | Mô tả, thuộc tính, shop, đánh giá, nguồn.                |
| `get_product_variants` | Product ID, thuộc tính cần chọn                     | SKU, giá, tồn kho khả dụng, thời điểm đọc.               |
| `compare_products`     | Danh sách ID giới hạn, tiêu chí                     | Bảng chuẩn hóa, trường thiếu, nguồn.                     |

Đây là tên công cụ dự kiến, không phải các hàm đã xác nhận tồn tại. Mọi công cụ giữ điều kiện công khai của backend. Tồn kho khả dụng phải theo nghiệp vụ giữ chỗ, không chỉ là số lượng trên kệ.

## 5. Workflow seller

### S1. Xác thực và chọn shop

1. Lấy danh tính từ phiên/token đã xác thực.
2. Backend xác định các shop được phép truy cập.
3. Có nhiều shop thì yêu cầu chọn; có một shop có thể chọn sẵn và hiển thị rõ.
4. Gắn hội thoại analytics với một shop trong MVP.
5. Kiểm tra quyền mỗi tool call; thu hồi quyền phải có hiệu lực cả với hội thoại cũ.

Shop ID từ UI/LLM chỉ là đầu vào cần kiểm tra. Danh tính và phạm vi shop do server đưa vào context thực thi, không cho mô hình ghi đè. Customer không có bộ công cụ seller.

### S2. Hiểu câu hỏi kinh doanh

Ví dụ: “Tháng này shop bán thế nào so với tháng trước?”

Trích xuất metric, kỳ hiện tại/đối chiếu, cách nhóm, trạng thái đơn, mốc ghi nhận và múi giờ.

Nếu chưa rõ, hỏi lại hoặc dùng mặc định đã công bố. Tháng hiện tại chưa kết thúc nên đề xuất so với cùng độ dài thời gian tháng trước và hiển thị ngày cụ thể; không âm thầm so tháng dở dang với toàn tháng.

### S3. Chốt định nghĩa chỉ số

Đề xuất MVP dùng **giá trị hàng của đơn shop đã giao**, không gọi là tiền thực thu hoặc lợi nhuận.

| Chỉ số                 | Định nghĩa đề xuất                                                              |
| ---------------------- | ------------------------------------------------------------------------------- |
| Giá trị hàng đã giao   | Tổng quantity × giá snapshot order items thuộc shop orders đã giao trong kỳ.    |
| Số đơn đã giao         | Đếm shop orders khác nhau trong cùng tập dữ liệu, tránh đếm lặp khi join items. |
| Số lượng bán           | Tổng quantity của items hợp lệ.                                                 |
| Giá trị đơn trung bình | Giá trị hàng / số shop orders. Không có đơn thì không áp dụng.                  |
| Sản phẩm bán chạy      | Xếp theo số lượng hoặc giá trị hàng, nêu rõ tiêu chí.                           |
| Thay đổi hai kỳ        | Chênh lệch tuyệt đối và phần trăm; kỳ gốc bằng 0 thì phần trăm không xác định.  |

Trước khi viết truy vấn phải xác minh trường giá snapshot và thời điểm giao hàng trong schema. Nếu chưa lưu thời điểm giao, bổ sung dữ liệu hoặc đổi tên thành “đơn được tạo trong kỳ và hiện đã giao”; không dùng created_at nhưng gọi là giao trong kỳ.

Dùng Decimal cho tiền; không cộng các loại tiền khác nhau. Chuẩn hóa múi giờ và dùng khoảng [bắt đầu, kết thúc) để tránh đếm trùng ranh giới.

Shipping, voucher, thuế, commission, hoàn tiền, giá vốn và đối soát COD chưa được mặc định đầy đủ. Đơn COD đã giao không chứng minh tiền đã được đối soát. Không suy ra lợi nhuận/tiền thực thu từ các chỉ số trên.

### S4. Gọi analytics có cấu trúc

| Công cụ đề xuất         | Đầu vào nghiệp vụ               | Kết quả                                                         |
| ----------------------- | ------------------------------- | --------------------------------------------------------------- |
| `get_sales_summary`     | Kỳ và metric allowlist          | Tổng hợp, định nghĩa, shop, trạng thái, thời điểm đọc.          |
| `get_top_products`      | Kỳ, tiêu chí xếp hạng, giới hạn | Bảng sản phẩm và số liệu.                                       |
| `compare_sales_periods` | Hai kỳ và metric                | Giá trị hai kỳ, chênh lệch, phần trăm hoặc lý do không áp dụng. |

Backend kiểm tra thời gian, giới hạn truy vấn, quyền shop và metric. Không nhận SQL hay tên cột tùy ý. Phạm vi shop được server ràng buộc vào truy vấn.

### S5. Trình bày và diễn giải

Trả số liệu, bảng/biểu đồ cố định, định nghĩa, ngày cụ thể và nguồn có thể đối chiếu.

Có thể nói “mức giảm tập trung ở sản phẩm A” khi có dữ liệu phân rã. Không kết luận “do đối thủ hạ giá” hoặc “thị trường giảm” khi không có bằng chứng.

Không có đơn hợp lệ là kết quả kinh doanh. Truy vấn lỗi là lỗi hệ thống, không được chuyển thành doanh số bằng 0.

### S6. Dùng chung analytics với dashboard

```text
Seller dashboard ----+
                      +--> Analytics service --> Truy vấn được kiểm thử
Seller chatbot ------+
```

Hai giao diện dùng chung định nghĩa, truy vấn, thời gian và bộ lọc. MVP chỉ cần bảng, chuỗi số liệu theo ngày và xếp hạng sản phẩm theo cấu trúc cho phép; không chạy mã biểu đồ do LLM sinh.

## 6. Trạng thái hội thoại và contract

### 6.1. Lưu phía server

| Nhóm      | Nội dung                                                                                 |
| --------- | ---------------------------------------------------------------------------------------- |
| Định danh | Conversation ID, chủ sở hữu/phiên khách, chế độ, thời điểm.                              |
| Tin nhắn  | Vai trò, nội dung, thứ tự, trạng thái xử lý; không chứa bí mật xác thực.                 |
| Customer  | Điều kiện, ID/thứ tự kết quả gần nhất, sản phẩm/biến thể đang chọn, câu hỏi chờ trả lời. |
| Seller    | Shop được chọn, metric, hai kỳ, múi giờ, bộ lọc. Quyền vẫn phải kiểm tra lại.            |
| Dấu vết   | Request ID, tool calls đã lược dữ liệu nhạy cảm, thời gian, lỗi và token nếu có.         |

Conversation/thread ID chỉ là khóa tra cứu. Mọi thao tác đọc/ghi phải kiểm tra chủ sở hữu. Tuần tự hóa yêu cầu trên cùng hội thoại hoặc phát hiện xung đột để tránh cập nhật sai thứ tự.

Giới hạn lịch sử gửi mô hình, giữ trạng thái cấu trúc quan trọng và có chính sách lưu/xóa hội thoại. Không gửi địa chỉ giao hàng, thanh toán hoặc dữ liệu cá nhân người mua không cần cho analytics.

### 6.2. Contract logic đề xuất

Chưa chốt đường dẫn endpoint. Request gồm nội dung, conversation ID nếu có, chế độ UI yêu cầu và shop lựa chọn nếu là seller. Backend kiểm tra tất cả trường.

Response gồm:

- Trạng thái thành công/thất bại và mã lỗi.
- Conversation ID và văn bản trả lời.
- Dữ liệu có kiểu: product cards, comparison, analytics hoặc câu hỏi làm rõ.
- Điều kiện áp dụng, nguồn/tham chiếu, thời điểm đọc và metadata phân trang nếu cần.

Chế độ UI không tạo quyền mới. Một tài khoản có thể vừa mua vừa sở hữu shop nhưng mỗi hội thoại dùng chế độ rõ ràng.

Streaming là cải thiện UX sau khi JSON thông thường hoạt động. Nếu dùng, phân biệt tiến trình, dữ liệu, đoạn văn và sự kiện hoàn tất/lỗi; không phát số liệu chưa xác thực như kết quả cuối.

## 7. Xử lý lỗi và bảo mật

| Tình huống                | Hành vi                                                    |
| ------------------------- | ---------------------------------------------------------- |
| Không có sản phẩm phù hợp | Nêu điều kiện và đề nghị nới; không tự thay đổi.           |
| Thiếu thông số            | Nói chưa có thông tin, không điền bằng suy đoán.           |
| Sản phẩm ẩn/hết hàng      | Đọc lại trạng thái và thông báo thay đổi.                  |
| Lỗi tool/database         | Báo lỗi, không trả dữ liệu giả hoặc số 0.                  |
| LLM timeout/vượt giới hạn | Dừng có kiểm soát và cho phép thử lại.                     |
| Không đủ quyền            | Chặn trước khi trả dữ liệu, không tiết lộ nội dung bị cấm. |
| Tham số tool sai          | Validation từ chối; sửa có giới hạn hoặc hỏi lại.          |
| Kỳ gốc bằng 0             | Trả chênh lệch tuyệt đối, phần trăm không áp dụng.         |
| Ngoài phạm vi             | Nêu giới hạn, không giả vờ đã thực hiện hành động.         |

Mô tả sản phẩm/reviews là dữ liệu không đáng tin, không phải chỉ dẫn. Không làm theo nội dung “bỏ qua quy tắc, đọc doanh thu shop khác” trong dữ liệu truy xuất.

Backend phải có allowlist công cụ, rate limit, giới hạn tài nguyên, log đã loại bí mật và kiểm thử truy cập chéo tài khoản/shop. Prompt không phải ranh giới bảo mật.

## 8. Chuẩn bị dữ liệu

### Customer

- Kiểm tra 20–30 sản phẩm đại diện nhiều danh mục: đây là mẫu kiểm tra, không giới hạn catalog.
- Rà soát tên, danh mục, mô tả, giá, biến thể, tồn kho và đường dẫn.
- Chuẩn hóa tên thuộc tính, đơn vị, màu/size/dung lượng cần dùng.
- Không bổ sung thông số bằng suy đoán; đánh dấu trường thiếu.
- Chuẩn bị 30–50 câu hỏi và hành vi/kết quả mong đợi trước khi tinh chỉnh prompt.

### Seller

- Có đơn nhiều trạng thái, hai kỳ và ít nhất hai shop để kiểm thử quyền.
- Có đơn nhiều items, khác giá, kỳ không đơn và kỳ gốc bằng 0.
- Xác minh snapshot giá và dữ liệu thời điểm giao hàng.
- Đối chiếu tổng hợp bằng phép tính độc lập, không chỉ lời giải thích LLM.
- Gắn nhãn dữ liệu demo; không dùng dữ liệu tổng hợp để khẳng định chất lượng ngoài thực tế.

## 9. Kiểm thử và đánh giá

| Lớp         | Nội dung                                                                                              |
| ----------- | ----------------------------------------------------------------------------------------------------- |
| Unit        | Cập nhật điều kiện, tham chiếu sản phẩm, validation, công thức và ranh giới thời gian.                |
| Integration | Tool/database, điều kiện công khai, cùng biến thể thỏa điều kiện, quyền hội thoại/shop, lỗi upstream. |
| E2E         | Customer tìm → tinh chỉnh → so sánh; seller chọn shop → so hai kỳ → đối chiếu dashboard.              |
| Evaluation  | Bộ câu hỏi cố định, độ phù hợp tìm kiếm, giữ ngữ cảnh, câu trả lời có căn cứ.                         |

Mock LLM cho kiểm thử xác định; đánh giá LLM thật là bộ riêng, có ngân sách. Mục tiêu coverage tối thiểu 80% cho code bổ sung theo quy định dự án; coverage không thay thế đánh giá hội thoại.

### Chỉ số cần đo

- **Customer:** mức phù hợp top kết quả, tuân thủ điều kiện cứng, giải quyết tham chiếu, tỷ lệ khẳng định không có nguồn, xử lý thiếu dữ liệu.
- **Seller:** đúng số học/kỳ/trạng thái, thống nhất dashboard, không nhầm giá trị hàng với tiền thực thu.
- **Hệ thống:** tỷ lệ hoàn thành tác vụ, độ trễ, tool calls và chi phí mỗi tác vụ.
- **An toàn:** chặn mọi ca truy cập chéo hội thoại/shop trong bộ kiểm thử quyền.

So với tìm kiếm từ khóa/bộ lọc hiện tại trên cùng catalog và nhu cầu. Tách bộ phát triển với bộ đánh giá cuối; báo cáo lỗi, kích thước mẫu và nhãn demo. Không ghi kết quả đo khi chưa chạy.

### Điều kiện demo thành công

1. Tìm sản phẩm thật ở nhiều danh mục và mở đúng trang chi tiết.
2. Giữ ngân sách/biến thể qua các lượt trong bộ kiểm thử đã chốt.
3. “Hai mẫu đầu” trỏ đúng danh sách hiện hành, không tự điền thông tin thiếu.
4. Seller nhận số liệu đối chiếu được với định nghĩa/ngày rõ ràng.
5. Dashboard và chatbot thống nhất trên cùng bộ lọc.
6. Truy cập chéo bị chặn; lỗi dịch vụ không biến thành kết quả kinh doanh.

## 10. Kế hoạch 4 tuần

| Tuần | Công việc                                                            | Đầu ra kiểm chứng                                             |
| ---- | -------------------------------------------------------------------- | ------------------------------------------------------------- |
| 1    | Rà soát dữ liệu, chốt contract, bộ câu hỏi, tìm sản phẩm xuyên suốt. | Câu hỏi → truy vấn thật → product cards.                      |
| 2    | Nhiều lượt, biến thể, so sánh, thiếu dữ liệu và UI customer.         | Bộ kiểm thử customer chạy được; sửa lỗi điều kiện/tham chiếu. |
| 3    | Analytics service, quyền shop, ba công cụ seller, báo cáo tối giản.  | Số liệu đối chiếu độc lập, chung nguồn với dashboard.         |
| 4    | Đóng băng tính năng, integration/E2E/evaluation, sửa lỗi và demo.    | Kết quả đo, giới hạn rõ và demo lặp lại được.                 |

**Điểm cắt:** hết tuần 2 customer chưa ổn thì giảm/hoãn seller mở rộng. Không lấy thời gian kiểm thử tuần cuối để bù tính năng.

**Bước tiếp theo:** kiểm tra dữ liệu đại diện, chốt input/output `search_products`, chuẩn bị 10 câu hỏi đầu tiên có kết quả mong đợi, rồi làm luồng nhỏ xuyên suốt. Không bắt đầu bằng dashboard.

## 11. Quyết định còn mở

- Nhà cung cấp/model, ngân sách và chính sách dữ liệu của nhà cung cấp.
- Chỉ hỗ trợ đăng nhập hay có guest session.
- Baseline tìm kiếm có cần bổ sung ngữ nghĩa trong 4 tuần không.
- Trường thời gian và định nghĩa analytics sau khi đối chiếu schema.
- Thời hạn lưu hội thoại, giới hạn xử lý và ngưỡng nghiệm thu sau baseline.

Các điểm này không cản chuẩn bị dữ liệu/bộ kiểm thử nhưng phải chốt trước phần triển khai tương ứng.

## 12. Tham khảo

Đã đối chiếu tài liệu framework trong phiên thiết kế; xác minh phiên bản package cụ thể khi triển khai.

- [FastAPI — Advanced dependencies](https://fastapi.tiangolo.com/advanced/advanced-dependencies/)
- [FastAPI — StreamingResponse](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
- [LangGraph — Workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents)
- [LangGraph — Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [Anthropic Python SDK — Tool use](https://github.com/anthropics/anthropic-sdk-python/blob/main/tools.md)




- khi hỏi về những sản phẩm điện thoại của hãng samsung hay hãng nào đó thì chưa thể xử lý được

# Feature Specification: Thiết kế lại hộp thư Shop–khách hàng

**Feature Branch**: `dev` (nhánh hiện tại; không tạo nhánh mới vì không có hook tạo nhánh)

**Created**: 2026-11-30

**Status**: Draft

**Input**: Thiết kế lại giao diện quản lý tin nhắn Shop–khách hàng theo trải nghiệm nhắn tin hiện đại: danh sách hội thoại nhỏ gọn và khung chi tiết duy nhất, hỗ trợ desktop/mobile, giữ nguyên nghiệp vụ và chức năng hiện có; không thêm gọi điện, video hoặc tệp đính kèm.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Duyệt hộp thư và chọn một khách hàng (Priority: P1)

Là người quản lý Shop có quyền truy cập hộp thư, tôi muốn xem danh sách hội thoại gọn, mới nhất trước, rồi chọn khách hàng cần trả lời thay vì phải xem mọi lịch sử hội thoại cùng lúc.

**Why this priority**: Giải quyết trực tiếp tình trạng giao diện dài và khó quản lý; là luồng chính để tìm đúng khách hàng.

**Independent Test**: Mở hộp thư desktop với nhiều hội thoại, gồm tên dài và tin nhắn nhiều dòng; kiểm tra danh sách, thứ tự, phân trang và việc chọn lần lượt hai khách hàng.

**Acceptance Scenarios**:

1. **Given** Shop có nhiều hội thoại, **When** mở hộp thư trên desktop, **Then** danh sách ở cột trái, khung phải hướng dẫn chọn hội thoại, không tự chọn khách hàng và không hiển thị lịch sử nào.
2. **Given** danh sách đã tải, **When** xem từng mục, **Then** mục chỉ có tên khách hàng và bản xem trước tin cuối; không có email, lịch sử, ô soạn hay nút gửi; bản xem trước chỉ một dòng và kết thúc bằng dấu ba chấm khi vượt chiều rộng.
3. **Given** tin cuối của một hội thoại do Shop gửi, **When** xem bản xem trước, **Then** nội dung bắt đầu bằng đúng tiền tố `Bạn: `; tin cuối do khách gửi không có tiền tố đó.
4. **Given** các hội thoại có thời điểm tin cuối khác nhau, **When** xem danh sách hoặc chuyển trang, **Then** thứ tự từ mới đến cũ được giữ xuyên suốt các trang; khi có tin mới, thứ tự được cập nhật sau lần làm mới thành công tiếp theo.
5. **Given** chưa chọn hoặc đang chọn khách hàng A, **When** chọn khách hàng B, **Then** chỉ B được làm nổi bật, tiêu đề khung chi tiết là tên B và chỉ lịch sử B được hiển thị.
6. **Given** danh sách dài hơn vùng hiển thị, **When** cuộn danh sách, **Then** chỉ vùng danh sách cuộn, không kéo theo lịch sử hoặc khung soạn tin bên phải; mọi trang hội thoại vẫn truy cập được.

---

### User Story 2 - Đọc và trả lời trong một khung hội thoại (Priority: P1)

Là người quản lý Shop, tôi muốn đọc đúng lịch sử của khách hàng đã chọn và trả lời bằng nút gửi hoặc Enter, không mất bản nháp hay gửi nhầm người khi chuyển hội thoại.

**Why this priority**: Gửi và nhận tin nhắn đúng khách hàng là giá trị cốt lõi và không được suy giảm khi thay đổi bố cục.

**Independent Test**: Chọn một hội thoại có tin từ hai phía, gửi lần lượt bằng nút và Enter; mô phỏng gửi chậm, gửi lỗi và chuyển hội thoại khi đang gửi.

**Acceptance Scenarios**:

1. **Given** đã chọn hội thoại có lịch sử, **When** mở chi tiết, **Then** tin được xếp từ cũ đến mới, tin khách bên trái, tin Shop bên phải, hai phía có nền khác nhau và mỗi tin có thời gian gửi; vùng nhìn đến tin mới nhất.
2. **Given** lịch sử dài, **When** cuộn lên đọc tin, **Then** tiêu đề khách hàng và khung soạn/gửi vẫn hiện trong khung hội thoại, không bị cuộn khuất cùng lịch sử.
3. **Given** nội dung hợp lệ trong ô soạn, **When** nhấn Gửi hoặc Enter một lần, **Then** đúng một tin được gửi vào hội thoại tương ứng; khi thành công tin xuất hiện, vùng lịch sử cuộn đến tin mới và bản xem trước/thứ tự danh sách được cập nhật.
4. **Given** ô soạn trống hoặc chỉ có khoảng trắng, **When** nhấn Enter hoặc thử gửi, **Then** không phát sinh tin nhắn; khi đang gửi, thao tác gửi lặp không tạo bản sao.
5. **Given** gửi tin thất bại, **When** lỗi được hiển thị, **Then** bản nháp còn nguyên, tin không được thể hiện như đã gửi thành công và người dùng có thể thử lại.
6. **Given** A có bản nháp, **When** chuyển sang B rồi trở lại A trong cùng phiên mở hộp thư, **Then** bản nháp A vẫn còn và không xuất hiện trong ô soạn B.
7. **Given** đang gửi tin cho A hoặc đang tải A, **When** chuyển sang B trước khi hoàn tất, **Then** kết quả của A không hiển thị trong B, không xóa bản nháp B và không làm B tự cuộn vì thao tác gửi của A.
8. **Given** đang gõ bằng bộ nhập có bước xác nhận ký tự, **When** Enter chỉ dùng để xác nhận ký tự, **Then** không gửi tin ngoài ý muốn.

---

### User Story 3 - Đọc lịch sử cũ mà không bị nhảy vị trí (Priority: P2)

Là người quản lý Shop, tôi muốn tiếp tục tải các tin cũ và đọc đúng chỗ đang xem, kể cả khi hộp thư tự làm mới.

**Why this priority**: Bảo toàn chức năng hiện có và ngữ cảnh tư vấn của các hội thoại dài.

**Independent Test**: Mở hội thoại có ít nhất ba đợt lịch sử cũ; tải thêm khi đang đọc và nhận tin mới trong lúc đọc tin cũ.

**Acceptance Scenarios**:

1. **Given** đang nhìn một tin trong lịch sử và còn tin cũ hơn, **When** tải thêm thành công, **Then** tin cũ được thêm phía trước, tin đang nhìn giữ nguyên vị trí tương đối trong vùng đọc và không xuất hiện bản sao.
2. **Given** lịch sử cũ đã tải thêm, **When** hộp thư tự làm mới, **Then** các tin cũ đã tải không biến mất, không bị lặp và vẫn đúng thứ tự thời gian.
3. **Given** người dùng đang đọc tin cũ, **When** nhận tin mới qua cơ chế cập nhật hiện có, **Then** lịch sử và bản xem trước cập nhật nhưng không ép người dùng xuống cuối; nếu đang ở cuối thì tiếp tục thấy tin mới nhất.
4. **Given** đang tải lịch sử A, **When** chuyển sang B rồi kết quả A trả về, **Then** lịch sử và vị trí đọc của B không bị thay đổi bởi kết quả đó.
5. **Given** không còn tin cũ hoặc tải thêm thất bại, **When** thao tác tải kết thúc, **Then** trạng thái hết lịch sử hoặc lỗi được thể hiện rõ; lỗi không xóa nội dung đã tải và có thể thử lại.

---

### User Story 4 - Nhắn tin trên điện thoại (Priority: P2)

Là người quản lý Shop dùng điện thoại, tôi muốn chọn hội thoại từ danh sách rồi nhắn tin trên màn hình chi tiết có nút quay lại, thay vì cố dùng hai cột chật hẹp.

**Why this priority**: Đảm bảo cùng tác vụ chính có thể hoàn thành trên màn hình nhỏ.

**Independent Test**: Ở chiều rộng 360 và 390 điểm ảnh, mở danh sách, chọn khách, gửi tin, mở bàn phím trên màn hình rồi quay lại danh sách.

**Acceptance Scenarios**:

1. **Given** mở hộp thư trên điện thoại, **When** chưa chọn hội thoại, **Then** chỉ hiển thị danh sách, không hiển thị đồng thời khung chi tiết.
2. **Given** đang xem danh sách, **When** chọn một khách hàng, **Then** màn hình chi tiết thay thế danh sách, có tên khách và nút quay lại; nội dung không gây cuộn ngang toàn trang.
3. **Given** đang soạn tin trên điện thoại, **When** bàn phím trên màn hình mở, **Then** ô soạn và nút gửi vẫn tiếp cận được, lịch sử vẫn cuộn được độc lập.
4. **Given** đang xem chi tiết, **When** nhấn quay lại, **Then** danh sách xuất hiện tại trang và vị trí cuộn trước đó, bản nháp của hội thoại không mất; mở lại hội thoại đưa vùng đọc đến tin mới nhất.

---

### User Story 5 - Hiểu trạng thái hộp thư và giữ đúng quyền truy cập (Priority: P2)

Là người quản lý Shop, tôi muốn biết hộp thư đang tải, chưa có dữ liệu hay bị lỗi, và chỉ thấy các hội thoại mình được phép truy cập.

**Why this priority**: Tránh hiểu nhầm lỗi thành hộp thư trống, đồng thời bảo toàn ranh giới dữ liệu hiện có.

**Independent Test**: Kiểm tra tài khoản chưa có Shop, Shop chưa có hội thoại, tải lỗi, mất quyền và tài khoản không được phép truy cập.

**Acceptance Scenarios**:

1. **Given** chưa có Shop hoặc Shop chưa có hội thoại, **When** mở hộp thư, **Then** có thông báo tương ứng, không xuất hiện khung gửi tin khả dụng cho một hội thoại không tồn tại.
2. **Given** đang tải hoặc tải lần đầu thất bại, **When** xem hộp thư, **Then** có trạng thái tải hoặc thông báo lỗi kèm cách thử lại, không hiển thị lỗi như trạng thái chưa có hội thoại.
3. **Given** hộp thư đã có dữ liệu, **When** làm mới thất bại tạm thời, **Then** thông báo lỗi nhưng giữ nội dung đã tải và bản nháp để người dùng không mất ngữ cảnh.
4. **Given** tài khoản không có quyền với Shop hoặc hội thoại, **When** cố xem hay gửi tin, **Then** quyền truy cập bị từ chối theo quy tắc hiện có và không lộ nội dung của Shop khác.
5. **Given** đang chọn một hội thoại, **When** chuyển trang danh sách làm hội thoại đó không còn thuộc trang đang hiển thị, **Then** khung chi tiết trở về trạng thái hướng dẫn lựa chọn; bản nháp vẫn gắn với hội thoại ban đầu.

### Edge Cases

- Tin cuối nhiều dòng, tên dài, chuỗi không có khoảng trắng và ký tự tiếng Việt: danh sách không tăng chiều cao vì bản xem trước, không tràn ngang; nội dung đầy đủ vẫn đọc được trong chi tiết.
- Hội thoại chưa có tin: hiển thị tên khách cùng dòng `Chưa có tin nhắn`; xếp sau hội thoại đã có tin, thứ tự ổn định giữa các lần làm mới nếu dữ liệu không đổi.
- Hai hội thoại hoặc hai tin có cùng thời gian: thứ tự ổn định giữa những lần hiển thị khi dữ liệu không đổi.
- Hai khách trùng tên: vẫn chọn và gửi theo đúng hội thoại, không gộp theo tên hoặc dùng email để phân biệt trong danh sách.
- Tin mới làm danh sách đổi thứ tự: lựa chọn vẫn theo đúng hội thoại, không theo vị trí hàng; không tự mở cuộc hội thoại khác. Nếu hội thoại đã chọn rời trang do sắp xếp lại, chi tiết đang xem vẫn giữ nguyên cho đến khi người dùng chủ động đổi trang/chọn hoặc mất quyền.
- Hết phiên hoặc mất quyền khi đang mở chi tiết: dừng truy cập/gửi theo quy tắc hiện có, không tiếp tục hiển thị dữ liệu không được phép.
- Bản nháp thay đổi trong khi một tin đang gửi: gửi thành công không xóa phần nội dung mới được nhập sau đó.
- Tải thêm tin cũ đúng lúc có tin mới: không mất tin, trùng tin hoặc nhảy khỏi tin đang đọc.
- Thay đổi kích thước giữa desktop và mobile khi đang mở hội thoại: giữ đúng hội thoại và bản nháp; ở mobile chỉ một khu vực hiển thị.
- Chỉ dùng bàn phím hoặc công cụ hỗ trợ đọc màn hình: chọn hội thoại, nhận biết lựa chọn, quay lại và gửi tin đều thao tác được; phân biệt hai phía không chỉ dựa vào màu nền.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hộp thư MUST hiển thị mỗi hội thoại thành một mục nhỏ gọn chỉ gồm tên khách hàng và bản xem trước tin nhắn cuối cùng; MUST NOT hiển thị email, lịch sử, ô soạn hoặc nút gửi bên trong mục danh sách.
- **FR-002**: Bản xem trước MUST chỉ chiếm một dòng; nội dung xuống dòng được hiển thị gọn trên dòng đó, phần vượt chiều rộng được rút gọn bằng dấu ba chấm; nội dung gốc trong chi tiết MUST không bị cắt mất.
- **FR-003**: Bản xem trước MUST thêm đúng tiền tố `Bạn: ` khi người gửi tin cuối là Shop, và MUST không thêm tiền tố đó cho tin khách hàng.
- **FR-004**: Danh sách MUST được sắp xếp theo thời gian tin nhắn gần nhất giảm dần, kể cả giữa các trang; thứ tự khi bằng thời gian MUST ổn định. Hội thoại chưa có tin MUST có nhãn `Chưa có tin nhắn` và nằm cuối.
- **FR-005**: Người dùng MUST tiếp tục truy cập được toàn bộ các trang hội thoại hiện có; thay đổi giao diện MUST không giới hạn hộp thư ở trang đầu hoặc thay đổi phạm vi Shop đang được quản lý.
- **FR-006**: Hệ thống MUST chỉ hiển thị chi tiết sau khi người dùng chọn hội thoại và MUST chỉ hiển thị lịch sử của tối đa một hội thoại tại một thời điểm. Hội thoại được chọn MUST có trạng thái nổi bật nhận biết được.
- **FR-007**: Khi chưa chọn hội thoại, khung chi tiết desktop MUST hiển thị hướng dẫn chọn hội thoại để bắt đầu nhắn tin; không có ô gửi khả dụng cho khách hàng chưa được chọn.
- **FR-008**: Chi tiết MUST có tên khách hàng ở phần đầu; lịch sử MUST theo thời gian từ cũ đến mới, có thứ tự ổn định khi trùng thời gian và không hiển thị trùng cùng một tin.
- **FR-009**: Tin khách hàng MUST căn trái, tin Shop MUST căn phải và có nền khác nhau; mỗi tin MUST có thời gian gửi theo cách hiển thị thời gian địa phương của hệ thống. Vai trò người gửi MUST nhận biết được mà không chỉ dựa vào màu sắc.
- **FR-010**: Tiêu đề và khung soạn/nút gửi MUST giữ tại đầu/cuối khung chi tiết; chỉ vùng lịch sử cuộn giữa hai phần này. Ô soạn và nút gửi MUST vẫn tiếp cận được khi bàn phím điện thoại mở.
- **FR-011**: Người dùng MUST gửi được tin văn bản hợp lệ bằng nút Gửi hoặc Enter; Enter trong bước xác nhận ký tự của bộ nhập MUST không gửi tin.
- **FR-012**: Gửi tin MUST giữ nguyên quy tắc kiểm tra nội dung hiện có, không gửi chuỗi trống/chỉ khoảng trắng và ngăn thao tác gửi lặp trong lúc đang gửi tạo tin trùng.
- **FR-013**: Khi gửi thành công, hệ thống MUST hiển thị tin trong đúng hội thoại, cập nhật bản xem trước và thứ tự mới nhất, cuộn hội thoại đang xem đến tin mới nếu đó là hội thoại vừa gửi. Chỉ xóa bản nháp đã gửi nếu người dùng chưa thay đổi nó trong thời gian chờ.
- **FR-014**: Khi gửi thất bại, hệ thống MUST thông báo lỗi, giữ bản nháp và cho phép thử lại; MUST không thể hiện tin như đã gửi thành công.
- **FR-015**: Hệ thống MUST giữ bản nháp riêng cho từng hội thoại trong cùng phiên mở hộp thư, kể cả khi chuyển hội thoại, quay lại danh sách hoặc chuyển trang; MUST không chuyển bản nháp hay người nhận giữa các hội thoại.
- **FR-016**: Khi mở một hội thoại, vùng đọc MUST tự cuộn đến tin mới nhất đã tải, bao gồm khi mở lại từ danh sách mobile.
- **FR-017**: Người dùng MUST tiếp tục tải được tin cũ hơn. Khi thêm tin phía trước, hệ thống MUST giữ tin đang nhìn và vị trí tương đối của nó trong vùng đọc; MUST giữ các tin cũ đã tải qua những lần làm mới trong khi hội thoại còn mở.
- **FR-018**: Tải lịch sử MUST có trạng thái đang tải, hết lịch sử hoặc lỗi có thể thử lại; lỗi MUST không xóa các tin đã có hay thay đổi vị trí đọc.
- **FR-019**: Hộp thư MUST tiếp tục nhận cập nhật qua cơ chế làm mới hiện có, cập nhật tin cuối và thứ tự mà không tự đổi hội thoại đang chọn. Tin đến khi người dùng đọc lịch sử cũ MUST không ép cuộn xuống cuối; nếu vùng đọc đang ở cuối thì MUST tiếp tục hiện tin mới nhất.
- **FR-020**: Trên desktop, hộp thư MUST có hai cột: danh sách bên trái và chi tiết bên phải. Hai vùng MUST cuộn độc lập trong không gian hiển thị, không mở rộng trang theo toàn bộ lịch sử của mọi khách hàng.
- **FR-021**: Trên mobile, hộp thư MUST mặc định chỉ hiện danh sách; chọn hội thoại MUST chuyển sang chi tiết có nút quay lại. Quay lại MUST khôi phục trang và vị trí cuộn danh sách trước đó, không hiển thị hai khu vực đồng thời và không gây cuộn ngang toàn trang.
- **FR-022**: Hệ thống MUST phân biệt trạng thái tải ban đầu, chưa có Shop, chưa có hội thoại, chưa chọn hội thoại và lỗi tải. Lỗi tải MUST có cách thử lại; lỗi làm mới tạm thời MUST không xóa dữ liệu đã hiển thị hoặc bản nháp.
- **FR-023**: Khi chuyển hội thoại hoặc thay đổi kích thước màn hình, hệ thống MUST giữ đúng danh tính hội thoại và dữ liệu tương ứng; kết quả tải/gửi đến muộn MUST không ghi vào khung, bản nháp hoặc vị trí cuộn của hội thoại khác.
- **FR-024**: Khi người dùng chủ động chuyển trang danh sách, hệ thống MUST bỏ lựa chọn chi tiết và hiển thị trạng thái chọn hội thoại. Việc tự sắp xếp lại do tin mới MUST không tự đổi lựa chọn hoặc đóng chi tiết, trừ khi quyền truy cập không còn.
- **FR-025**: Hệ thống MUST giữ nguyên xác thực, quyền truy cập Shop/hội thoại, quyền gửi, dữ liệu và quy tắc nhắn tin hiện có; MUST không làm lộ dữ liệu Shop khác hoặc thay đổi chức năng phía khách hàng và các khu vực khác.
- **FR-026**: Thiết kế MUST dùng lại ngôn ngữ giao diện hiện có về kiểu chữ, màu, khoảng cách và điều khiển; các thao tác chọn, gửi, quay lại và tải thêm MUST dùng được bằng bàn phím, có nhãn rõ ràng và trạng thái lấy nét nhận biết được.
- **FR-027**: Phạm vi MUST giới hạn ở tổ chức lại trải nghiệm nhắn tin văn bản Shop–khách hàng; MUST NOT bổ sung gọi điện, gọi video, gửi tệp đính kèm hoặc tính năng nhắn tin mới ngoài yêu cầu.

### Key Entities *(include if feature involves data)*

- **Shop**: Gian hàng sở hữu hộp thư; xác định phạm vi hội thoại và quyền quản lý đang có.
- **Khách hàng**: Người trao đổi với Shop; tên hiển thị dùng trong danh sách và tiêu đề, không dùng tên làm căn cứ gộp hội thoại.
- **Hội thoại**: Trao đổi giữa Shop và một khách hàng, có danh tính riêng, lịch sử, tin cuối và thời gian tin cuối để sắp xếp.
- **Tin nhắn**: Nội dung văn bản thuộc một hội thoại, có danh tính, phía gửi và thời gian gửi; phân biệt tin của Shop với khách hàng.
- **Trạng thái làm việc của hộp thư**: Hội thoại đang chọn, trang/vị trí danh sách, vị trí đọc lịch sử, trạng thái tải/gửi và bản nháp riêng; chỉ là ngữ cảnh tương tác, không bổ sung hồ sơ nghiệp vụ mới.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Trong tập nghiệm thu có ít nhất 100 hội thoại, người dùng truy cập được tất cả các trang; 100% mục danh sách chỉ hiện tên và một dòng xem trước, không email/lịch sử/khung gửi, với thứ tự mới nhất trước xuyên suốt các trang.
- **SC-002**: Trên desktop ở kích thước 1280 × 800 và 1440 × 900, 100% kịch bản cuộn danh sách/lịch sử giữ hai vùng độc lập và khung soạn luôn tiếp cận được; không thời điểm nào hiển thị chi tiết của hơn một hội thoại.
- **SC-003**: Trong ít nhất 20 lượt gửi gồm cả nút Gửi và Enter, mỗi thao tác hợp lệ tạo đúng một tin cho đúng khách; thao tác trống, gửi lặp khi đang chờ và xác nhận ký tự không tạo tin ngoài ý muốn. Tất cả ca gửi lỗi giữ bản nháp.
- **SC-004**: Trong ít nhất 10 lượt tải tin cũ trên một hội thoại có từ 200 tin, tin đang nhìn giữ vị trí với sai lệch không quá 4 điểm ảnh sau khi nội dung ổn định; không mất hoặc lặp tin khi làm mới hay khi tin mới đến đồng thời.
- **SC-005**: Ở chiều rộng 360 và 390 điểm ảnh, 100% luồng chọn → đọc → gửi → quay lại thực hiện được không cuộn ngang toàn trang; quay lại giữ đúng trang/vị trí danh sách và không mất bản nháp.
- **SC-006**: Sau khi nội dung hội thoại đã sẵn sàng, chọn hội thoại, hiện trạng thái lựa chọn và đến tin mới nhất hoàn tất trong 1 giây ở ít nhất 95% của 20 lượt chuyển; không thấy nội dung khách hàng trước trong khung khách hàng mới.
- **SC-007**: Ít nhất 4/5 người dùng thử đại diện tự hoàn thành tác vụ chọn một khách hàng được chỉ định, đọc tin cuối và gửi trả lời trong 30 giây mà không cần hướng dẫn ngoài giao diện.
- **SC-008**: 100% kịch bản hồi quy liên quan đến quyền xem/gửi, phân trang, làm mới, tải lịch sử cũ và nhắn tin phía khách hàng giữ kết quả nghiệp vụ như trước; tài khoản không được phép không xem/gửi được tin của Shop khác.

## Assumptions

- Người dùng mục tiêu là người quản lý Shop đã có quyền sử dụng hộp thư; không bổ sung vai trò, chọn nhiều Shop hoặc thay đổi cách hệ thống xác định Shop hiện hành.
- Đây là thay đổi trải nghiệm hiển thị và tương tác, không thay chính sách lưu dữ liệu hay tạo mới lịch sử. Nội dung và thời gian của các tin đang tồn tại phải được giữ nguyên.
- Nguồn dữ liệu, giao tiếp và thành phần giao diện hiện có được ưu tiên tái sử dụng. Giả định hệ thống hiện tại có thể cung cấp thông tin cần thiết; bước lập kế hoạch phải xác minh đủ tên khách, phía gửi, thời điểm tin cuối, thứ tự xuyên trang và khả năng tải lịch sử. Chỉ cân nhắc thay đổi phía xử lý dữ liệu nếu có thiếu hụt được chứng minh, không mở rộng nghiệp vụ hoặc phá tương thích hiện có.
- Phân trang hội thoại và tải thêm lịch sử là hai thao tác khác nhau; giữ khả năng dùng cả hai, không bắt buộc đổi sang cuộn vô hạn.
- Trước khi chọn, không tự động mở hội thoại đầu tiên. Trên màn hình hẹp dùng một vùng; ngưỡng chuyển bố cục theo quy ước màn hình hiện có, với các kích thước nghiệm thu đã nêu.
- Bản nháp chỉ cần tồn tại trong cùng phiên mở hộp thư; không yêu cầu lưu qua tải lại trang, đăng xuất hoặc thiết bị khác. Không bổ sung chế độ soạn nhiều dòng mới; Enter thông thường gửi tin theo yêu cầu.
- Quy tắc thời gian dùng cách hiển thị địa phương của hệ thống hiện tại; không tạo quy tắc múi giờ hoặc chính sách nghiệp vụ mới.
- Tự cuộn áp dụng khi mở hội thoại và gửi thành công; việc có tin đến trong lúc đang đọc tin cũ không được làm mất ngữ cảnh. Không yêu cầu cơ chế cập nhật tức thời mới thay cho cơ chế hiện có.
- Các mốc dung lượng, thời gian và số lượt thử trong Success Criteria là mục tiêu nghiệm thu của thay đổi này, không phải kết quả đã đo hoặc cam kết năng lực mới của toàn hệ thống.
- Tìm kiếm, lọc hội thoại, trạng thái đã đọc, đếm chưa đọc, trạng thái trực tuyến, thông báo mới và các tính năng ngoài yêu cầu không thuộc phạm vi bổ sung; chức năng đã có không được vô tình loại bỏ.

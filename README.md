hiện tại khi chưa có người dùng, dữ liệu sẽ bị thiếu trong cơ sở dữ liệu, tôi muốn bạn thêm cho tôi vào đó 50 người dùng, khoảng hơn 400 sản phẩm kèm các dữ liệu khác liên quan bằng code sql vào file init-db/init_mock.sql khi bắt đầu chạy postgres với cơ sở dữ liệu theo trong file init.sql. không thay đổi cơ sơ dữ liệu trong file init.sql. nếu có, chỉ đề xuất và kiểm tra cú pháp, không chỉnh sửa file init.sql và bỏ qua các trường, bảng đã được comment lại, chỉ sử dụng những trường, bảng dữ liệu không comment trong file init.sql, không cần phải đọc các file khác.


Tài khoản Quản trị viên (Admin):
admin@naoh.com
superadmin@naoh.com
Mật khẩu chung: Password123!


1. Guest – Khách chưa đăng nhập
   Xem trang chủ Banner, sản phẩm nổi bật, sản phẩm mới, flash sale
   Khám phá sản phẩm Danh mục, thương hiệu, cửa hàng
   Tìm kiếm Tìm theo tên, từ khóa, danh mục
   Lọc sản phẩm Giá, thương hiệu, đánh giá, nơi bán, trạng thái
   Sắp xếp Giá tăng/giảm, bán chạy, mới nhất, liên quan
   Xem sản phẩm Hình ảnh, video, biến thể, giá, mô tả, tồn kho hiển thị
   Xem đánh giá Rating, review, hình ảnh đánh giá
   Xem cửa hàng Thông tin người bán, sản phẩm, đánh giá
   Xem chương trình Voucher công khai, chương trình giảm giá
   Tài khoản Đăng ký, đăng nhập, quên mật khẩu
   Giỏ hàng tạm Thêm sản phẩm vào giỏ hàng lưu trên trình duyệt hoặc phiên

2. Customer
   2.1. Quản lý tài khoản và bảo mật
   - Đăng ký bằng email, số điện thoại.
   - Đăng nhập bằng mật khẩu, Google.
   - Xác thực email.
   - Quên và đặt lại mật khẩu.
   - Đổi mật khẩu, số điện thoại, email.
   - Cập nhật ảnh đại diện, họ tên, ngày sinh nếu cần.
   - Quản lý nhiều địa chỉ giao hàng.
   - Đặt địa chỉ giao hàng mặc định.
   - Xóa tài khoản.
     2.2. Tìm kiếm và khám phá sản phẩm
   - Tìm kiếm sản phẩm theo từ khóa.
   - Xem lịch sử tìm kiếm.
   - Tìm kiếm theo thương hiệu, danh mục, cửa hàng.
   - Lọc theo khoảng giá, đánh giá, trạng thái hàng.
   - Sắp xếp sản phẩm theo giá, mức độ phổ biến.
   - Xem sản phẩm liên quan, sản phẩm tương tự.
   - Theo dõi sản phẩm yêu thích.
   - Theo dõi gian hàng yêu thích.
     2.2. Giỏ hàng
   - Thêm sản phẩm vào giỏ hàng.
   - Chọn SKU (màu sắc, kích thước, dung lượng).
   - Tăng hoặc giảm số lượng.
   - Xóa sản phẩm.
   - Chọn một số hoặc toàn bộ sản phẩm để thanh toán.
   - Gom nhóm sản phẩm theo cửa hàng.
   - Tính tổng tiền tạm tính.
   - Xem phí vận chuyển dự kiến.
   - Kiểm tra tồn kho và giá tại thời điểm thanh toán.
     2.4. Đặt hàng và thanh toán
   - Chọn địa chỉ nhận hàng.
   - Chọn phương thức vận chuyển.
   - Chọn phương thức thanh toán: COD, chuyển khoản, ví điện tử, cổng thanh toán.
   - Áp dụng mã giảm giá.
   - Xem chi tiết giá trước thanh toán.
   - Xác nhận đơn hàng.
   - Thanh toán trực tuyến.
   - Xử lý kết quả thanh toán thành công, thất bại hoặc đang chờ.
   - Thử thanh toán lại khi được phép.
   - Nhận hóa đơn hoặc chứng từ mua hàng.
     2.5. Quản lý đơn hàng (Order Management)

- Xem danh sách đơn Tất cả đơn hàng đã đặt
- Xem chi tiết đơn Sản phẩm, số lượng, tổng tiền, địa chỉ, phương thức thanh toán
- Theo dõi trạng thái Chờ xác nhận, xử lý, vận chuyển, hoàn thành
- Xem lịch sử đơn Các thay đổi trạng thái theo thời gian
- Hủy đơn Hủy khi còn đủ điều kiện
- Yêu cầu đổi địa chỉ Chỉ khi quy trình giao hàng cho phép
- Xác nhận nhận hàng Xác nhận đơn đã được giao
- Mua lại Tạo giỏ hàng mới từ đơn cũ
- Liên hệ người bán Trao đổi về đơn hàng
  2.6. Đổi trả, hoàn tiền và khiếu nại
- Tạo yêu cầu đổi trả.
- Chọn sản phẩm, số lượng cần trả.
- Chọn lý do: sai hàng, thiếu hàng, hư hỏng, lỗi sản phẩm.
- Tải ảnh hoặc video bằng chứng.
- Theo dõi trạng thái yêu cầu.
- Nhận và sử dụng hướng dẫn gửi hàng hoàn trả.
- Yêu cầu hoàn tiền toàn phần.
- Xem lịch sử xử lý và kết quả hoàn tiền.
  2.7. Đánh giá và tương tác
- Đánh giá sản phẩm từ 1–5 sao.
- Viết nhận xét.
- Đăng ảnh, video.
- Xem hoặc chỉnh sửa đánh giá trong thời hạn quy định.
- Báo cáo đánh giá không phù hợp.
  2.8. Khuyến mãi, tích điểm và thông báo
- Nhận voucher.
- Lưu mã giảm giá.
- Theo dõi flash sale.
- Tích lũy điểm thưởng.
- Đổi điểm thành ưu đãi.
- Xem lịch sử điểm thưởng.
- Nhận thông báo đơn hàng, giao hàng, hoàn tiền.
- Nhận thông báo khuyến mãi theo lựa chọn.
- Quản lý thông báo qua email, push notification.

Seller – Người bán hàng

4.1. Seller Owner
A. Đăng ký và quản lý cửa hàng

- Đăng ký trở thành người bán.
- Khai báo loại hình kinh doanh: cá nhân hoặc doanh nghiệp.
- Đăng ký tài khoản nhận thanh toán.
- Gửi hồ sơ chờ duyệt.
- Xem tình trạng xét duyệt.
- Tạo tên gian hàng, logo, banner.
- Cập nhật mô tả, địa chỉ, giờ hoạt động.
- Thiết lập địa chỉ lấy hàng và trả hàng.
- Thiết lập chính sách bảo hành, đổi trả phù hợp quy định của sàn.
- Bật/tắt chế độ tạm nghỉ bán.
  B. Quản lý nhân viên và phân quyền
- Mời nhân viên vào cửa hàng.
- Tạo hoặc sử dụng các vai trò có sẵn.
- Gán và thu hồi quyền truy cập.
- Xem lịch sử hoạt động của nhân viên.
- Vô hiệu hóa tài khoản nhân viên.
  C. Dashboard tổng quan
- Tổng doanh thu và doanh thu thuần.
- Tổng số đơn hàng.
- Đơn đang chờ xử lý.
- Đơn đã hoàn thành, đơn bị hủy.
- Giá trị đơn hàng trung bình (AOV).
- Sản phẩm bán chạy.
- Tỷ lệ chuyển đổi.
- Tỷ lệ hoàn trả, hoàn tiền.
- Tồn kho.
- Hiệu quả khuyến mãi.
- Điểm đánh giá và chỉ số chất lượng gian hàng.
  d.
- Xem các đơn thuộc gian hàng.
- Lọc đơn theo trạng thái, thời gian, phương thức vận chuyển.
- Kiểm tra sản phẩm, số lượng và tình trạng thanh toán.
- Xác nhận hoặc từ chối đơn theo quy tắc.
- Cập nhật tình trạng đóng gói.
- Xử lý yêu cầu hủy đơn.
- Quản lý các đơn hoàn trả.
- Xem lịch sử thay đổi đơn.
  Tạo sản phẩm Thêm tên, mô tả, hình ảnh, video
  Phân loại Chọn danh mục, thương hiệu, thuộc tính
  Biến thể Tạo SKU theo màu sắc, kích thước, dung lượng
  Giá bán Thiết lập giá gốc, giá bán, giá theo biến thể
  Chỉnh sửa Cập nhật nội dung, hình ảnh, thông số
  Trạng thái Bản nháp, chờ duyệt, đang bán, tạm ẩn
  Chất lượng Kiểm tra thông tin thiếu, lỗi dữ liệu
  Hiệu suất Số lượt xem, lượt thêm giỏ, lượt mua
  Nội dung SEO sản phẩm, từ khóa, mô tả chuẩn hóa
  Sản phẩm bị từ chối Xem lý do và gửi yêu cầu duyệt lại
  Xóa/lưu trữ Lưu trữ hoặc ngừng kinh doanh sản phẩm
- Tạo voucher.
- Trả lời tin nhắn khách hàng.
- Theo dõi yêu cầu hủy đơn.
- Phản hồi đánh giá.
- Tiếp nhận yêu cầu đổi trả.
- Quản lý hội thoại.

Admin
Quản lý người dùng và quyền hạn

- Khóa, mở khóa tài khoản.
- Xem lịch sử đăng nhập, hành động quản trị.
  Cấu hình hệ thống
- Cấu hình và quản lý tính năng hệ thống.
- Xem tình trạng dịch vụ hệ thống.
  Giám sát và kiểm toán
- Xem dashboard tổng quan toàn sàn.
- Kiểm tra hoạt động bất thường.
- Xem audit logs.
- Phê duyệt các yêu cầu thay đổi quan trọng.
  Quản lý người bán
- Xem danh sách người bán.
- Tiếp nhận đăng ký gian hàng.
- Kiểm tra hồ sơ người bán.
- Duyệt hoặc từ chối đăng ký.
- Theo dõi tình trạng hoạt động của cửa hàng.
- Cảnh báo và xử lý người bán vi phạm.
- Tạm ngưng hoạt động gian hàng.
- Xử lý yêu cầu mở lại cửa hàng.
- Quản lý xếp hạng và mức độ uy tín người bán.
  Quản lý người mua
- Tra cứu tài khoản người mua.
- Kiểm tra trạng thái tài khoản.
- Xem lịch sử hỗ trợ và khiếu nại theo phân quyền.
- Quản lý chính sách khách hàng thân thiết.
- Theo dõi chỉ số khách hàng mới/quay lại.
- Xử lý yêu cầu liên quan đến dữ liệu cá nhân.
  Quản lý danh mục nền tảng
- Tạo, chỉnh sửa danh mục sản phẩm.
- Quản lý danh mục cha – con.
- Quản lý danh sách thương hiệu.
- Quản lý thuộc tính sản phẩm.
- Thiết lập thuộc tính bắt buộc theo danh mục.
- Quản lý đơn vị tính, kích thước, màu sắc chuẩn.
- Thiết lập danh mục hàng cấm/hạn chế theo chính sách.
  Quản lý giao dịch
- Giám sát đơn hàng toàn sàn.
- Xem tỷ lệ đơn thành công, đơn hủy, đơn hoàn.
- Xem danh sách sản phẩm chờ duyệt.
- Kiểm tra tên, mô tả, hình ảnh, danh mục.
- Kiểm tra sản phẩm vi phạm danh mục cấm.
- Phát hiện nội dung spam hoặc trùng lặp.
- Kiểm tra thông tin thương hiệu.
- Duyệt sản phẩm.
- Từ chối sản phẩm kèm lý do.
- Ẩn hoặc gỡ sản phẩm vi phạm.
- Kiểm tra sản phẩm bị báo cáo.
- Xem lịch sử kiểm duyệt.
- Quản lý hàng đợi kiểm duyệt.

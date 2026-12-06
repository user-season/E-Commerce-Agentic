# Bản xem trước luồng Recommendation

Sơ đồ có hai phần, không có tiêu đề chung. Bản này đã được chèn vào Hình 4.5 (trang 107) của báo cáo `rp/Bao_cao_KLTN_Hoa_Xuan_Hoan_recommendation.docx` và slide 25 của `rp/Slide_KLTN_Hoa_Xuan_Hoan_recommendation.pptx`:

- `recommendation-flow-preview.png`: xem nhanh 1920 × 1220 pixel.
- `recommendation-flow.png`: 4800 × 3050 pixel, 300 DPI.
- `recommendation-flow.svg`: vector, nhãn chữ có thể tìm kiếm.
- `recommendation-flow.drawio`: chỉnh sửa khối, nhãn và đường nối.

## Phạm vi

Sơ đồ mô tả cấu hình Docker Compose hiện tại: Recommendation API dùng PostgreSQL metadata riêng và MinIO; tiến trình worker nhận job huấn luyện từ PostgreSQL. Các chế độ local/background cũng tồn tại trong code nhưng không vẽ thành nhánh riêng.

Quản trị viên tạo dataset, tạo job và kích hoạt phiên bản bằng các yêu cầu riêng qua Commerce Backend. Dataset được xuất từ catalog và các dòng hàng có trạng thái shop order DELIVERED, tải theo batch Parquet rồi finalize. Worker tính quan hệ mua cùng và lân cận nội dung TF-IDF/cosine, đánh giá theo thời gian và refit quan hệ mua cùng trên toàn bộ dữ liệu mua của snapshot. Hoàn tất huấn luyện không tự kích hoạt mô hình.

Khi phục vụ, backend lấy seed từ lịch sử DELIVERED của khách được xác thực hoặc từ ID sản phẩm đầu vào. Recommendation dùng artifact của phiên bản active để xếp hạng. Backend đọc lại catalog hiện hành, lọc trạng thái và tồn kho, loại trùng/loại trừ trước khi trả kết quả. Thiếu seed, dịch vụ/model không sẵn sàng hoặc kết quả sau lọc rỗng dẫn tới nhánh phổ biến dự phòng do backend thực hiện. Nhánh này vẫn có thể trả danh sách rỗng nếu không có sản phẩm hợp lệ.

## Nguồn đối chiếu

- `docker-compose.yml`: STORAGE_BACKEND=minio và TRAINING_EXECUTION=worker.
- `ecom-backend/app/modules/recommendation/router.py`, `service.py`, `source_repository.py`: yêu cầu quản trị và xuất snapshot.
- `ecom-recommendation/app/application/datasets.py`: stage, upload, finalize và kiểm tra dataset.
- `ecom-recommendation/app/infrastructure/worker.py`, `metadata_stores.py`: claim job, trạng thái, artifact và deployment.
- `ecom-recommendation/app/infrastructure/trainer.py`, `co_purchase.py`, `content_similarity.py`: tính mô hình và refit.
- `ecom-recommendation/app/application/models.py`, `ranking.py`, `evaluation.py`: active artifact/cache, điểm hybrid và đánh giá.
- `ecom-backend/app/modules/recommendation/recommendation_service.py`: seed, exclusions, hydration và fallback.
- `ecom-frontend/src/lib/api/services/recommendationService.ts`, `ecom-agent/app/infrastructure/backend/catalog.py`: các bên gọi đều qua backend.

Đối chiếu mã nguồn tại HEAD `ffa82f0`, ngày 03/12/2026. GitNexus được gắn với `E-Commerce-Agentic-Mlops`; index chậm 4 commit và truy vấn khái niệm bị lỗi FTS, nên các quan hệ trong hình được kiểm tra trực tiếp trên nguồn hiện tại. Chưa chạy kiểm thử hệ thống cho bản vẽ. Các bản xuất được tạo từ cùng scene; máy không có bộ xuất native draw.io.

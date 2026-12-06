# ERD tổng thể theo mẫu báo cáo

Một sơ đồ duy nhất gồm **45 bảng, 309 thuộc tính, 57 khóa ngoại SQL** và 4 tham chiếu logic Recommendation. Mỗi bảng xuất hiện đúng một lần, có đầy đủ cột; không tạo các bảng lặp chỉ để tham chiếu và không tách thành các trang theo phân hệ.

## Tệp sử dụng

- `database-erd-unified.drawio`: một trang, chỉnh sửa được từng bảng, thuộc tính và đường quan hệ.
- `database-erd-unified.svg`: bản vector, chữ vẫn rõ khi phóng to.
- `database-erd-unified.png`: ảnh 6020 × 4914 pixel, 300 DPI.
- `database-erd-unified.pdf`: một trang khổ A2 ngang để xem hoặc in riêng.
- `schema-from-models.json`: metadata được trích xuất offline từ ORM hiện tại.
- `validation.json`, `drawio-validation.json`: kết quả kiểm tra phạm vi và hình học.
- `report-update.json`: nguồn báo cáo và phạm vi cập nhật.

Báo cáo cập nhật nằm tại `rp/Bao_cao_KLTN_Hoa_Xuan_Hoan_ERD_tong_the.docx`. Cụm 14 hình ERD cũ được thay bằng Hình 4.11 duy nhất trên trang gấp khổ lớn 55 × 47 cm. Các hình tuần tự tiếp theo được đánh số lại từ 4.12 đến 4.29. Các phần mô tả cơ sở dữ liệu và ràng buộc được giữ thành văn bản, không chèn thêm sơ đồ chi tiết.

## Quy ước

Tiêu đề bảng hồng nhạt, thuộc tính xen kẽ trắng–xám, quan hệ chân quạ theo ảnh mẫu. `PK` là khóa chính; `FK` là khóa ngoại; `UQ` chỉ duy nhất một cột; `?` là NULL được phép. Tính duy nhất nhiều cột hoặc có điều kiện không được suy diễn thành quan hệ một–một.

Nét liền là FK SQL. Nét đứt chỉ quan hệ logic của các bản ghi Recommendation, không khẳng định ràng buộc FK. 40 bảng thuộc PostgreSQL thương mại; 5 bảng `recommendation_*` thuộc PostgreSQL metadata riêng. Ký hiệu giao cắt không tạo nút quan hệ.

Nguồn: `ecom-backend/app/db/models.py`, model trong `ecom-backend/app/modules/`, `catalog/embedding_models.py` và `ecom-recommendation/app/infrastructure/metadata_db.py`. Đối chiếu ngày 03/12/2026, không kết nối DB, không sửa schema hay migration. Sơ đồ được bố trí tự động bằng Graphviz có sẵn trong runtime, không cài phụ thuộc mới.

Kiểm tra xác nhận đủ bảng/cột/FK, không có bảng chồng nhau hoặc đường xuyên bảng. Các đường quan hệ vẫn có giao cắt do mật độ của ERD tổng thể. Bản draw.io được kiểm tra XML; các bản xuất dùng cùng tọa độ và chưa được mở bằng draw.io native.

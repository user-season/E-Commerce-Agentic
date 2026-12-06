# ERD cơ sở dữ liệu theo mẫu báo cáo

Bộ sơ đồ được dựng lại theo mẫu người dùng cung cấp: tiêu đề bảng hồng nhạt, các dòng thuộc tính trắng–xám xen kẽ, đường nối vuông góc và quan hệ chân quạ.

## Tệp sử dụng

- `database-erd.drawio`: 14 trang có thể chỉnh sửa, gồm Hình 4.11 và các phần của Hình 4.12–4.20.
- `database-erd.pdf`: bản xem riêng các sơ đồ trên khổ A4 ngang.
- `erd-*.png`: ảnh 300 DPI đã chèn vào báo cáo.
- `erd-*.svg`: bản vector tương ứng.
- `schema-from-models.json`: cấu trúc bảng, cột, khóa và nguồn ORM đã trích xuất.
- `data-dictionary.md`: tên trường, kiểu SQL, NULL, PK, FK, UNIQUE và CHECK.

Bản báo cáo cập nhật: `rp/Bao_cao_KLTN_Hoa_Xuan_Hoan_ERD_moi.docx`. Bản này kế thừa báo cáo đã cập nhật sơ đồ Agent, thay 14 hình ERD và sửa 3 đoạn chú giải. Số hình và bookmark được giữ nguyên. Các ngắt section thừa trong khối ERD được gộp lại, mỗi hình nằm trên trang ngang cùng chú thích và phần giải thích; số trang mục lục được cập nhật bằng Word.

## Phạm vi và kiểm chứng

Đối chiếu ngày 03/12/2026: **40 bảng commerce + 5 bảng Recommendation, 309 cột và 57 khóa ngoại SQL**. Toàn bộ bảng và khóa ngoại đều có trong các hình chi tiết; Hình 4.11 chỉ chọn các thực thể chính. Các bảng có nhãn “tham chiếu” chỉ lặp PK và không phải bảng mới. Có bao gồm `product_embeddings` và migration `0014_pgvector_hybrid_search.py`.

Nguồn dữ liệu là SQLAlchemy metadata của `ecom-backend/app/db/base.py`, các model trong `ecom-backend/app/modules/` và `ecom-recommendation/app/infrastructure/metadata_db.py`. Quá trình trích xuất chạy offline, không mở kết nối DB. Không sửa model, migration hoặc dữ liệu thực tế.

FK có NOT NULL cho đầu cha bắt buộc; FK cho phép NULL có đầu cha tùy chọn. UNIQUE một cột hoặc PK một cột trên FK giới hạn tối đa một bản ghi con. Các khóa ghép và chỉ mục UNIQUE có điều kiện được xét riêng. Năm bảng metadata Recommendation không khai báo ForeignKey SQL; liên kết qua dataset ID, active job và nội dung JSON được vẽ nét đứt.

Kiểm tra cấu trúc xác nhận 0 lỗi, không có khối chồng nhau hoặc đường nối xuyên bảng/nhãn. Một số đường quan hệ giao cắt, đặc biệt ở hình tổng quan; giao điểm không tạo quan hệ mới. Các bản xuất dùng cùng tọa độ với draw.io, chưa kiểm tra bằng bộ xuất native của draw.io.

## Nguồn quy ước đã tra cứu

- [draw.io: Crow’s foot notation for ER diagrams](https://www.drawio.com/docs/tutorials/crows-foot-notation): ký hiệu 0, 1 và nhiều ở đầu quan hệ.
- [PostgreSQL: Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): PK, UNIQUE, FK và hành vi của NULL.

Các nguồn công khai chỉ dùng để đối chiếu ký pháp. Tên bảng, thuộc tính và quan hệ của dự án đều lấy từ source hiện tại. Trạng thái DB đã triển khai chưa được xác minh.

# Kiến trúc hệ thống NAOH

Các bản xuất SVG, PNG và draw.io dùng cùng bố cục. Sơ đồ không có tiêu đề chung.

Bản logo bổ sung Docker ở nhãn mạng Compose; React cho Frontend; Qwen và OpenAI cho hai nhà cung cấp AI; PostgreSQL cho hai cơ sở dữ liệu; MinIO cho Object Storage; FastAPI cạnh tên framework của Backend, Agent và Recommendation API. Hai khối nhà cung cấp AI chỉ giữ logo và tên, đã bỏ mô tả endpoint cùng biến cấu hình.

Toàn bộ 14 đường nối giữ nguyên so với bản trước. Bản có logo được đồng bộ vào Hình 4.1 của `rp/KLTN_Report_chuan_mau.docx` ngày 05/12/2026.

- `naoh-system-architecture.png`: 4200 × 2550 pixel.
- `naoh-system-architecture-preview.png`: bản xem nhanh 2100 × 1275 pixel.
- `naoh-system-architecture.svg`: vector, nhúng logo để xem không cần mạng.
- `naoh-system-architecture.drawio`: bản chỉnh sửa, nhúng các logo SVG.
- `logos/`: các SVG nguồn và `sources.json` chứa URL, phiên bản nguồn và SHA-256.

Nguồn logo: Devicon v2.17.0 (Docker, React, PostgreSQL, FastAPI); Lobe Icons Static SVG v1.91.0 (Qwen, OpenAI); Simple Icons CDN (MinIO). Các logo dùng để nhận diện công nghệ. Máy không có draw.io CLI; PNG được render từ SVG bằng Sharp, với hình học và đường nối đối chiếu với tệp draw.io.

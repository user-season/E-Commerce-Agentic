import { Link } from "react-router";
export default function NotFoundPage() {
  return (
    <main className="container not-found">
      <span className="eyebrow">404 · NAOH SHOP</span>
      <h1>Không tìm thấy trang</h1>
      <Link className="btn btn-dark" to="/">
        Về trang chủ →
      </Link>
    </main>
  );
}

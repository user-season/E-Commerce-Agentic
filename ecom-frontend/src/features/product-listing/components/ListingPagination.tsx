import { ChevronLeft, ChevronRight } from "lucide-react";
export function ListingPagination({
  page,
  pages,
  onChange,
}: {
  page: number;
  pages: number;
  onChange: (page: number) => void;
}) {
  if (pages <= 1) return null;
  const begin = Math.max(1, Math.min(page - 2, pages - 4));
  const numbers = Array.from(
    { length: Math.min(5, pages - begin + 1) },
    (_, i) => begin + i,
  );
  return (
    <nav className="listing-pagination" aria-label="Phân trang">
      <button
        disabled={page === 1}
        onClick={() => onChange(page - 1)}
        aria-label="Trang trước"
      >
        <ChevronLeft size={17} />
      </button>
      {numbers.map((number) => (
        <button
          key={number}
          className={number === page ? "active" : ""}
          aria-current={number === page ? "page" : undefined}
          onClick={() => onChange(number)}
        >
          {number}
        </button>
      ))}
      <button
        disabled={page === pages}
        onClick={() => onChange(page + 1)}
        aria-label="Trang sau"
      >
        <ChevronRight size={17} />
      </button>
    </nav>
  );
}

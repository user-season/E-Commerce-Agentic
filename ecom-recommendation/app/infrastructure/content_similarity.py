"""TF-IDF content neighbors; no HTTP or persistence operations."""

from app.application.ports import Document

DEFAULT_MAX_NEIGHBORS = 100


def compute_content_neighbors(
    catalog: list[Document], *, max_neighbors: int = DEFAULT_MAX_NEIGHBORS,
) -> Document:
    from heapq import nsmallest

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics import pairwise_distances_chunked

    if max_neighbors < 0:
        raise ValueError("max_neighbors must be non-negative")

    product_ids = [str(row["product_id"]) for row in catalog]
    documents = [_document(row) for row in catalog]
    content = {product_id: [] for product_id in product_ids}
    if not documents or max_neighbors == 0:
        return content

    try:
        matrix = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform(documents)
    except ValueError as error:
        if "empty vocabulary" in str(error):
            return content
        raise

    def retain_top_neighbors(distances, start):
        for offset, row_distances in enumerate(distances):
            source_index = start + offset
            source = product_ids[source_index]
            neighbors = nsmallest(
                max_neighbors,
                (
                    {"product_id": product_ids[candidate_index], "similarity": float(1 - distance)}
                    for candidate_index, distance in enumerate(row_distances)
                    if candidate_index != source_index and distance < 1
                ),
                key=lambda row: (-float(row["similarity"]), str(row["product_id"])),
            )
            content[source] = neighbors

    for _ in pairwise_distances_chunked(
        matrix, metric="cosine", reduce_func=retain_top_neighbors, working_memory=64,
    ):
        pass
    return content


def _document(row: Document) -> str:
    name = str(row.get("name") or "").strip()
    description = str(row.get("description") or "").strip()
    brand = str(row.get("brand_name") or "").strip()
    categories = [str(item).strip() for item in row.get("category_path", []) if str(item).strip()]
    attributes = [
        f"{key} {value}".strip()
        for key, value in sorted(row.get("attributes", {}).items())
        if str(key).strip() or str(value).strip()
    ]
    parts: list[str] = []
    if name:
        parts.extend([name, name, name])
    if brand:
        parts.extend([brand, brand])
    if categories:
        parts.extend(categories * 2)
    if attributes:
        parts.extend(attributes * 2)
    if description:
        parts.append(description)
    return " ".join(parts).casefold()

"""TF-IDF content neighbors; no HTTP or persistence operations."""

from app.application.ports import Document


def compute_content_neighbors(catalog: list[Document]) -> Document:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    product_ids = [str(row["product_id"]) for row in catalog]
    documents = [_document(row) for row in catalog]
    content = {}
    if documents:
        matrix = TfidfVectorizer().fit_transform(documents)
        similarities = cosine_similarity(matrix)
        for index, source in enumerate(product_ids):
            neighbors = [
                {"product_id": product_ids[candidate_index], "similarity": float(score)}
                for candidate_index, score in enumerate(similarities[index])
                if candidate_index != index and score > 0
            ]
            content[source] = sorted(
                neighbors, key=lambda row: (-float(row["similarity"]), str(row["product_id"]))
            )
    return content


def _document(row: Document) -> str:
    parts = [row.get("name", ""), row.get("description") or "", row.get("brand_name") or ""]
    parts.extend(row.get("category_path", []))
    parts.extend(f"{key} {value}" for key, value in sorted(row.get("attributes", {}).items()))
    return " ".join(str(part) for part in parts if part).casefold()

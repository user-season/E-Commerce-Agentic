from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from recommender.domain import Dataset, Interaction, Product


def uid(number: int) -> str:
    return str(UUID(int=number))


@pytest.fixture
def dataset():
    now = datetime.now(UTC)
    return Dataset(
        products=(
            Product(uid(1), "Bàn phím cơ", "Bàn phím chơi game", "Máy tính"),
            Product(uid(2), "Bàn phím không dây", "Bàn phím máy tính", "Máy tính"),
            Product(uid(3), "Giày thể thao", "Giày chạy bộ", "Thời trang"),
            Product(uid(4), "Áo thể thao", "Áo chạy bộ", "Thời trang"),
        ),
        interactions=(
            Interaction(uid(100), uid(1), now - timedelta(days=4)),
            Interaction(uid(101), uid(3), now - timedelta(days=3)),
            Interaction(uid(100), uid(2), now - timedelta(days=1)),
            Interaction(uid(101), uid(4), now - timedelta(hours=1)),
        ),
        captured_at=now,
    )

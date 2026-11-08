from dataclasses import replace

import pytest

from recommender.domain import Dataset
from recommender.model import ContentModel


def test_similar_prefers_related_content_and_excludes_seed(dataset):
    model = ContentModel.fit(dataset, "v1")
    seed, match, *_ = model.product_ids
    result = model.similar(seed, 3)
    assert result.items[0].product_id == match
    assert seed not in {item.product_id for item in result.items}


def test_unknown_user_gets_popularity_and_exclusions(dataset):
    model = ContentModel.fit(dataset, "v1")
    excluded = frozenset([model.product_ids[0]])
    result = model.recommend(None, 100, excluded)
    assert result.strategy == "popularity"
    assert len(result.items) == 3
    assert not excluded.intersection(item.product_id for item in result.items)
    assert model.recommend("unknown", 100, excluded) == result


def test_personalized_excludes_seen_items(dataset):
    model = ContentModel.fit(dataset, "v1")
    user = dataset.interactions[0].user_id
    result = model.recommend(user, 10)
    assert result.strategy == "content_based"
    assert not set(model.histories[user]).intersection(item.product_id for item in result.items)


def test_no_signals_has_deterministic_order(dataset):
    model = ContentModel.fit(replace(dataset, interactions=()), "v1")
    assert [i.product_id for i in model.recommend(None, 2).items] == list(model.product_ids[:2])
    assert not model.recommend(None, 2, frozenset(model.product_ids)).items


def test_training_and_prediction_guards(dataset):
    with pytest.raises(ValueError, match="empty"):
        ContentModel.fit(Dataset((), (), dataset.captured_at), "v1")
    model = ContentModel.fit(dataset, "v1")
    with pytest.raises(KeyError):
        model.similar("unknown", 10)
    with pytest.raises(ValueError):
        model.recommend(None, 0)


def test_training_is_independent_of_input_order(dataset):
    model = ContentModel.fit(dataset, "v1")
    reversed_model = ContentModel.fit(
        replace(
            dataset,
            products=tuple(reversed(dataset.products)),
            interactions=tuple(reversed(dataset.interactions)),
        ),
        "v1",
    )
    assert model.recommend(None, 4) == reversed_model.recommend(None, 4)

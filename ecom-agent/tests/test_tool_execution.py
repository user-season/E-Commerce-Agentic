import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.application.tool_execution import run_tool_batch
from app.application.tool_registry import ToolContext, ToolRegistry, ToolSpec
from app.domain.catalog import ProductCard, ShopCard
from app.domain.chat import ConversationState, RecentItem
from app.infrastructure.catalog_client import CatalogNotFound
from app.infrastructure.telemetry import TurnTrace


class FakeCatalog:
    pass


def _trace() -> TurnTrace:
    return TurnTrace(conversation_id="conversation", prompt_version="test", model="test-model")


def test_parallel_tool_batch_runs_concurrently_and_merges_independent_state_updates():
    async def run():
        product_id = uuid4()
        shop_id = uuid4()
        active = 0
        max_active = 0

        async def enter_tool():
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            await asyncio.sleep(0.01)

        async def get_product(args, ctx):
            nonlocal active
            await enter_tool()
            ctx.state = ctx.state.model_copy(update={
                "recent_products": [RecentItem(id=product_id, name="Phone")],
                "result_ids": [product_id],
            })
            ctx.products[product_id] = ProductCard(
                id=product_id,
                name="Phone",
                slug="phone",
                category_id=uuid4(),
                min_price=100,
                average_rating=4.5,
                review_count=1,
                sold_count=2,
                thumbnail_url=None,
                selected_variant={},
            )
            active -= 1
            return "product-result"

        async def get_shop(args, ctx):
            nonlocal active
            await enter_tool()
            ctx.state = ctx.state.model_copy(update={"active_shop_id": shop_id})
            ctx.shops[shop_id] = ShopCard(
                id=shop_id, name="Shop", slug="shop", status="active",
            )
            active -= 1
            return "shop-result"

        registry = ToolRegistry([
            ToolSpec(name="get_product", description="Product", handler=get_product),
            ToolSpec(name="get_shop", description="Shop", handler=get_shop),
        ])
        original_shop = RecentItem(id=uuid4(), name="Recent shop")
        ctx = ToolContext(
            catalog=FakeCatalog(),
            state=ConversationState(recent_shops=[original_shop]),
        )
        calls = [
            SimpleNamespace(name="get_product", arguments="{}", call_id="product-call"),
            SimpleNamespace(name="get_shop", arguments="{}", call_id="shop-call"),
        ]

        outputs, tools_used, error_count = await run_tool_batch(
            calls, ctx, _trace(), registry=registry,
        )

        assert max_active == 2
        assert tools_used == ["get_product", "get_shop"]
        assert error_count == 0
        assert [output["call_id"] for output in outputs] == ["product-call", "shop-call"]
        assert ctx.state.active_shop_id == shop_id
        assert ctx.state.recent_products == [RecentItem(id=product_id, name="Phone")]
        assert ctx.state.result_ids == [product_id]
        assert ctx.state.recent_shops == [original_shop]
        assert product_id in ctx.products
        assert shop_id in ctx.shops

    asyncio.run(run())


def test_parallel_tool_batch_returns_handled_errors_and_records_trace():
    async def run():
        async def fail(args, ctx):
            raise CatalogNotFound("Product not found")

        async def succeed(args, ctx):
            return "ok"

        registry = ToolRegistry([
            ToolSpec(name="missing", description="Missing", handler=fail),
            ToolSpec(name="ok", description="OK", handler=succeed),
        ])
        trace = _trace()
        calls = [
            SimpleNamespace(name="missing", arguments="{}", call_id="missing-call"),
            SimpleNamespace(name="ok", arguments="{}", call_id="ok-call"),
        ]

        outputs, tools_used, error_count = await run_tool_batch(
            calls,
            ToolContext(catalog=FakeCatalog(), state=ConversationState()),
            trace,
            registry=registry,
        )

        assert tools_used == ["missing", "ok"]
        assert error_count == 1
        assert json.loads(outputs[0]["output"]) == {
            "error": "not_found", "message": "Product not found",
        }
        assert outputs[1]["output"] == "ok"
        assert [span.status for span in trace.spans] == ["error", "ok"]
        assert [call.status for call in trace.tool_call_details] == ["error", "ok"]

    asyncio.run(run())


def test_parallel_tool_batch_propagates_unexpected_handler_exceptions():
    async def run():
        async def fail(args, ctx):
            raise RuntimeError("unexpected handler failure")

        async def succeed(args, ctx):
            return "ok"

        registry = ToolRegistry([
            ToolSpec(name="fail", description="Fail", handler=fail),
            ToolSpec(name="ok", description="OK", handler=succeed),
        ])
        calls = [
            SimpleNamespace(name="fail", arguments="{}", call_id="fail-call"),
            SimpleNamespace(name="ok", arguments="{}", call_id="ok-call"),
        ]

        with pytest.raises(RuntimeError, match="unexpected handler failure"):
            await run_tool_batch(
                calls,
                ToolContext(catalog=FakeCatalog(), state=ConversationState()),
                _trace(),
                registry=registry,
            )

    asyncio.run(run())

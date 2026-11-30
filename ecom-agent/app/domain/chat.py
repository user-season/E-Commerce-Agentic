from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.actions import PendingAction
from app.domain.catalog import ProductCard, SearchProductsArgs, ShopCard

ChatMode = Literal["customer", "seller", "admin", "guest"]


class PageContext(BaseModel):
    """Lightweight UI route context sent from the storefront/dashboard."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    pathname: str = Field(default="/", max_length=200)
    product_id: UUID | None = None
    shop_id: UUID | None = None
    order_id: UUID | None = None


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    mode: ChatMode = "customer"
    page_context: PageContext | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("message must not be blank")
        return value


class GuestChatRequest(BaseModel):
    """Stateless/ephemeral guest chat request using public catalog & policy tools only."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(min_length=1, max_length=2000)
    history: list["StoredMessage"] = Field(default_factory=list, max_length=10)
    page_context: PageContext | None = None

    @field_validator("message")
    @classmethod
    def guest_message_must_not_be_blank(cls, value: str) -> str:
        if not value:
            raise ValueError("message must not be blank")
        return value


class RecentItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str = Field(min_length=1, max_length=255)


class ConversationState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: SearchProductsArgs = Field(default_factory=SearchProductsArgs)
    result_ids: list[UUID] = Field(default_factory=list, max_length=20)
    recent_products: list[RecentItem] = Field(default_factory=list, max_length=20)
    recent_shops: list[RecentItem] = Field(default_factory=list, max_length=20)
    selected_product_id: UUID | None = None
    selected_variant_id: UUID | None = None
    pending_clarification: str | None = Field(default=None, max_length=300)
    active_shop_id: UUID | None = None
    recent_seller_products: list[RecentItem] = Field(default_factory=list, max_length=20)
    recent_seller_orders: list[RecentItem] = Field(default_factory=list, max_length=20)

    def model_filters(self) -> dict[str, Any]:
        return self.filters.model_dump(mode="json", exclude_none=True)

    def prompt_context(self) -> dict[str, Any]:
        context: dict[str, Any] = {"filters": self.model_filters()}
        if self.recent_products:
            context["recent_products"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_products, 1)
            ]
        if self.recent_shops:
            context["recent_shops"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_shops, 1)
            ]
        if self.selected_product_id is not None:
            context["selected_product_id"] = str(self.selected_product_id)
        if self.selected_variant_id is not None:
            context["selected_variant_id"] = str(self.selected_variant_id)
        if self.pending_clarification:
            context["pending_clarification"] = self.pending_clarification
        if self.active_shop_id is not None:
            context["active_shop_id"] = str(self.active_shop_id)
        if self.recent_seller_products:
            context["recent_seller_products"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_seller_products, 1)
            ]
        if self.recent_seller_orders:
            context["recent_seller_orders"] = [
                {"position": index, "id": str(item.id), "name": item.name}
                for index, item in enumerate(self.recent_seller_orders, 1)
            ]
        return context

    def merge_filters(
        self,
        updates: dict[str, Any],
        clear_fields: set[str] | frozenset[str] = frozenset(),
        *,
        reset_all: bool = False,
        reset_page_on_filter_change: bool = False,
    ) -> "ConversationState":
        filter_fields = set(SearchProductsArgs.model_fields) - {"sort", "page", "page_size"}
        if set(updates) - set(SearchProductsArgs.model_fields) or clear_fields - filter_fields:
            raise ValueError("Invalid filter update field")
        if {key for key, value in updates.items() if value is not None} & clear_fields:
            raise ValueError("A filter cannot be set and cleared in the same update")
        base_filters = SearchProductsArgs() if reset_all else self.filters
        data = base_filters.model_dump(exclude_unset=False)
        non_null_updates = {key: value for key, value in updates.items() if value is not None}
        changed_query_field = reset_all or bool(clear_fields) or any(
            key in filter_fields or key == "sort" for key in non_null_updates
        )
        data.update(non_null_updates)
        data.update({key: None for key in clear_fields})
        if reset_page_on_filter_change and changed_query_field and "page" not in non_null_updates:
            data["page"] = 1
        return self.model_copy(update={"filters": SearchProductsArgs.model_validate(data)})

    def merge_from(
        self,
        base: "ConversationState",
        updated: "ConversationState",
    ) -> "ConversationState":
        """Apply every field changed between `base` and `updated` onto `self`."""
        changes: dict[str, Any] = {}
        for field_name in type(self).model_fields:
            new_val = getattr(updated, field_name)
            if new_val != getattr(base, field_name):
                changes[field_name] = new_val
        # Keep paired fields consistent when a primary pointer changes in a parallel branch.
        if "selected_product_id" in changes and "selected_variant_id" not in changes:
            changes["selected_variant_id"] = updated.selected_variant_id
        if "recent_products" in changes and "result_ids" not in changes:
            changes["result_ids"] = updated.result_ids
        return self.model_copy(update=changes) if changes else self


class ChatResponse(BaseModel):
    conversation_id: UUID
    mode: ChatMode = "customer"
    trace_id: str | None = None
    answer: str
    products: list[ProductCard] = Field(default_factory=list)
    shops: list[ShopCard] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    clarification: str | None = None
    comparison: list[dict[str, Any]] = Field(default_factory=list)
    pending_action: PendingAction | None = None


class StoredMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: str | None = None


class ConversationSummary(BaseModel):
    id: UUID
    mode: ChatMode = "customer"
    title: str
    message_count: int
    created_at: str
    updated_at: str


class ConversationDetail(BaseModel):
    id: UUID
    mode: ChatMode = "customer"
    messages: list[StoredMessage] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    created_at: str

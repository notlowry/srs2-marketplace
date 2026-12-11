"""Публичные response DTO. Данные и денежные строки сохраняют исходный wire format."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi.routing import APIRoute
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Money = Annotated[str, Field(pattern=r'^-?\d+\.\d{2}$', examples=['15000.00'])]
PaymentStatus = Literal['pending', 'requires_action', 'succeeded', 'failed', 'refunded', 'blocked']
OrderStatus = Literal['pending', 'paid', 'assembling', 'shipped', 'delivered', 'failed', 'cancelled', 'refunded']
ItemStatus = Literal['pending', 'paid', 'assembling', 'shipped', 'delivered', 'cancelled', 'refunded']


class DTO(BaseModel):
    model_config = ConfigDict(extra='forbid')


class UserView(DTO):
    id: UUID
    email: str
    role: Literal['customer', 'merchant', 'admin']
    status: Literal['active', 'provisioning', 'blocked']


class SessionView(DTO):
    access_token: str
    refresh_token: str
    token_type: Literal['bearer']
    user: UserView


class AddressView(DTO):
    id: UUID
    user_id: UUID
    city: str
    street: str
    house: str
    apartment: str | None
    postal_code: str | None
    is_default: bool


class ProductRow(DTO):
    id: UUID
    merchant_id: UUID
    category_id: int
    title: str
    description: str | None
    price: Money
    status: Literal['draft', 'active', 'archived', 'blocked']
    rating_avg: Money
    reviews_count: int
    created_at: AwareDatetime
    updated_at: AwareDatetime | None


class ImageView(DTO):
    url: str
    sort_order: int


class ProductView(ProductRow):
    commission_rate: Money
    images: list[ImageView]
    attributes: dict[str, str]


class CachedProductView(ProductView):
    cache: Literal['hit', 'miss']


class ProductPage(DTO):
    items: list[ProductView]
    total: int
    limit: int
    offset: int
    search_backend: Literal['elasticsearch', 'postgres_fallback']
    cache: Literal['hit', 'miss']


class ReviewView(DTO):
    id: UUID
    product_id: UUID
    user_id: UUID
    order_item_id: UUID
    rating: Annotated[int, Field(ge=1, le=5)]
    comment: str | None
    status: Literal['visible', 'hidden']
    created_at: AwareDatetime


class CartItemView(DTO):
    id: UUID
    cart_id: UUID
    product_id: UUID
    quantity: Annotated[int, Field(gt=0)]


class CartView(DTO):
    id: UUID
    user_id: UUID
    updated_at: AwareDatetime
    items: list[CartItemView]


class OrderItemView(DTO):
    id: UUID
    order_id: UUID
    product_id: UUID
    merchant_id: UUID
    product_title: str
    quantity: Annotated[int, Field(gt=0)]
    price_at_purchase: Money
    commission_rate: Money
    item_status: ItemStatus


class HistoryView(DTO):
    id: UUID
    order_id: UUID
    status: OrderStatus
    changed_by: UUID | None
    comment: str | None
    changed_at: AwareDatetime


class OrderView(DTO):
    id: UUID
    customer_id: UUID
    total_amount: Money
    currency: str
    status: OrderStatus
    delivery_method: Literal['courier', 'pickup']
    shipping_address: AddressView
    idempotency_key: str
    created_at: AwareDatetime
    updated_at: AwareDatetime | None
    items: list[OrderItemView]
    history: list[HistoryView]


class IntentView(DTO):
    id: UUID
    order_id: UUID
    status: PaymentStatus
    amount: Money
    currency: str
    challenge_url: str
    challenge_id: UUID
    methods: list[Literal['mock_tok_success', 'mock_alt_success', 'mock_tok_fail', 'mock_tok_fraud']]


class PaymentResult(DTO):
    id: UUID
    status: PaymentStatus
    duplicate: bool = False


class InventoryView(DTO):
    id: UUID
    product_id: UUID
    stock_quantity: int
    reserved_quantity: int
    updated_at: AwareDatetime


class FulfillmentView(DTO):
    order_id: UUID
    item_status: Literal['assembling', 'shipped']
    shipment_id: UUID | None


class MerchantOrders(DTO):
    items: list[OrderItemView]


class TransactionView(DTO):
    id: UUID
    merchant_id: UUID
    payment_id: UUID | None
    order_item_id: UUID | None
    type: Literal['gross', 'commission', 'refund', 'payout', 'payout_reversal']
    amount: Money
    status: Literal['posted', 'pending', 'failed']
    created_at: AwareDatetime


class LedgerView(DTO):
    items: list[TransactionView]
    balance: Money
    currency: str


class PayoutView(DTO):
    id: UUID
    merchant_id: UUID
    amount: Money
    iban_masked: str
    status: Literal['pending', 'processing', 'succeeded', 'failed']
    requested_at: AwareDatetime
    processed_at: AwareDatetime | None


class DocumentView(DTO):
    id: UUID
    merchant_id: UUID
    doc_type: str
    file_url: str
    status: Literal['pending', 'approved', 'rejected']
    reviewed_by: UUID | None
    created_at: AwareDatetime


class MerchantView(DTO):
    id: UUID
    user_id: UUID
    store_name: str
    legal_name: str
    bin_iin: str
    status: Literal['pending', 'active', 'rejected']
    verified_by: UUID | None
    verified_at: AwareDatetime | None
    created_at: AwareDatetime


class MerchantQueueView(MerchantView):
    documents: list[DocumentView]


class WebhookView(DTO):
    id: UUID
    url: str
    is_active: bool


class CategoryView(DTO):
    id: int
    name: str
    parent_id: int | None
    commission_rate: Money


class FraudView(DTO):
    id: UUID
    payment_id: UUID | None
    user_id: UUID | None
    rule: str
    score: int
    status: Literal['open', 'resolved', 'blocked']
    resolved_by: UUID | None
    created_at: AwareDatetime


class DeliveryResult(DTO):
    status: Literal['delivered']
    duplicate: bool = False

class AvailabilityView(DTO):
    available_quantity: int

class StoreView(DTO):
    id: UUID
    store_name: str
    status: Literal['pending', 'active', 'rejected']


class ErrorView(DTO):
    detail: str
    trace_id: UUID | None = None


class ValidationIssue(BaseModel):
    loc: list[str | int]
    msg: str
    type: str
    input: object = None
    ctx: dict | None = None


class ValidationErrorView(DTO):
    detail: str | list[ValidationIssue]
    trace_id: UUID | None = None


MODELS = dict(
    categories=list[CategoryView], product_reviews=list[ReviewView], availability=AvailabilityView,
    public_store=StoreView, merchant_profile=MerchantView, merchant_documents=list[DocumentView],
    merchant_products=list[ProductView], inventory_get=InventoryView,
    admin_products=list[ProductView], admin_reviews=list[ReviewView],
    register=UserView, login=SessionView, refresh=SessionView,
    products=ProductPage, product_get=CachedProductView,
    product_create=ProductView, product_patch=ProductView, review=ReviewView,
    cart_get=CartView, address_add=AddressView, addresses=list[AddressView],
    cart_add=CartItemView, cart_patch=CartItemView, cart_delete=CartItemView,
    checkout=OrderView, orders=list[OrderView], order_get=OrderView,
    intent=IntentView, payment_webhook=PaymentResult, stock=InventoryView,
    confirm=FulfillmentView, transactions=LedgerView, payout=PayoutView,
    document=DocumentView, merchant_orders=MerchantOrders, webhook=WebhookView,
    approve=MerchantView, block_product=ProductRow, commission=CategoryView,
    block_user=UserView, fraud_alerts=list[FraudView], fraud_resolve=FraudView,
    hide=ReviewView, pending=list[MerchantQueueView], challenge=PaymentResult,
    dispatch=FulfillmentView, deliver=DeliveryResult, delivery_webhook=DeliveryResult,
)


class ContractRoute(APIRoute):
    def __init__(self, *args, **kwargs):
        name = kwargs['endpoint'].__name__
        if name in MODELS:
            kwargs['response_model'] = MODELS[name]
        responses = dict(kwargs.get('responses') or {})
        for status in (400, 401, 403, 404, 409, 413, 422, 429, 503):
            responses.setdefault(status, dict(model=ValidationErrorView if status == 422 else ErrorView,
                                              description='Ошибка проверки или обработки запроса'))
        kwargs['responses'] = responses
        super().__init__(*args, **kwargs)


EXPORT_RESPONSES = {200: dict(description='Файл проводок; формат задаёт query format', content={
    'text/csv': {'schema': {'type': 'string', 'format': 'binary'}},
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': {'schema': {'type': 'string', 'format': 'binary'}},
}, headers={'Content-Disposition': {'schema': {'type': 'string'}, 'description': 'attachment; filename="transactions.csv|xlsx"'}})}

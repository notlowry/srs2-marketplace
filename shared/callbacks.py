"""Строгая проверка callback ПОСЛЕ HMAC по неизменённому raw body."""
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from shared.core import Error


class BankCallback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event_id: UUID
    payment_id: UUID
    order_id: UUID
    amount: Annotated[str, Field(pattern=r'^\d+\.\d{2}$')]
    currency: Literal['KZT']
    rrn: str
    status: Literal['succeeded', 'failed']
    card_token: Literal['mock_tok_success', 'mock_alt_success', 'mock_tok_fail', 'mock_tok_fraud']
    last4: Annotated[str, Field(pattern=r'^\d{4}$')]
    failure_reason: str | None


class LogisticsCallback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event_id: UUID
    shipment_id: UUID
    order_id: UUID
    merchant_id: UUID


def parse_callback(model, raw):
    try:
        return model.model_validate_json(raw).model_dump(mode='json')
    except ValidationError:
        raise Error(422, 'Неверная структура callback')


def callback_docs(model):
    return dict(requestBody=dict(required=True, content={'application/json': {
        'schema': model.model_json_schema()}}), parameters=[
        dict(name='X-Timestamp', **{'in': 'header'}, required=True,
             schema={'type': 'string', 'pattern': '^\d+$'}, description='Unix seconds; окно подписи 300 секунд'),
        dict(name='X-Signature', **{'in': 'header'}, required=True,
             schema={'type': 'string'}, description='HMAC-SHA256(secret, timestamp + "." + raw body), hex'),
    ])

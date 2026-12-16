from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class Receipt(BaseModel):
    merchant_name: str
    transaction_date: date
    total: Decimal
    currency: str
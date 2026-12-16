from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class Invoice(BaseModel):
    invoice_number: str
    vendor_name: str
    issue_date: date
    total: Decimal
    currency: str
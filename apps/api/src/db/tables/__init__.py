"""Every table module, imported here so Base.metadata is complete for Alembic."""

from db.tables.ai_settings import AiSettings
from db.tables.ai_usage import AiUsage
from db.tables.auth_session import AuthSession
from db.tables.category import OwnCategory
from db.tables.exchange_rate import ExchangeRate
from db.tables.merchant import Merchant
from db.tables.merchant_descriptor import MerchantDescriptor
from db.tables.merchant_rule import MerchantRule
from db.tables.payment_method import PaymentMethod
from db.tables.transaction import Transaction
from db.tables.user import User

__all__ = [
    "AiSettings",
    "AiUsage",
    "AuthSession",
    "ExchangeRate",
    "Merchant",
    "MerchantDescriptor",
    "MerchantRule",
    "OwnCategory",
    "PaymentMethod",
    "Transaction",
    "User",
]

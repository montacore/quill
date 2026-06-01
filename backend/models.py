"""All Pydantic models for the Quill API."""
from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import List, Optional
from datetime import datetime, timezone


# Branding constants (Pro/Team monetization)
LOGO_MAX_BYTES = 500 * 1024  # 500KB raw cap on Base64 data URLs
ALLOWED_THEMES = {"mono", "atelier", "manuscript", "modernist"}


# ============================================================
# Domain models
# ============================================================
class NotificationPrefs(BaseModel):
    """Creator-controlled toggles for outbound email notifications.

    All default to True — Quill is a fintech app and money-movement
    receipts are expected by both creators and their clients.
    """
    payment_received: bool = True   # creator gets "money in" email on paid invoice
    client_receipts: bool = True    # client gets payment receipt email
    split_scheduled: bool = True    # collaborators get split-scheduled email


class User(BaseModel):
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    business_name: Optional[str] = None
    country: Optional[str] = "US"
    kyc_status: str = "pending"  # pending | verified | rejected
    default_currency: str = "USD"
    crypto_address: Optional[str] = None
    subscription_tier: str = "free"  # free | pro | team
    subscription_interval: Optional[str] = None  # monthly | annual
    subscription_status: Optional[str] = None  # active | canceled | None
    subscription_chain: Optional[str] = None  # btc | eth (the chain last paid on)
    subscription_current_period_end: Optional[str] = None
    subscription_started_at: Optional[str] = None
    notification_prefs: NotificationPrefs = Field(default_factory=NotificationPrefs)
    onboarding_dismissed: bool = False
    # --- Branding (Pro/Team monetization features) ---
    tax_id: Optional[str] = None              # Free-form tax / EIN / VAT id rendered on invoices
    brand_color: Optional[str] = None         # Hex accent color (#RRGGBB) for invoice + public page
    logo_url: Optional[str] = None            # Base64 data URL, capped at 500KB raw
    invoice_theme: str = "mono"               # mono | atelier | manuscript | modernist
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class InvoiceItem(BaseModel):
    description: str
    quantity: float = 1
    unit_price: float = 0.0


class Invoice(BaseModel):
    invoice_id: str
    user_id: str
    number: str
    client_name: str
    client_email: EmailStr
    items: List[InvoiceItem]
    currency: str = "USD"
    tax_percent: float = 0.0
    notes: Optional[str] = ""
    due_date: Optional[str] = None
    status: str = "draft"  # draft | sent | pending_confirmation | paid | overdue | cancelled
    subtotal: float = 0.0
    tax_amount: float = 0.0
    total: float = 0.0
    sent_at: Optional[datetime] = None
    payment_sent_at: Optional[datetime] = None
    payment_tx_hash: Optional[str] = None
    paid_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Collaborator(BaseModel):
    split_id: str
    user_id: str
    name: str
    email: EmailStr
    role: Optional[str] = "Collaborator"
    percent: float
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Payout(BaseModel):
    payout_id: str
    user_id: str
    amount: float
    currency: str
    method: str  # bank | crypto | wallet
    rail: str  # ach | wire | usdc | usdt
    status: str = "pending"  # pending | processing | completed | failed
    fee: float = 0.0
    destination: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlatformConnection(BaseModel):
    user_id: str
    platform: str  # youtube | twitch | patreon
    connected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    handle: Optional[str] = None
    last_synced_at: Optional[datetime] = None


# ============================================================
# Request payloads
# ============================================================
class ProfileUpdate(BaseModel):
    business_name: Optional[str] = None
    country: Optional[str] = None
    default_currency: Optional[str] = None
    crypto_address: Optional[str] = None
    kyc_status: Optional[str] = None
    notification_prefs: Optional[NotificationPrefs] = None
    # Branding (Pro/Team monetization)
    tax_id: Optional[str] = None
    brand_color: Optional[str] = None
    logo_url: Optional[str] = None
    invoice_theme: Optional[str] = None


class InvoiceCreate(BaseModel):
    client_name: str
    client_email: EmailStr
    items: List[InvoiceItem]
    currency: str = "USD"
    tax_percent: float = 0.0
    notes: Optional[str] = ""
    due_date: Optional[str] = None


class MarkSentRequest(BaseModel):
    tx_hash: Optional[str] = None


class SplitCreate(BaseModel):
    name: str
    email: EmailStr
    role: Optional[str] = "Collaborator"
    percent: float


class PayoutRequest(BaseModel):
    amount: float
    currency: str = "USD"
    method: str = "bank"  # bank | crypto
    rail: str = "ach"  # ach | wire | usdc | usdt
    destination: Optional[str] = None


class ConnectPlatform(BaseModel):
    platform: str
    handle: Optional[str] = None

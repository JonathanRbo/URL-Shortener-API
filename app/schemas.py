from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, HttpUrl


# ─── Auth ────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ─── URLs ────────────────────────────────────────────────────────────────────

class URLCreate(BaseModel):
    original_url: HttpUrl
    title: Optional[str] = None
    custom_code: Optional[str] = None
    expires_at: Optional[datetime] = None


class URLOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_url: str
    short_code: str
    title: Optional[str] = None
    is_active: bool
    expires_at: Optional[datetime] = None
    created_at: datetime
    total_clicks: int = 0


class URLUpdate(BaseModel):
    title: Optional[str] = None
    is_active: Optional[bool] = None


# ─── Analytics ───────────────────────────────────────────────────────────────

class VisitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ip_address: Optional[str] = None
    referer: Optional[str] = None
    created_at: datetime


class ClicksByDay(BaseModel):
    date: str
    count: int


class TopReferer(BaseModel):
    referer: str
    count: int


class AnalyticsOut(BaseModel):
    url_id: int
    short_code: str
    original_url: str
    total_clicks: int
    unique_ips: int
    clicks_by_day: List[ClicksByDay]
    top_referers: List[TopReferer]
    recent_visits: List[VisitOut]

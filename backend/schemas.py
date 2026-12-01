import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from core.sources import SOURCE_IDS

Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=320,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


# ---------- auth / users ----------
class UserCreate(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    role: Literal["user", "admin"]
    is_active: bool
    created_at: datetime


class UserAdminOut(UserOut):
    total_jobs: int = 0
    total_records: int = 0
    avg_quality: Optional[float] = None


class UserUpdate(BaseModel):
    role: Optional[Literal["user", "admin"]] = None
    is_active: Optional[bool] = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- jobs ----------
class LocationParams(BaseModel):
    country: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=150)
    postal_code: Optional[str] = Field(None, max_length=32)
    radius_km: Optional[float] = Field(None, ge=0, le=20000)


class CategoryParams(BaseModel):
    category: Optional[str] = Field(None, max_length=255)
    sub_category: Optional[str] = Field(None, max_length=255)
    keywords: list[str] = Field(default_factory=list, max_length=25)
    exclude_keywords: list[str] = Field(default_factory=list, max_length=25)


class ExtraFactors(BaseModel):
    max_results: int = Field(100, ge=1, le=5000)
    max_pages: int = Field(5, ge=1, le=200)
    depth: int = Field(1, ge=1, le=3)
    date_posted: Optional[Literal["any", "24h", "7d", "30d"]] = "any"
    min_rating: Optional[float] = Field(None, ge=0)
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    render_js: bool = False
    request_delay_seconds: float = Field(1.0, ge=0, le=30)
    start_url: Optional[str] = Field(None, max_length=2048)
    selectors: Optional[dict[str, str]] = None
    filters: dict[str, Any] = Field(default_factory=dict)  # free-form JSONB filters


class JobCreate(BaseModel):
    name: Optional[str] = Field(None, max_length=200)
    source: str = "books_toscrape"
    location: LocationParams = Field(default_factory=LocationParams)
    category: CategoryParams = Field(default_factory=CategoryParams)
    extra: ExtraFactors = Field(default_factory=ExtraFactors)

    @field_validator("source")
    @classmethod
    def _known_source(cls, v: str) -> str:
        if v not in SOURCE_IDS:
            raise ValueError(f"Unknown source '{v}'. Choose one of: {', '.join(sorted(SOURCE_IDS))}")
        return v


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    owner_email: Optional[str] = None
    name: Optional[str] = None
    source: str
    status: Literal["pending", "running", "completed", "failed"]
    location_params: dict[str, Any]
    category_params: dict[str, Any]
    extra_factors: dict[str, Any]
    records_found: int
    progress: int
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_log: Optional[str] = None


# ---------- entities ----------
class EntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    job_id: Optional[uuid.UUID] = None
    user_id: uuid.UUID
    owner_email: Optional[str] = None
    title: str
    category: Optional[str] = None
    sub_category: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    price_numeric: Optional[float] = None
    currency: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    website_url: Optional[str] = None
    source_url: Optional[str] = None
    raw_attributes: dict[str, Any] = Field(default_factory=dict)
    content_hash: str
    data_quality_score: float
    scraped_at: datetime
    is_imported: bool


class EntityPage(BaseModel):
    items: list[EntityOut]
    total: int
    page: int
    page_size: int


class EntityUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=512)
    category: Optional[str] = Field(None, max_length=255)
    sub_category: Optional[str] = Field(None, max_length=255)
    country: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=150)
    postal_code: Optional[str] = Field(None, max_length=32)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    rating: Optional[float] = Field(None, ge=0)
    review_count: Optional[int] = Field(None, ge=0)
    price_numeric: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=8)
    contact_email: Optional[str] = Field(None, max_length=320)
    contact_phone: Optional[str] = Field(None, max_length=64)
    website_url: Optional[str] = None
    source_url: Optional[str] = None


class BulkDelete(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=5000)


class Facets(BaseModel):
    categories: list[str]
    countries: list[str]
    cities: list[str]


class ImportRowError(BaseModel):
    row: int
    errors: list[str]


class ImportReport(BaseModel):
    filename: str
    dry_run: bool
    total_rows: int
    inserted: int
    skipped: int
    errors: int
    mapped_columns: dict[str, str]
    unmapped_columns: list[str]
    error_rows: list[ImportRowError]
class ApiKeyIn(BaseModel):
    key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=256,
                                          pattern=r"^[A-Za-z0-9_\-]+$")]


class ApiKeyStatus(BaseModel):
    configured: bool
    last4: Optional[str] = None


class ApiKeysOut(BaseModel):
    google_maps: ApiKeyStatus
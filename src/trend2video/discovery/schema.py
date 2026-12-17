from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class AffiliateProduct(BaseModel):
    """Normalized product record used by discovery and script generation."""

    model_config = ConfigDict(extra="allow")

    name: str = Field(min_length=1)
    category: str = ""
    keywords: list[str] = Field(default_factory=list)
    facts: str = Field(min_length=1)
    price: str = ""
    commission_rate: float = Field(default=0, ge=0)
    rating: float = Field(default=0, ge=0, le=5)
    sold_count: int = Field(default=0, ge=0)
    visual_potential: float = Field(default=50, ge=0, le=100)
    images: list[str] = Field(default_factory=list)
    affiliate_url: str = Field(min_length=1)
    source: str = "manual"

    @field_validator("keywords", "images", mode="before")
    @classmethod
    def normalize_lists(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return value

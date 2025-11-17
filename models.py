from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


# Admin Models
class AdminCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class AdminResponse(BaseModel):
    username: str


# Product Models
class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    price: float = Field(..., gt=0)
    description: str = Field(default="")
    stock: int = Field(default=0, ge=0)
    categories: List[str] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    price: Optional[float] = Field(None, gt=0)
    description: Optional[str] = None
    stock: Optional[int] = Field(None, ge=0)
    categories: Optional[List[str]] = None


class Product(BaseModel):
    id: str
    name: str
    price: float
    description: str
    stock: int
    categories: List[str]
    image_serial: Optional[str] = None
    created_at: str


# Purchase Models
class PurchaseItem(BaseModel):
    product_id: str
    quantity: int = Field(..., gt=0)


class PurchaseCreate(BaseModel):
    customer_id: str = Field(..., min_length=1)
    items: List[PurchaseItem] = Field(..., min_items=1)


class Purchase(BaseModel):
    purchase_id: str
    customer_id: str
    items: List[PurchaseItem]
    timestamp: str
    total_amount: float


class CustomerPurchaseHistory(BaseModel):
    customer_id: str
    purchases: List[Purchase]
    total_purchases: int

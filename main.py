import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from auth import create_admin, delete_admin, verify_admin
from models import (
    AdminCreate,
    AdminResponse,
    CustomerPurchaseHistory,
    Product,
    ProductCreate,
    ProductUpdate,
    Purchase,
    PurchaseCreate,
)

# Initialize FastAPI app
app = FastAPI(
    title="Support Backend API",
    description="FastAPI backend with admin authentication, product management, and purchase tracking",
    version="1.0.0"
)

# Mount static files for product images
app.mount("/static", StaticFiles(directory="public"), name="static")

# Data file paths
PRODUCTS_FILE = Path("data/products.json")
PURCHASES_FILE = Path("data/purchases.json")


# ============= Utility Functions =============

def load_products() -> dict:
    """Load products from JSON file."""
    if not PRODUCTS_FILE.exists():
        return {}
    with open(PRODUCTS_FILE, "r") as f:
        return json.load(f)


def save_products(products: dict) -> None:
    """Save products to JSON file."""
    with open(PRODUCTS_FILE, "w") as f:
        json.dump(products, f, indent=2)


def load_purchases() -> list:
    """Load purchases from JSON file."""
    if not PURCHASES_FILE.exists():
        return []
    with open(PURCHASES_FILE, "r") as f:
        return json.load(f)


def save_purchases(purchases: list) -> None:
    """Save purchases to JSON file."""
    with open(PURCHASES_FILE, "w") as f:
        json.dump(purchases, f, indent=2)


def save_product_image(file: UploadFile) -> str:
    """Save product image and return unique serial."""
    # Generate unique serial for the image
    image_serial = str(uuid.uuid4())
    file_extension = Path(file.filename).suffix if file.filename else ".jpg"
    filename = f"{image_serial}{file_extension}"

    # Save image to public/product_images/
    image_path = Path("public/product_images") / filename

    with open(image_path, "wb") as buffer:
        buffer.write(file.file.read())

    return image_serial


def delete_product_image(image_serial: str) -> None:
    """Delete product image by serial."""
    image_dir = Path("public/product_images")
    for image_file in image_dir.glob(f"{image_serial}.*"):
        image_file.unlink()


# ============= Root Endpoint =============

@app.get("/")
def root():
    """Root endpoint."""
    return {
        "message": "Support Backend API",
        "version": "1.0.0",
        "endpoints": {
            "admins": "/admins",
            "products": "/products",
            "purchases": "/purchases"
        }
    }


# ============= Admin Endpoints =============

@app.post("/admins", response_model=AdminResponse, status_code=status.HTTP_201_CREATED)
def create_new_admin(
    admin_data: AdminCreate,
    current_admin: str = Depends(verify_admin)
):
    """Create a new admin user (requires authentication)."""
    try:
        result = create_admin(admin_data.username, admin_data.password)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.delete("/admins/{username}", status_code=status.HTTP_204_NO_CONTENT)
def remove_admin(
    username: str,
    current_admin: str = Depends(verify_admin)
):
    """Delete an admin user (requires authentication)."""
    # Prevent deleting yourself
    if username == current_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own admin account"
        )

    if not delete_admin(username):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Admin '{username}' not found"
        )


@app.get("/admins", response_model=List[str])
def list_admins(current_admin: str = Depends(verify_admin)):
    """List all admin usernames (requires authentication)."""
    from auth import load_admins
    admins = load_admins()
    return list(admins.keys())


# ============= Product Endpoints =============

@app.post("/products", response_model=Product, status_code=status.HTTP_201_CREATED)
def create_product(
    product_data: ProductCreate,
    current_admin: str = Depends(verify_admin)
):
    """Create a new product (requires authentication)."""
    products = load_products()

    # Generate unique product ID
    product_id = str(uuid.uuid4())

    # Create product
    product = {
        "id": product_id,
        "name": product_data.name,
        "price": product_data.price,
        "description": product_data.description,
        "stock": product_data.stock,
        "categories": product_data.categories,
        "image_serial": None,
        "created_at": datetime.now().isoformat()
    }

    products[product_id] = product
    save_products(products)

    return product


@app.post("/products/{product_id}/image")
def upload_product_image(
    product_id: str,
    file: UploadFile = File(...),
    current_admin: str = Depends(verify_admin)
):
    """Upload an image for a product (requires authentication)."""
    products = load_products()

    if product_id not in products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' not found"
        )

    # Delete old image if exists
    if products[product_id]["image_serial"]:
        delete_product_image(products[product_id]["image_serial"])

    # Save new image
    image_serial = save_product_image(file)
    products[product_id]["image_serial"] = image_serial
    save_products(products)

    return {
        "product_id": product_id,
        "image_serial": image_serial,
        "message": "Image uploaded successfully"
    }


@app.get("/products", response_model=List[Product])
def list_products(
    category: Optional[str] = None,
    in_stock: Optional[bool] = None
):
    """List all products (public endpoint)."""
    products = load_products()
    result = list(products.values())

    # Filter by category if specified
    if category:
        result = [p for p in result if category in p["categories"]]

    # Filter by stock if specified
    if in_stock is not None:
        if in_stock:
            result = [p for p in result if p["stock"] > 0]
        else:
            result = [p for p in result if p["stock"] == 0]

    return result


@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: str):
    """Get a single product by ID (public endpoint)."""
    products = load_products()

    if product_id not in products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' not found"
        )

    return products[product_id]


@app.put("/products/{product_id}", response_model=Product)
def update_product(
    product_id: str,
    product_data: ProductUpdate,
    current_admin: str = Depends(verify_admin)
):
    """Update a product (requires authentication)."""
    products = load_products()

    if product_id not in products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' not found"
        )

    # Update only provided fields
    product = products[product_id]
    update_data = product_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        product[field] = value

    save_products(products)

    return product


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: str,
    current_admin: str = Depends(verify_admin)
):
    """Delete a product and its image (requires authentication)."""
    products = load_products()

    if product_id not in products:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' not found"
        )

    # Delete associated image if exists
    if products[product_id]["image_serial"]:
        delete_product_image(products[product_id]["image_serial"])

    del products[product_id]
    save_products(products)


# ============= Purchase Endpoints =============

@app.post("/purchases", response_model=Purchase, status_code=status.HTTP_201_CREATED)
def create_purchase(purchase_data: PurchaseCreate):
    """Record a customer purchase (public endpoint)."""
    products = load_products()
    purchases = load_purchases()

    total_amount = 0.0

    # Validate all products exist and calculate total
    for item in purchase_data.items:
        if item.product_id not in products:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product '{item.product_id}' not found"
            )

        product = products[item.product_id]

        # Check stock availability
        if product["stock"] < item.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock for product '{product['name']}'. Available: {product['stock']}, Requested: {item.quantity}"
            )

        # Calculate total
        total_amount += product["price"] * item.quantity

    # Deduct stock
    for item in purchase_data.items:
        products[item.product_id]["stock"] -= item.quantity

    save_products(products)

    # Create purchase record
    purchase = {
        "purchase_id": str(uuid.uuid4()),
        "customer_id": purchase_data.customer_id,
        "items": [item.model_dump() for item in purchase_data.items],
        "timestamp": datetime.now().isoformat(),
        "total_amount": round(total_amount, 2)
    }

    purchases.append(purchase)
    save_purchases(purchases)

    return purchase


@app.get("/purchases/customer/{customer_id}", response_model=CustomerPurchaseHistory)
def get_customer_purchases(customer_id: str):
    """Get purchase history for a customer (public endpoint)."""
    purchases = load_purchases()

    # Filter purchases by customer_id
    customer_purchases = [p for p in purchases if p["customer_id"] == customer_id]

    return {
        "customer_id": customer_id,
        "purchases": customer_purchases,
        "total_purchases": len(customer_purchases)
    }


@app.get("/purchases", response_model=List[Purchase])
def list_all_purchases(current_admin: str = Depends(verify_admin)):
    """List all purchases (requires authentication)."""
    return load_purchases()


# ============= Main Entry Point =============

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

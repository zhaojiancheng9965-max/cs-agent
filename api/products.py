"""
产品CRUD API模块

提供产品列表、详情、新增、更新、删除等接口。
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from services.product_service import ProductService
from database.models import ProductStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/products", tags=["products"])


# ============ 请求/响应模型 ============

class ProductCreateRequest(BaseModel):
    """创建产品请求体"""
    name: str = Field(..., min_length=1, max_length=128, description="产品名称")
    category: str = Field(..., min_length=1, max_length=64, description="产品分类")
    price: float = Field(..., gt=0, description="售价")
    original_price: Optional[float] = Field(None, gt=0, description="原价")
    description: Optional[str] = Field(None, description="产品描述")
    features: Optional[list[str]] = Field(None, description="产品特性列表")
    images: Optional[list[str]] = Field(None, description="产品图片URL列表")
    stock: Optional[int] = Field(None, ge=0, description="库存数量")
    status: Optional[str] = Field(None, description="产品状态")
    tags: Optional[list[str]] = Field(None, description="产品标签列表")


class ProductUpdateRequest(BaseModel):
    """更新产品请求体"""
    name: Optional[str] = Field(None, min_length=1, max_length=128)
    category: Optional[str] = Field(None, min_length=1, max_length=64)
    price: Optional[float] = Field(None, gt=0)
    original_price: Optional[float] = Field(None, gt=0)
    description: Optional[str] = None
    features: Optional[list[str]] = None
    images: Optional[list[str]] = None
    stock: Optional[int] = Field(None, ge=0)
    status: Optional[str] = None
    tags: Optional[list[str]] = None


class ProductResponse(BaseModel):
    """产品响应体"""
    id: int
    name: str
    category: str
    price: float
    original_price: Optional[float] = None
    description: Optional[str] = None
    features: list = []
    images: list = []
    stock: int = 0
    status: str = "on_sale"
    tags: list = []


class ProductListResponse(BaseModel):
    """产品列表响应体"""
    products: list[ProductResponse]
    total: int
    page: int
    page_size: int


# ============ API端点 ============

@router.get("", response_model=ProductListResponse)
async def list_products(
    category: Optional[str] = Query(None, description="分类筛选"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    min_price: Optional[float] = Query(None, description="最低价格"),
    max_price: Optional[float] = Query(None, description="最高价格"),
    status: Optional[str] = Query(ProductStatus.ON_SALE.value, description="产品状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取产品列表

    支持按分类、关键词、价格区间筛选，分页返回。
    """
    service = ProductService(db)
    products, total = service.list_products(
        category=category,
        keyword=keyword,
        min_price=min_price,
        max_price=max_price,
        status=status,
        page=page,
        page_size=page_size,
    )

    product_dicts = []
    for p in products:
        product_dicts.append(ProductResponse(
            id=p.id,
            name=p.name,
            category=p.category,
            price=p.price,
            original_price=p.original_price,
            description=p.description,
            features=p.features or [],
            images=p.images or [],
            stock=p.stock,
            status=p.status,
            tags=p.tags or [],
        ))

    return ProductListResponse(
        products=product_dicts,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/categories", response_model=list[str])
async def get_categories(db: Session = Depends(get_db)):
    """获取所有产品分类"""
    service = ProductService(db)
    return service.get_categories()


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: int, db: Session = Depends(get_db)):
    """
    获取产品详情

    Args:
        product_id: 产品ID
    """
    service = ProductService(db)
    product = service.get_product(product_id)

    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")

    return ProductResponse(
        id=product.id,
        name=product.name,
        category=product.category,
        price=product.price,
        original_price=product.original_price,
        description=product.description,
        features=product.features or [],
        images=product.images or [],
        stock=product.stock,
        status=product.status,
        tags=product.tags or [],
    )


@router.post("", response_model=ProductResponse, status_code=201)
async def create_product(
    request: ProductCreateRequest,
    db: Session = Depends(get_db),
):
    """新增产品"""
    service = ProductService(db)

    try:
        product = service.create_product(request.model_dump())
    except Exception as e:
        logger.error(f"创建产品失败: {e}")
        raise HTTPException(status_code=400, detail=f"创建产品失败: {e}")

    return ProductResponse(
        id=product.id,
        name=product.name,
        category=product.category,
        price=product.price,
        original_price=product.original_price,
        description=product.description,
        features=product.features or [],
        images=product.images or [],
        stock=product.stock,
        status=product.status,
        tags=product.tags or [],
    )


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    request: ProductUpdateRequest,
    db: Session = Depends(get_db),
):
    """更新产品信息"""
    service = ProductService(db)

    # 只更新提供的字段
    update_data = request.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="没有需要更新的字段")

    product = service.update_product(product_id, update_data)
    if not product:
        raise HTTPException(status_code=404, detail="产品不存在")

    return ProductResponse(
        id=product.id,
        name=product.name,
        category=product.category,
        price=product.price,
        original_price=product.original_price,
        description=product.description,
        features=product.features or [],
        images=product.images or [],
        stock=product.stock,
        status=product.status,
        tags=product.tags or [],
    )


@router.delete("/{product_id}", status_code=204)
async def delete_product(product_id: int, db: Session = Depends(get_db)):
    """删除产品"""
    service = ProductService(db)

    if not service.delete_product(product_id):
        raise HTTPException(status_code=404, detail="产品不存在")

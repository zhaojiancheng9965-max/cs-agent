"""
产品业务逻辑模块

提供产品CRUD操作、搜索、推荐等功能。
"""

import logging
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import or_

from database.models import Product, ProductStatus
from config import settings

logger = logging.getLogger(__name__)


class ProductService:
    """产品业务逻辑服务"""

    def __init__(self, session: Session):
        self.session = session

    def get_product(self, product_id: int) -> Optional[Product]:
        """
        根据ID获取产品

        Args:
            product_id: 产品ID

        Returns:
            产品对象，不存在则返回None
        """
        return self.session.query(Product).filter(Product.id == product_id).first()

    def list_products(
        self,
        category: Optional[str] = None,
        keyword: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        status: Optional[str] = ProductStatus.ON_SALE.value,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Product], int]:
        """
        获取产品列表，支持分页和筛选

        Args:
            category: 分类筛选
            keyword: 关键词搜索（匹配名称和描述）
            min_price: 最低价格
            max_price: 最高价格
            status: 产品状态筛选
            page: 页码（从1开始）
            page_size: 每页数量

        Returns:
            (产品列表, 总数)
        """
        query = self.session.query(Product)

        # 状态筛选
        if status:
            query = query.filter(Product.status == status)

        # 分类筛选
        if category:
            query = query.filter(Product.category == category)

        # 关键词搜索
        if keyword:
            search_pattern = f"%{keyword}%"
            query = query.filter(
                or_(
                    Product.name.like(search_pattern),
                    Product.description.like(search_pattern),
                )
            )

        # 价格区间筛选
        if min_price is not None:
            query = query.filter(Product.price >= min_price)
        if max_price is not None:
            query = query.filter(Product.price <= max_price)

        # 计算总数
        total = query.count()

        # 分页
        offset = (page - 1) * page_size
        products = query.order_by(Product.id.desc()).offset(offset).limit(page_size).all()

        return products, total

    def create_product(self, product_data: dict) -> Product:
        """
        创建新产品

        Args:
            product_data: 产品数据字典

        Returns:
            创建的产品对象
        """
        product = Product(
            name=product_data["name"],
            category=product_data["category"],
            price=product_data["price"],
            original_price=product_data.get("original_price"),
            description=product_data.get("description", ""),
            features=product_data.get("features", []),
            images=product_data.get("images", []),
            stock=product_data.get("stock", 0),
            status=product_data.get("status", ProductStatus.ON_SALE.value),
            tags=product_data.get("tags", []),
        )
        self.session.add(product)
        self.session.commit()
        self.session.refresh(product)
        logger.info(f"创建产品: id={product.id}, name={product.name}")
        return product

    def update_product(self, product_id: int, product_data: dict) -> Optional[Product]:
        """
        更新产品信息

        Args:
            product_id: 产品ID
            product_data: 待更新的字段字典

        Returns:
            更新后的产品对象，不存在则返回None
        """
        product = self.get_product(product_id)
        if not product:
            return None

        # 更新提供的字段
        updatable_fields = [
            "name", "category", "price", "original_price", "description",
            "features", "images", "stock", "status", "tags",
        ]
        for field in updatable_fields:
            if field in product_data:
                setattr(product, field, product_data[field])

        self.session.commit()
        self.session.refresh(product)
        logger.info(f"更新产品: id={product_id}")
        return product

    def delete_product(self, product_id: int) -> bool:
        """
        删除产品

        Args:
            product_id: 产品ID

        Returns:
            是否删除成功
        """
        product = self.get_product(product_id)
        if not product:
            return False

        self.session.delete(product)
        self.session.commit()
        logger.info(f"删除产品: id={product_id}")
        return True

    def search_products_by_tags(self, tags: list[str], limit: int = 5) -> list[Product]:
        """
        基于标签匹配搜索产品（MVP简单规则：标签交集越多排序越靠前）

        Args:
            tags: 标签列表
            limit: 返回数量上限

        Returns:
            匹配的产品列表
        """
        all_products = (
            self.session.query(Product)
            .filter(Product.status == ProductStatus.ON_SALE.value)
            .all()
        )

        # 计算每个产品的标签匹配分数
        scored_products = []
        for product in all_products:
            product_tags = product.tags or []
            # 计算交集数量作为匹配分数
            match_score = len(set(tags) & set(product_tags))
            if match_score > 0:
                scored_products.append((match_score, product))

        # 按匹配分数降序排序
        scored_products.sort(key=lambda x: x[0], reverse=True)

        return [p for _, p in scored_products[:limit]]

    def get_categories(self) -> list[str]:
        """
        获取所有产品分类

        Returns:
            分类名称列表
        """
        results = (
            self.session.query(Product.category)
            .filter(Product.status == ProductStatus.ON_SALE.value)
            .distinct()
            .all()
        )
        return [r[0] for r in results]

    def get_product_summary(self) -> str:
        """
        生成产品知识库摘要文本（用于注入系统提示词）

        Returns:
            产品信息摘要字符串
        """
        products = (
            self.session.query(Product)
            .filter(Product.status == ProductStatus.ON_SALE.value)
            .all()
        )

        if not products:
            return "暂无在售产品信息。"

        summary_parts = []
        for p in products:
            features_str = "、".join(p.features[:3]) if p.features else "无"
            price_str = f"¥{p.price:.0f}"
            if p.original_price and p.original_price > p.price:
                price_str += f"（原价¥{p.original_price:.0f}）"
            summary_parts.append(
                f"- {p.name}（{p.category}）：{price_str}，{p.description[:60]}... 特点：{features_str}"
            )

        return "\n".join(summary_parts)

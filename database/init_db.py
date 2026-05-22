"""
数据库初始化模块

创建所有数据表，并从 data/products.json 导入种子产品数据。
可通过命令行执行：python -m database.init_db
"""

import json
import os
import logging
from pathlib import Path

from database.models import Base, Product, ProductStatus
from database.session import engine, SessionLocal
from config import settings

logger = logging.getLogger(__name__)


def create_tables():
    """创建所有数据表"""
    Base.metadata.create_all(engine)
    logger.info("数据表创建完成")


def load_seed_products(session) -> int:
    """
    从 data/products.json 加载种子产品数据

    Returns:
        导入的产品数量
    """
    # 查找 products.json 路径（兼容不同执行目录）
    possible_paths = [
        Path(__file__).parent.parent / "data" / "products.json",
        Path("data") / "products.json",
        Path("cs-agent") / "data" / "products.json",
    ]

    products_file = None
    for p in possible_paths:
        if p.exists():
            products_file = p
            break

    if not products_file:
        logger.warning("未找到 data/products.json，跳过种子数据导入")
        return 0

    with open(products_file, "r", encoding="utf-8") as f:
        products_data = json.load(f)

    count = 0
    for item in products_data:
        # 检查是否已存在同名产品，避免重复导入
        existing = session.query(Product).filter(Product.name == item["name"]).first()
        if existing:
            logger.debug(f"产品 '{item['name']}' 已存在，跳过")
            continue

        product = Product(
            name=item["name"],
            category=item["category"],
            price=item["price"],
            original_price=item.get("original_price"),
            description=item.get("description", ""),
            features=item.get("features", []),
            images=item.get("images", []),
            stock=item.get("stock", 100),
            status=item.get("status", ProductStatus.ON_SALE.value),
            tags=item.get("tags", []),
        )
        session.add(product)
        count += 1

    session.commit()
    logger.info(f"成功导入 {count} 条种子产品数据")
    return count


def init_database():
    """完整的数据库初始化流程"""
    create_tables()

    session = SessionLocal()
    try:
        count = load_seed_products(session)
        print(f"✅ 数据库初始化完成，导入 {count} 条种子产品数据")
    except Exception as e:
        session.rollback()
        logger.error(f"种子数据导入失败: {e}")
        print(f"❌ 种子数据导入失败: {e}")
    finally:
        session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_database()

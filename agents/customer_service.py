"""
客服Agent模块

处理售前咨询、售后问题、投诉、订单查询等场景。
能检测购买意图并转交导购Agent。
"""

import logging
from pathlib import Path
from typing import Optional

from services.llm_service import llm_service
from services.product_service import ProductService
from services.conversation_service import ConversationService
from config import settings

logger = logging.getLogger(__name__)

# 加载客服系统提示词
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "system_cs.txt"


def _load_system_prompt() -> str:
    """加载客服系统提示词模板"""
    try:
        return _PROMPT_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning(f"客服系统提示词文件不存在: {_PROMPT_PATH}")
        return "你是品牌的智能客服，请专业、耐心地回答用户问题。"


# 缓存系统提示词
_SYSTEM_PROMPT_TEMPLATE = _load_system_prompt()


# 模拟订单数据（MVP阶段）
MOCK_ORDERS = {
    "ORD20240001": {
        "order_id": "ORD20240001",
        "product_name": "云声 ANC 降噪耳机 Pro",
        "quantity": 1,
        "total_price": 399.0,
        "status": "已发货",
        "tracking_no": "SF1234567890",
        "estimated_delivery": "2024年12月28日",
    },
    "ORD20240002": {
        "order_id": "ORD20240002",
        "product_name": "润妍玻尿酸保湿精华液",
        "quantity": 2,
        "total_price": 336.0,
        "status": "待发货",
        "tracking_no": "",
        "estimated_delivery": "",
    },
    "ORD20240003": {
        "order_id": "ORD20240003",
        "product_name": "每日坚果混合装 30日份",
        "quantity": 1,
        "total_price": 128.0,
        "status": "已送达",
        "tracking_no": "YT9876543210",
        "estimated_delivery": "已签收",
    },
}


class CustomerServiceAgent:
    """客服Agent"""

    def __init__(self, product_service: ProductService, conversation_service: ConversationService):
        self.product_service = product_service
        self.conversation_service = conversation_service

    async def handle(
        self,
        message: str,
        conversation_id: int,
        user_id: Optional[int] = None,
    ) -> dict:
        """
        处理用户消息

        Args:
            message: 用户消息
            conversation_id: 对话ID
            user_id: 用户ID

        Returns:
            回复结果字典 {"reply": str, "intent": str, "products": list, "transfer": str|None}
        """
        # 保存用户消息
        self.conversation_service.save_message(
            conversation_id=conversation_id,
            role="user",
            content=message,
            intent="客服咨询",
        )

        # 构建系统提示词（注入产品知识库）
        product_summary = self.product_service.get_product_summary()
        system_prompt = _SYSTEM_PROMPT_TEMPLATE.replace("{{PRODUCT_KNOWLEDGE}}", product_summary)

        # 获取对话上下文
        context = self.conversation_service.get_conversation_context(conversation_id)

        # 调用LLM生成回复
        try:
            reply = await llm_service.chat_completion(
                messages=context,
                system_prompt=system_prompt,
            )
        except Exception as e:
            logger.error(f"客服Agent LLM调用失败: {e}")
            reply = "抱歉，我暂时无法处理您的请求，请稍后再试。如需紧急帮助，请联系人工客服。"

        # 检测是否有购买意图需要转交导购
        transfer = None
        if _detect_purchase_intent(message):
            transfer = "shopping_guide"
            reply += "\n\n💡 看起来您对我们的产品很感兴趣，让我为您推荐更合适的选择！"

        # 获取可能相关的产品（当消息中包含产品关键词时）
        related_products = []
        product_tags = self._extract_product_tags(message)
        if product_tags:
            related_products = self.product_service.search_products_by_tags(
                product_tags, limit=settings.RECOMMENDATION_LIMIT
            )

        # 保存AI回复
        self.conversation_service.save_message(
            conversation_id=conversation_id,
            role="assistant",
            content=reply,
            intent="客服咨询",
            metadata={"transfer": transfer},
        )

        return {
            "reply": reply,
            "intent": "客服咨询",
            "products": [self._product_to_dict(p) for p in related_products],
            "transfer": transfer,
        }

    def query_order(self, order_id: str) -> Optional[dict]:
        """
        查询订单状态

        Args:
            order_id: 订单号

        Returns:
            订单信息字典，不存在返回None
        """
        return MOCK_ORDERS.get(order_id)

    def _extract_product_tags(self, message: str) -> list[str]:
        """从消息中提取产品相关标签"""
        all_tags = []
        products = self.product_service.list_products(status=None, page_size=100)[0]
        for p in products:
            if p.tags:
                for tag in p.tags:
                    if tag in message and tag not in all_tags:
                        all_tags.append(tag)
        return all_tags

    @staticmethod
    def _product_to_dict(product) -> dict:
        """将Product对象转为前端可用的字典"""
        return {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "price": product.price,
            "original_price": product.original_price,
            "description": product.description,
            "features": product.features or [],
            "images": product.images or [],
            "stock": product.stock,
            "tags": product.tags or [],
        }


def _detect_purchase_intent(message: str) -> bool:
    """
    检测用户消息中的购买意图

    Args:
        message: 用户消息

    Returns:
        是否检测到购买意图
    """
    purchase_keywords = [
        "想买", "多少钱", "价格", "能不能便宜", "优惠", "下单", "购买",
        "推荐一下", "哪个好", "怎么选", "想了解", "想看看",
    ]
    return any(kw in message for kw in purchase_keywords)

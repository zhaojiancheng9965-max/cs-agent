"""
导购Agent模块

基于用户需求推荐产品，支持产品对比、需求追问、促单等场景。
语气像朋友推荐，不像推销员。
"""

import json
import logging
from pathlib import Path
from typing import Optional

from services.llm_service import llm_service
from services.product_service import ProductService
from services.conversation_service import ConversationService
from config import settings

logger = logging.getLogger(__name__)

# 加载导购系统提示词
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "system_guide.txt"


def _load_system_prompt() -> str:
    """加载导购系统提示词模板"""
    try:
        return _PROMPT_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning(f"导购系统提示词文件不存在: {_PROMPT_PATH}")
        return "你是用户的购物顾问朋友，根据用户需求推荐合适的产品。"


# 缓存系统提示词
_SYSTEM_PROMPT_TEMPLATE = _load_system_prompt()


class ShoppingGuideAgent:
    """导购Agent"""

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
            intent="导购推荐",
        )

        # 获取推荐产品
        recommended_products = self._recommend_products(message)

        # 构建推荐产品信息（注入到系统提示词）
        product_info = self._format_products_for_prompt(recommended_products)

        # 构建系统提示词
        product_summary = self.product_service.get_product_summary()
        system_prompt = _SYSTEM_PROMPT_TEMPLATE.replace("{{PRODUCT_KNOWLEDGE}}", product_summary)
        system_prompt = system_prompt.replace("{{RECOMMENDED_PRODUCTS}}", product_info)

        # 获取对话上下文
        context = self.conversation_service.get_conversation_context(conversation_id)

        # 调用LLM生成回复
        try:
            reply = await llm_service.chat_completion(
                messages=context,
                system_prompt=system_prompt,
                temperature=0.8,  # 导购稍微有创造性
            )
        except Exception as e:
            logger.error(f"导购Agent LLM调用失败: {e}")
            reply = "抱歉，我暂时无法为您推荐，请稍后再试～"

        # 检测是否有售后需求需要转交客服
        transfer = None
        if _detect_service_intent(message):
            transfer = "customer_service"
            reply += "\n\n📞 这个问题需要客服同事来帮您处理，我帮您转接。"

        # 保存AI回复
        self.conversation_service.save_message(
            conversation_id=conversation_id,
            role="assistant",
            content=reply,
            intent="导购推荐",
            metadata={
                "recommended_product_ids": [p.id for p in recommended_products],
                "transfer": transfer,
            },
        )

        return {
            "reply": reply,
            "intent": "导购推荐",
            "products": [self._product_to_dict(p) for p in recommended_products],
            "transfer": transfer,
        }

    async def handle_stream(
        self,
        message: str,
        conversation_id: int,
        user_id: Optional[int] = None,
    ):
        """
        流式处理用户消息

        Args:
            message: 用户消息
            conversation_id: 对话ID
            user_id: 用户ID

        Yields:
            逐个输出的文本片段
        """
        # 保存用户消息
        self.conversation_service.save_message(
            conversation_id=conversation_id,
            role="user",
            content=message,
            intent="导购推荐",
        )

        # 获取推荐产品
        recommended_products = self._recommend_products(message)
        product_info = self._format_products_for_prompt(recommended_products)

        # 构建系统提示词
        product_summary = self.product_service.get_product_summary()
        system_prompt = _SYSTEM_PROMPT_TEMPLATE.replace("{{PRODUCT_KNOWLEDGE}}", product_summary)
        system_prompt = system_prompt.replace("{{RECOMMENDED_PRODUCTS}}", product_info)

        # 获取对话上下文
        context = self.conversation_service.get_conversation_context(conversation_id)

        # 流式调用LLM
        full_reply = ""
        try:
            async for chunk in llm_service.chat_completion_stream(
                messages=context,
                system_prompt=system_prompt,
                temperature=0.8,
            ):
                full_reply += chunk
                yield chunk
        except Exception as e:
            logger.error(f"导购Agent流式调用失败: {e}")
            error_msg = "抱歉，我暂时无法为您推荐，请稍后再试～"
            yield error_msg
            full_reply = error_msg

        # 保存完整回复
        self.conversation_service.save_message(
            conversation_id=conversation_id,
            role="assistant",
            content=full_reply,
            intent="导购推荐",
            metadata={
                "recommended_product_ids": [p.id for p in recommended_products],
            },
        )

    def _recommend_products(self, message: str) -> list:
        """
        基于用户消息推荐产品

        Args:
            message: 用户消息

        Returns:
            推荐的产品列表
        """
        # 提取消息中可能的产品标签
        tags = self._extract_tags_from_message(message)

        if tags:
            products = self.product_service.search_products_by_tags(
                tags, limit=settings.RECOMMENDATION_LIMIT
            )
            if products:
                return products

        # 如果标签匹配无结果，按分类关键词搜索
        category = self._detect_category(message)
        if category:
            products, _ = self.product_service.list_products(
                category=category,
                page_size=settings.RECOMMENDATION_LIMIT,
            )
            if products:
                return products

        # 最终兜底：返回热销产品
        products, _ = self.product_service.list_products(
            page_size=settings.RECOMMENDATION_LIMIT,
        )
        return products

    def _extract_tags_from_message(self, message: str) -> list[str]:
        """从消息中提取产品标签"""
        tags = []
        products = self.product_service.list_products(status=None, page_size=100)[0]
        all_tags = set()
        for p in products:
            if p.tags:
                all_tags.update(p.tags)

        for tag in all_tags:
            if tag in message:
                tags.append(tag)

        return tags

    def _detect_category(self, message: str) -> Optional[str]:
        """检测消息中可能涉及的产品分类"""
        category_keywords = {
            "数码配件": ["数码", "电子", "耳机", "充电", "键盘", "蓝牙", "手机配件"],
            "美妆护肤": ["美妆", "护肤", "化妆", "防晒", "卸妆", "精华", "面霜", "乳液"],
            "生活家居": ["家居", "生活", "居家", "收纳", "台灯", "加湿", "香薰"],
            "健康食品": ["食品", "健康", "零食", "坚果", "养生", "代餐", "银耳"],
        }

        for category, keywords in category_keywords.items():
            for kw in keywords:
                if kw in message:
                    return category

        return None

    def _format_products_for_prompt(self, products: list) -> str:
        """将产品列表格式化为可注入提示词的文本"""
        if not products:
            return "暂无匹配产品。"

        parts = []
        for p in products:
            features = "、".join(p.features[:3]) if p.features else "无"
            price_str = f"¥{p.price:.0f}"
            if p.original_price and p.original_price > p.price:
                discount = (1 - p.price / p.original_price) * 100
                price_str += f"（原价¥{p.original_price:.0f}，省{discount:.0f}%）"
            parts.append(
                f"- {p.name}（{p.category}）：{price_str}\n  描述：{p.description}\n  特点：{features}"
            )

        return "\n\n".join(parts)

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


def _detect_service_intent(message: str) -> bool:
    """检测是否有售后/客服需求"""
    service_keywords = [
        "退货", "退款", "换货", "物流", "快递", "发货",
        "售后", "投诉", "发票", "保修", "维修", "质量问题",
    ]
    return any(kw in message for kw in service_keywords)

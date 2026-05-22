"""
意图路由器模块

使用LLM对用户输入进行意图分类，并路由到对应的Agent处理。
支持：客服咨询、导购推荐、闲聊、投诉 等意图识别。
"""

import json
import logging
from typing import Optional

from services.llm_service import llm_service
from config import settings

logger = logging.getLogger(__name__)

# 意图标签定义
INTENT_CUSTOMER_SERVICE = "客服咨询"
INTENT_SHOPPING_GUIDE = "导购推荐"
INTENT_CHITCHAT = "闲聊"
INTENT_COMPLAINT = "投诉"

# 所有可能的意图
ALL_INTENTS = [INTENT_CUSTOMER_SERVICE, INTENT_SHOPPING_GUIDE, INTENT_CHITCHAT, INTENT_COMPLAINT]

# 产品相关关键词（辅助路由决策）
PRODUCT_KEYWORDS = [
    # 数码配件
    "耳机", "充电宝", "键盘", "鼠标", "数据线", "充电器", "手机壳", "蓝牙",
    "降噪", "机械键盘", "磁吸",
    # 美妆护肤
    "精华", "防晒", "卸妆", "面膜", "乳液", "面霜", "爽肤水", "眼霜",
    "玻尿酸", "保湿", "美白",
    # 生活家居
    "加湿器", "台灯", "收纳", "香薰", "杯子", "枕头", "抱枕",
    "护眼", "氛围灯",
    # 健康食品
    "坚果", "银耳", "芝麻丸", "零食", "代餐", "养生", "果干",
    # 通用
    "推荐", "产品", "商品", "价格", "优惠", "打折", "折扣", "多少钱",
    "买", "购", "下单", "搭配", "对比", "比较",
]

# 客服相关关键词
CS_KEYWORDS = [
    "退货", "退款", "换货", "物流", "快递", "发货", "配送", "订单",
    "售后", "发票", "保修", "维修", "质量问题", "损坏", "缺货",
    "客服", "投诉", "不满意", "差评", "维权",
]

# 投诉相关关键词
COMPLAINT_KEYWORDS = [
    "投诉", "差评", "不满意", "维权", "欺骗", "虚假", "假货",
    "质量差", "态度差", "欺骗消费者", "举报",
]


class IntentResult:
    """意图识别结果"""

    def __init__(self, intent: str, confidence: float, reason: str = ""):
        self.intent = intent
        self.confidence = confidence
        self.reason = reason

    def to_dict(self) -> dict:
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "reason": self.reason,
        }

    def __repr__(self) -> str:
        return f"IntentResult(intent='{self.intent}', confidence={self.confidence:.2f})"


def _keyword_check(message: str) -> Optional[str]:
    """
    基于关键词的快速意图检测（辅助LLM路由）

    Args:
        message: 用户消息

    Returns:
        检测到的意图，未匹配返回None
    """
    # 投诉优先级最高
    for kw in COMPLAINT_KEYWORDS:
        if kw in message:
            return INTENT_COMPLAINT

    # 客服关键词
    for kw in CS_KEYWORDS:
        if kw in message:
            return INTENT_CUSTOMER_SERVICE

    # 产品/购买关键词
    for kw in PRODUCT_KEYWORDS:
        if kw in message:
            return INTENT_SHOPPING_GUIDE

    return None


async def classify_intent(message: str) -> IntentResult:
    """
    对用户消息进行意图分类

    使用LLM进行意图识别，同时结合关键词检测辅助决策。
    如果置信度低于阈值，走兜底客服流程。

    Args:
        message: 用户消息文本

    Returns:
        意图识别结果
    """
    # 第一步：关键词快速检测
    keyword_intent = _keyword_check(message)

    # 第二步：LLM意图分类
    classification_prompt = f"""你是一个意图分类器。请分析用户消息，判断其意图属于以下哪一类：

1. 客服咨询 - 用户询问售后问题、物流、退换货、订单状态、发票等
2. 导购推荐 - 用户想了解产品、求推荐、比较产品、询问价格、有购买意愿
3. 闲聊 - 用户打招呼、闲聊、与购物和客服无关的对话
4. 投诉 - 用户表达强烈不满、要求投诉、声称权益受损

用户消息："{message}"

请以JSON格式回复，包含以下字段：
- intent: 意图标签（必须是"客服咨询"、"导购推荐"、"闲聊"、"投诉"之一）
- confidence: 置信度（0-1之间的数值）
- reason: 判断理由（简短说明）

只输出JSON，不要其他内容。"""

    try:
        response = await llm_service.chat_completion(
            messages=[{"role": "user", "content": classification_prompt}],
            temperature=0.1,  # 低温度确保分类稳定
            max_tokens=256,
        )

        # 解析JSON响应
        result = _parse_classification_response(response)

        # 第三步：结合关键词检测结果
        if keyword_intent and result.confidence < 0.8:
            # LLM置信度不高时，关键词检测结果权重提升
            logger.info(
                f"关键词检测意图={keyword_intent}, LLM意图={result.intent}, "
                f"置信度={result.confidence:.2f}, 采用关键词结果"
            )
            result.intent = keyword_intent
            result.confidence = max(result.confidence, 0.7)
            result.reason = f"关键词辅助判断: {result.reason}"

    except Exception as e:
        logger.error(f"LLM意图分类失败: {e}，使用关键词检测兜底")
        if keyword_intent:
            result = IntentResult(
                intent=keyword_intent,
                confidence=0.7,
                reason=f"LLM失败，关键词匹配: {keyword_intent}",
            )
        else:
            result = IntentResult(
                intent=INTENT_CUSTOMER_SERVICE,
                confidence=0.5,
                reason="LLM失败，默认走客服流程",
            )

    # 第四步：置信度低于阈值，走兜底客服流程
    threshold = settings.INTENT_CONFIDENCE_THRESHOLD
    if result.confidence < threshold:
        logger.info(
            f"意图置信度{result.confidence:.2f}低于阈值{threshold}，走兜底客服流程"
        )
        result.intent = INTENT_CUSTOMER_SERVICE
        result.reason = f"置信度不足({result.confidence:.2f})，兜底客服: {result.reason}"

    logger.info(f"意图识别结果: {result}")
    return result


def _parse_classification_response(response: str) -> IntentResult:
    """
    解析LLM分类响应

    Args:
        response: LLM返回的文本

    Returns:
        意图识别结果
    """
    # 尝试提取JSON
    try:
        # 清理可能的markdown代码块标记
        clean_response = response.strip()
        if clean_response.startswith("```"):
            # 移除代码块标记
            lines = clean_response.split("\n")
            clean_response = "\n".join(lines[1:-1])

        data = json.loads(clean_response)

        intent = data.get("intent", INTENT_CUSTOMER_SERVICE)
        confidence = float(data.get("confidence", 0.5))
        reason = data.get("reason", "")

        # 验证意图标签
        if intent not in ALL_INTENTS:
            logger.warning(f"未知意图标签: {intent}，默认为客服咨询")
            intent = INTENT_CUSTOMER_SERVICE
            confidence = min(confidence, 0.5)

        # 限制置信度范围
        confidence = max(0.0, min(1.0, confidence))

        return IntentResult(intent=intent, confidence=confidence, reason=reason)

    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.warning(f"解析LLM分类响应失败: {e}, 原始响应: {response}")
        return IntentResult(
            intent=INTENT_CUSTOMER_SERVICE,
            confidence=0.5,
            reason="解析失败，默认客服",
        )


def get_agent_for_intent(intent: str) -> str:
    """
    根据意图获取对应的Agent模块名

    Args:
        intent: 意图标签

    Returns:
        Agent模块名（"customer_service" 或 "shopping_guide"）
    """
    if intent == INTENT_SHOPPING_GUIDE:
        return "shopping_guide"
    elif intent == INTENT_COMPLAINT:
        # 投诉也由客服处理
        return "customer_service"
    else:
        # 客服咨询和闲聊都由客服处理
        return "customer_service"

"""
聊天API模块

提供REST和WebSocket两种方式的聊天接口。
"""

import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from agents.router import classify_intent, get_agent_for_intent, INTENT_SHOPPING_GUIDE
from agents.customer_service import CustomerServiceAgent
from agents.shopping_guide import ShoppingGuideAgent
from services.product_service import ProductService
from services.conversation_service import ConversationService
from services.user_service import UserService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


# ============ 请求/响应模型 ============

class ChatRequest(BaseModel):
    """聊天请求体"""
    user_id: Optional[int] = Field(None, description="用户ID")
    message: str = Field(..., min_length=1, max_length=2000, description="用户消息")
    conversation_id: Optional[int] = Field(None, description="对话ID，不传则创建新对话")
    channel: str = Field(default="webchat", description="对话渠道")


class ChatResponse(BaseModel):
    """聊天响应体"""
    reply: str = Field(..., description="AI回复内容")
    intent: str = Field(..., description="识别的意图")
    products: list = Field(default_factory=list, description="推荐产品列表")
    conversation_id: int = Field(..., description="对话ID")


# ============ 依赖注入辅助 ============

def _get_services(db: Session):
    """获取所有服务实例"""
    product_service = ProductService(db)
    conversation_service = ConversationService(db)
    user_service = UserService(db)
    cs_agent = CustomerServiceAgent(product_service, conversation_service)
    guide_agent = ShoppingGuideAgent(product_service, conversation_service)
    return product_service, conversation_service, user_service, cs_agent, guide_agent


# ============ REST API ============

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    发送消息并获取AI回复（REST方式）

    流程：
    1. 获取或创建对话
    2. 意图识别
    3. 路由到对应Agent
    4. 返回回复
    """
    product_service, conversation_service, user_service, cs_agent, guide_agent = _get_services(db)

    # 获取或创建用户
    user_id = request.user_id
    if not user_id and request.channel == "webchat":
        # 匿名webchat用户，创建临时用户
        user = user_service.create_user({"nickname": f"访客", "tags": ["匿名用户"]})
        user_id = user.id

    # 获取或创建对话
    conversation = conversation_service.get_or_create_conversation(
        conversation_id=request.conversation_id,
        user_id=user_id,
        channel=request.channel,
    )

    # 意图识别
    intent_result = await classify_intent(request.message)
    logger.info(f"用户消息意图: {intent_result}")

    # 路由到对应Agent
    agent_name = get_agent_for_intent(intent_result.intent)

    if agent_name == "shopping_guide":
        result = await guide_agent.handle(
            message=request.message,
            conversation_id=conversation.id,
            user_id=user_id,
        )
    else:
        result = await cs_agent.handle(
            message=request.message,
            conversation_id=conversation.id,
            user_id=user_id,
        )

    # 如果Agent建议转交，执行转交
    if result.get("transfer") == "shopping_guide":
        transfer_result = await guide_agent.handle(
            message=request.message,
            conversation_id=conversation.id,
            user_id=user_id,
        )
        # 合并结果
        result["reply"] = transfer_result["reply"]
        result["products"] = transfer_result["products"]
        result["intent"] = INTENT_SHOPPING_GUIDE
    elif result.get("transfer") == "customer_service":
        transfer_result = await cs_agent.handle(
            message=request.message,
            conversation_id=conversation.id,
            user_id=user_id,
        )
        result["reply"] = transfer_result["reply"]
        result["intent"] = "客服咨询"

    return ChatResponse(
        reply=result["reply"],
        intent=result["intent"],
        products=result.get("products", []),
        conversation_id=conversation.id,
    )


# ============ WebSocket API ============

@router.websocket("/ws/chat/{conversation_id}")
async def websocket_chat(websocket: WebSocket, conversation_id: int):
    """
    WebSocket流式对话接口

    接收JSON格式的消息，流式返回AI回复。
    消息格式: {"message": "用户消息", "user_id": 1}
    """
    await websocket.accept()
    logger.info(f"WebSocket连接建立: conversation_id={conversation_id}")

    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            try:
                msg_data = json.loads(data)
            except json.JSONDecodeError:
                await websocket.send_json({"error": "无效的JSON格式"})
                continue

            message = msg_data.get("message", "").strip()
            user_id = msg_data.get("user_id")

            if not message:
                await websocket.send_json({"error": "消息不能为空"})
                continue

            # 获取数据库会话
            db = next(get_db())
            try:
                product_service, conversation_service, user_service, cs_agent, guide_agent = _get_services(db)

                # 获取或创建对话
                conversation = conversation_service.get_or_create_conversation(
                    conversation_id=conversation_id,
                    user_id=user_id,
                )

                # 意图识别
                intent_result = await classify_intent(message)

                # 路由到对应Agent
                agent_name = get_agent_for_intent(intent_result.intent)

                # 发送意图信息
                await websocket.send_json({
                    "type": "intent",
                    "intent": intent_result.intent,
                    "confidence": intent_result.confidence,
                })

                # 流式输出
                if agent_name == "shopping_guide":
                    # 保存用户消息
                    conversation_service.save_message(
                        conversation_id=conversation.id,
                        role="user",
                        content=message,
                        intent="导购推荐",
                    )

                    # 获取推荐产品
                    recommended_products = guide_agent._recommend_products(message)
                    product_dicts = [guide_agent._product_to_dict(p) for p in recommended_products]

                    # 发送推荐产品
                    if product_dicts:
                        await websocket.send_json({
                            "type": "products",
                            "products": product_dicts,
                        })

                    # 流式输出回复
                    async for chunk in guide_agent.handle_stream(
                        message=message,
                        conversation_id=conversation.id,
                        user_id=user_id,
                    ):
                        await websocket.send_json({
                            "type": "chunk",
                            "content": chunk,
                        })
                else:
                    # 客服Agent使用非流式
                    result = await cs_agent.handle(
                        message=message,
                        conversation_id=conversation.id,
                        user_id=user_id,
                    )

                    # 逐字发送模拟流式
                    reply = result["reply"]
                    chunk_size = 4  # 每次发送4个字符
                    for i in range(0, len(reply), chunk_size):
                        await websocket.send_json({
                            "type": "chunk",
                            "content": reply[i:i + chunk_size],
                        })

                    # 发送推荐产品
                    if result.get("products"):
                        await websocket.send_json({
                            "type": "products",
                            "products": result["products"],
                        })

                # 发送完成信号
                await websocket.send_json({"type": "done"})

            except Exception as e:
                logger.error(f"WebSocket处理消息失败: {e}")
                await websocket.send_json({"type": "error", "message": str(e)})
            finally:
                db.close()

    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: conversation_id={conversation_id}")
    except Exception as e:
        logger.error(f"WebSocket异常: {e}")

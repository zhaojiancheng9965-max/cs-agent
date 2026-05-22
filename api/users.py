"""
用户API模块

提供用户信息查询、创建、更新，以及用户对话历史查询等接口。
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from services.user_service import UserService
from services.conversation_service import ConversationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/users", tags=["users"])


# ============ 请求/响应模型 ============

class UserCreateRequest(BaseModel):
    """创建用户请求体"""
    open_id: Optional[str] = Field(None, description="外部平台ID")
    nickname: Optional[str] = Field(None, max_length=64, description="昵称")
    avatar: Optional[str] = Field(None, description="头像URL")
    phone: Optional[str] = Field(None, max_length=20, description="手机号")
    tags: Optional[list[str]] = Field(None, description="用户标签列表")


class UserUpdateRequest(BaseModel):
    """更新用户请求体"""
    nickname: Optional[str] = Field(None, max_length=64)
    avatar: Optional[str] = None
    phone: Optional[str] = Field(None, max_length=20)
    tags: Optional[list[str]] = None


class UserResponse(BaseModel):
    """用户响应体"""
    id: int
    open_id: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    phone: Optional[str] = None
    tags: list = []


class ConversationBriefResponse(BaseModel):
    """对话简要信息"""
    id: int
    channel: str
    status: str
    message_count: int = 0


class UserConversationsResponse(BaseModel):
    """用户对话列表响应"""
    conversations: list[ConversationBriefResponse]
    total: int


# ============ API端点 ============

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """
    获取用户信息

    Args:
        user_id: 用户ID
    """
    service = UserService(db)
    user = service.get_user(user_id)

    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    return UserResponse(
        id=user.id,
        open_id=user.open_id,
        nickname=user.nickname,
        avatar=user.avatar,
        phone=user.phone,
        tags=user.tags or [],
    )


@router.post("", response_model=UserResponse, status_code=201)
async def create_user(request: UserCreateRequest, db: Session = Depends(get_db)):
    """创建新用户"""
    service = UserService(db)

    # 检查open_id是否已存在
    if request.open_id:
        existing = service.get_user_by_open_id(request.open_id)
        if existing:
            raise HTTPException(status_code=409, detail="该open_id已存在")

    try:
        user = service.create_user(request.model_dump())
    except Exception as e:
        logger.error(f"创建用户失败: {e}")
        raise HTTPException(status_code=400, detail=f"创建用户失败: {e}")

    return UserResponse(
        id=user.id,
        open_id=user.open_id,
        nickname=user.nickname,
        avatar=user.avatar,
        phone=user.phone,
        tags=user.tags or [],
    )


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    request: UserUpdateRequest,
    db: Session = Depends(get_db),
):
    """更新用户信息"""
    service = UserService(db)

    update_data = request.model_dump(exclude_none=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="没有需要更新的字段")

    user = service.update_user(user_id, update_data)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    return UserResponse(
        id=user.id,
        open_id=user.open_id,
        nickname=user.nickname,
        avatar=user.avatar,
        phone=user.phone,
        tags=user.tags or [],
    )


@router.get("/{user_id}/conversations", response_model=UserConversationsResponse)
async def get_user_conversations(
    user_id: int,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    db: Session = Depends(get_db),
):
    """
    获取用户对话历史

    Args:
        user_id: 用户ID
    """
    # 验证用户存在
    user_service = UserService(db)
    user = user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    conv_service = ConversationService(db)
    conversations, total = conv_service.get_user_conversations(
        user_id=user_id,
        page=page,
        page_size=page_size,
    )

    conv_list = []
    for conv in conversations:
        message_count = len(conv.messages) if conv.messages else 0
        conv_list.append(ConversationBriefResponse(
            id=conv.id,
            channel=conv.channel,
            status=conv.status,
            message_count=message_count,
        ))

    return UserConversationsResponse(
        conversations=conv_list,
        total=total,
    )

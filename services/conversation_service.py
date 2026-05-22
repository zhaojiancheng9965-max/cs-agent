"""
对话历史管理模块

提供对话创建/获取、消息保存、对话历史查询、上下文窗口管理等功能。
"""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from database.models import Conversation, Message, ConversationStatus, ChannelEnum
from config import settings

logger = logging.getLogger(__name__)


class ConversationService:
    """对话历史管理服务"""

    def __init__(self, session: Session):
        self.session = session
        self.history_limit = settings.CONVERSATION_HISTORY_LIMIT

    def create_conversation(
        self,
        user_id: Optional[int] = None,
        channel: str = ChannelEnum.WEBCHAT.value,
    ) -> Conversation:
        """
        创建新对话

        Args:
            user_id: 用户ID（可选，匿名用户可不传）
            channel: 对话渠道

        Returns:
            创建的对话对象
        """
        conversation = Conversation(
            user_id=user_id,
            channel=channel,
            status=ConversationStatus.ACTIVE.value,
        )
        self.session.add(conversation)
        self.session.commit()
        self.session.refresh(conversation)
        logger.info(f"创建对话: id={conversation.id}, channel={channel}")
        return conversation

    def get_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """
        获取对话

        Args:
            conversation_id: 对话ID

        Returns:
            对话对象，不存在则返回None
        """
        return (
            self.session.query(Conversation)
            .filter(Conversation.id == conversation_id)
            .first()
        )

    def get_active_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """
        获取活跃状态的对话

        Args:
            conversation_id: 对话ID

        Returns:
            活跃对话对象，不存在或已关闭则返回None
        """
        return (
            self.session.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.status == ConversationStatus.ACTIVE.value,
            )
            .first()
        )

    def close_conversation(self, conversation_id: int) -> Optional[Conversation]:
        """
        关闭对话

        Args:
            conversation_id: 对话ID

        Returns:
            关闭后的对话对象
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return None

        conversation.status = ConversationStatus.CLOSED.value
        self.session.commit()
        self.session.refresh(conversation)
        logger.info(f"关闭对话: id={conversation_id}")
        return conversation

    def save_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        intent: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> Message:
        """
        保存消息到对话

        Args:
            conversation_id: 对话ID
            role: 消息角色（user/assistant）
            content: 消息内容
            intent: 识别的意图
            metadata: 附加元数据

        Returns:
            保存的消息对象
        """
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            intent=intent,
            meta_data=metadata or {},
        )
        self.session.add(message)
        self.session.commit()
        self.session.refresh(message)
        return message

    def get_conversation_history(
        self,
        conversation_id: int,
        limit: Optional[int] = None,
    ) -> list[Message]:
        """
        获取对话历史消息

        Args:
            conversation_id: 对话ID
            limit: 返回消息数量限制，默认使用配置值

        Returns:
            消息列表（按时间正序）
        """
        msg_limit = limit or self.history_limit
        messages = (
            self.session.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(msg_limit)
            .all()
        )
        # 反转为时间正序
        messages.reverse()
        return messages

    def get_conversation_context(
        self,
        conversation_id: int,
        limit: Optional[int] = None,
    ) -> list[dict]:
        """
        获取对话上下文（格式化为LLM可用的消息列表）

        只取最近N条消息，用于注入LLM上下文窗口。

        Args:
            conversation_id: 对话ID
            limit: 消息数量限制

        Returns:
            消息字典列表 [{"role": "user"/"assistant", "content": "..."}]
        """
        messages = self.get_conversation_history(conversation_id, limit)
        context = []
        for msg in messages:
            context.append({
                "role": msg.role,
                "content": msg.content,
            })
        return context

    def get_user_conversations(
        self,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Conversation], int]:
        """
        获取用户的对话列表

        Args:
            user_id: 用户ID
            page: 页码
            page_size: 每页数量

        Returns:
            (对话列表, 总数)
        """
        query = self.session.query(Conversation).filter(
            Conversation.user_id == user_id
        )

        total = query.count()
        offset = (page - 1) * page_size
        conversations = (
            query.order_by(Conversation.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        return conversations, total

    def get_or_create_conversation(
        self,
        conversation_id: Optional[int],
        user_id: Optional[int] = None,
        channel: str = ChannelEnum.WEBCHAT.value,
    ) -> Conversation:
        """
        获取或创建对话

        如果提供了conversation_id且对话存在，返回该对话；
        否则创建新对话。

        Args:
            conversation_id: 对话ID（可选）
            user_id: 用户ID
            channel: 渠道

        Returns:
            对话对象
        """
        if conversation_id:
            conversation = self.get_active_conversation(conversation_id)
            if conversation:
                return conversation

        return self.create_conversation(user_id=user_id, channel=channel)

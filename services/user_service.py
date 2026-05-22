"""
用户业务逻辑模块

提供用户创建/查询、标签管理、偏好更新等功能。
"""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from database.models import User

logger = logging.getLogger(__name__)


class UserService:
    """用户业务逻辑服务"""

    def __init__(self, session: Session):
        self.session = session

    def get_user(self, user_id: int) -> Optional[User]:
        """
        根据ID获取用户

        Args:
            user_id: 用户ID

        Returns:
            用户对象，不存在则返回None
        """
        return self.session.query(User).filter(User.id == user_id).first()

    def get_user_by_open_id(self, open_id: str) -> Optional[User]:
        """
        根据外部平台ID获取用户

        Args:
            open_id: 外部平台用户ID

        Returns:
            用户对象，不存在则返回None
        """
        return self.session.query(User).filter(User.open_id == open_id).first()

    def create_user(self, user_data: dict) -> User:
        """
        创建新用户

        Args:
            user_data: 用户数据字典，可包含 open_id, nickname, avatar, phone, tags

        Returns:
            创建的用户对象
        """
        user = User(
            open_id=user_data.get("open_id"),
            nickname=user_data.get("nickname"),
            avatar=user_data.get("avatar"),
            phone=user_data.get("phone"),
            tags=user_data.get("tags", []),
        )
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        logger.info(f"创建用户: id={user.id}, nickname={user.nickname}")
        return user

    def update_user(self, user_id: int, user_data: dict) -> Optional[User]:
        """
        更新用户信息

        Args:
            user_id: 用户ID
            user_data: 待更新的字段字典

        Returns:
            更新后的用户对象，不存在则返回None
        """
        user = self.get_user(user_id)
        if not user:
            return None

        updatable_fields = ["nickname", "avatar", "phone", "tags"]
        for field in updatable_fields:
            if field in user_data:
                setattr(user, field, user_data[field])

        self.session.commit()
        self.session.refresh(user)
        logger.info(f"更新用户: id={user_id}")
        return user

    def add_tag(self, user_id: int, tag: str) -> Optional[User]:
        """
        给用户添加标签（去重）

        Args:
            user_id: 用户ID
            tag: 标签名称

        Returns:
            更新后的用户对象
        """
        user = self.get_user(user_id)
        if not user:
            return None

        current_tags = list(user.tags or [])
        if tag not in current_tags:
            current_tags.append(tag)
            user.tags = current_tags  # 重新赋值触发SQLAlchemy变更检测
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(user, "tags")
            self.session.commit()
            self.session.refresh(user)
            logger.info(f"用户 {user_id} 添加标签: {tag}")

        return user

    def remove_tag(self, user_id: int, tag: str) -> Optional[User]:
        """
        移除用户标签

        Args:
            user_id: 用户ID
            tag: 标签名称

        Returns:
            更新后的用户对象
        """
        user = self.get_user(user_id)
        if not user:
            return None

        current_tags = list(user.tags or [])
        if tag in current_tags:
            current_tags.remove(tag)
            user.tags = current_tags
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(user, "tags")
            self.session.commit()
            self.session.refresh(user)
            logger.info(f"用户 {user_id} 移除标签: {tag}")

        return user

    def update_preference(self, user_id: int, preference_data: dict) -> Optional[User]:
        """
        更新用户偏好（通过标签系统实现）

        Args:
            user_id: 用户ID
            preference_data: 偏好数据，如 {"interests": ["数码", "美妆"], "budget": "200-500"}

        Returns:
            更新后的用户对象
        """
        user = self.get_user(user_id)
        if not user:
            return None

        current_tags = list(user.tags or [])

        # 将偏好信息转化为标签
        if "interests" in preference_data:
            for interest in preference_data["interests"]:
                tag = f"偏好:{interest}"
                if tag not in current_tags:
                    current_tags.append(tag)

        if "budget" in preference_data:
            budget_tag = f"预算:{preference_data['budget']}"
            # 移除旧的预算标签
            current_tags = [t for t in current_tags if not t.startswith("预算:")]
            current_tags.append(budget_tag)

        user.tags = current_tags
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(user, "tags")
        self.session.commit()
        self.session.refresh(user)
        logger.info(f"用户 {user_id} 更新偏好: {preference_data}")
        return user

    def get_or_create_user(self, open_id: str, nickname: Optional[str] = None) -> User:
        """
        获取或创建用户（根据open_id查找，不存在则创建）

        Args:
            open_id: 外部平台用户ID
            nickname: 昵称（创建时使用）

        Returns:
            用户对象
        """
        user = self.get_user_by_open_id(open_id)
        if user:
            return user

        return self.create_user({
            "open_id": open_id,
            "nickname": nickname or f"用户{open_id[:6]}",
        })

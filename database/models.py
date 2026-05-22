"""
数据库ORM模型定义

定义用户、产品、对话、消息、订单等数据表结构。
"""

from sqlalchemy import Column, Integer, String, Float, Text, DateTime, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime, timezone
import enum

Base = declarative_base()


class ChannelEnum(str, enum.Enum):
    """对话渠道枚举"""
    WEBCHAT = "webchat"
    WECHAT = "wechat"
    MINIAPP = "miniapp"


class ConversationStatus(str, enum.Enum):
    """对话状态枚举"""
    ACTIVE = "active"
    CLOSED = "closed"


class MessageRole(str, enum.Enum):
    """消息角色枚举"""
    USER = "user"
    ASSISTANT = "assistant"


class OrderStatus(str, enum.Enum):
    """订单状态枚举"""
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class ProductStatus(str, enum.Enum):
    """产品状态枚举"""
    ON_SALE = "on_sale"
    OFF_SHELF = "off_shelf"
    SOLD_OUT = "sold_out"


class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="用户ID")
    open_id = Column(String(128), unique=True, nullable=True, index=True, comment="外部平台ID")
    nickname = Column(String(64), nullable=True, comment="昵称")
    avatar = Column(String(512), nullable=True, comment="头像URL")
    phone = Column(String(20), nullable=True, comment="手机号")
    tags = Column(JSON, nullable=True, default=list, comment="用户标签列表")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment="创建时间")
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        comment="更新时间",
    )

    # 关联关系
    conversations = relationship("Conversation", back_populates="user", lazy="dynamic")
    orders = relationship("Order", back_populates="user", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<User(id={self.id}, nickname='{self.nickname}')>"


class Product(Base):
    """产品表"""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="产品ID")
    name = Column(String(128), nullable=False, comment="产品名称")
    category = Column(String(64), nullable=False, index=True, comment="产品分类")
    price = Column(Float, nullable=False, comment="售价")
    original_price = Column(Float, nullable=True, comment="原价")
    description = Column(Text, nullable=True, comment="产品描述")
    features = Column(JSON, nullable=True, default=list, comment="产品特性列表")
    images = Column(JSON, nullable=True, default=list, comment="产品图片URL列表")
    stock = Column(Integer, nullable=False, default=0, comment="库存数量")
    status = Column(
        String(20),
        nullable=False,
        default=ProductStatus.ON_SALE.value,
        comment="产品状态",
    )
    tags = Column(JSON, nullable=True, default=list, comment="产品标签列表")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment="创建时间")
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        comment="更新时间",
    )

    # 关联关系
    orders = relationship("Order", back_populates="product", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Product(id={self.id}, name='{self.name}', price={self.price})>"


class Conversation(Base):
    """对话表"""
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="对话ID")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="用户ID")
    channel = Column(
        String(20),
        nullable=False,
        default=ChannelEnum.WEBCHAT.value,
        comment="对话渠道",
    )
    status = Column(
        String(20),
        nullable=False,
        default=ConversationStatus.ACTIVE.value,
        comment="对话状态",
    )
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment="创建时间")
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        comment="更新时间",
    )

    # 关联关系
    user = relationship("User", back_populates="conversations")
    messages = relationship(
        "Message", back_populates="conversation", order_by="Message.created_at"
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, channel='{self.channel}')>"


class Message(Base):
    """消息表"""
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="消息ID")
    conversation_id = Column(
        Integer, ForeignKey("conversations.id"), nullable=False, index=True, comment="对话ID"
    )
    role = Column(String(20), nullable=False, comment="消息角色(user/assistant)")
    content = Column(Text, nullable=False, comment="消息内容")
    intent = Column(String(32), nullable=True, comment="识别意图")
    meta_data = Column("metadata", JSON, nullable=True, default=dict, comment="附加元数据")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment="创建时间")

    # 关联关系
    conversation = relationship("Conversation", back_populates="messages")

    def __repr__(self) -> str:
        return f"<Message(id={self.id}, role='{self.role}', intent='{self.intent}')>"


class Order(Base):
    """订单表"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="订单ID")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, comment="用户ID")
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True, comment="产品ID")
    quantity = Column(Integer, nullable=False, default=1, comment="购买数量")
    total_price = Column(Float, nullable=False, comment="订单总价")
    status = Column(
        String(20),
        nullable=False,
        default=OrderStatus.PENDING.value,
        comment="订单状态",
    )
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment="创建时间")
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        comment="更新时间",
    )

    # 关联关系
    user = relationship("User", back_populates="orders")
    product = relationship("Product", back_populates="orders")

    def __repr__(self) -> str:
        return f"<Order(id={self.id}, status='{self.status}', total={self.total_price})>"

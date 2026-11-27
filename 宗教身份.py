#### 1. 宗教身份認證與權益系統 (Faith-Based Identity & Privileges)

# models/faith_identity.py
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
import enum
from datetime import datetime

class FaithType(enum.Enum):
    BUDDHISM = "buddhism"           # 佛教
    TAOISM = "taoism"               # 道教
    CHRISTIANITY = "christianity"   # 基督教
    CATHOLICISM = "catholicism"     # 天主教
    ISLAM = "islam"                 # 伊斯蘭教
    OTHER = "other"                 # 其他宗教
    NONE = "none"                   # 無宗教信仰

class VerificationStatus(enum.Enum):
    PENDING = "pending"             # 審核中
    VERIFIED = "verified"           # 已認證
    REJECTED = "rejected"           # 已拒絕
    EXPIRED = "expired"             # 已過期

class FaithIdentity:
    """宗教身份認證模型"""
    __tablename__ = 'faith_identities'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), unique=True)
    faith_type = Column(Enum(FaithType), default=FaithType.NONE)
    verification_status = Column(Enum(VerificationStatus), default=VerificationStatus.PENDING)
    
    # 宗教證明文件 (加密儲存)
    certificate_image = Column(String(500))  # 證書圖片URL
    certificate_hash = Column(String(64))    # 區塊鏈存證哈希
    
    # 寺廟/教會認證
    verified_by_temple_id = Column(Integer, ForeignKey('temples.id'), nullable=True)
    verification_date = Column(DateTime)
    expiry_date = Column(DateTime)  # 認證有效期
    
    # 權益等級
    faith_level = Column(Integer, default=0)  # 0=無信仰, 1-5=虔誠度等級
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 關聯
    user = relationship("User", back_populates="faith_identity")
    temple = relationship("Temple", back_populates="verified_members")

class FaithPrivilege:
    """宗教權益規則"""
    PRIVILEGES = {
        FaithType.NONE: {
            "can_view_products": True,
            "can_purchase": True,
            "can_sell": False,           # 無宗教者不能上架
            "commission_rate": 0,         # 無回饋
            "t_coin_earning_rate": 0,
            "max_listings": 0,
            "featured_badge": False,
            "pilgrimage_discount": 0,
            "priority_support": False
        },
        FaithType.BUDDHISM: {
            "can_view_products": True,
            "can_purchase": True,
            "can_sell": True,
            "commission_rate": 0.05,      # 5% 平台抽成優惠
            "t_coin_earning_rate": 1.5,   # 1.5倍T幣回饋
            "max_listings": 1000,
            "featured_badge": True,       # 虔誠標章
            "pilgrimage_discount": 0.15,  # 朝聖行程85折
            "priority_support": True
        },
        # ... 其他宗教類似設定
    }
    
    @classmethod
    def get_privileges(cls, faith_type: FaithType, faith_level: int):
        base = cls.PRIVILEGES.get(faith_type, cls.PRIVILEGES[FaithType.NONE])
        # 根據faith_level提升權益
        multiplier = 1 + (faith_level * 0.1)  # 每級提升10%
        return {
            **base,
            "commission_rate": base["commission_rate"] * multiplier if base["commission_rate"] > 0 else 0,
            "t_coin_earning_rate": base["t_coin_earning_rate"] * multiplier if base["t_coin_earning_rate"] > 0 else 0
        }

#### 4. 商品與服務多元管理系統 (Universal Product & Service Manager)

# models/product.py
from sqlalchemy import Column, Integer, String, Float, Boolean, JSON, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import ARRAY
import enum

class ProductType(enum.Enum):
    PHYSICAL = "physical"           # 實體商品
    DIGITAL = "digital"             # 數位商品
    SERVICE = "service"             # 服務類
    LOGISTICS = "logistics"         # 物流運輸
    RIDE = "ride"                   # 載人服務
    CLEANING = "cleaning"           # 清洗服務
    PILGRIMAGE_TOUR = "pilgrimage"  # 朝聖旅遊
    RITUAL = "ritual"               # 宗教儀式服務

class Product:
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    seller_id = Column(Integer, ForeignKey('users.id'))
    name = Column(String(200))
    description = Column(Text)
    product_type = Column(Enum(ProductType))
    
    # 動態屬性 (根據類型變化)
    attributes = Column(JSON)
    
    # 價格策略
    base_price = Column(Float)
    currency = Column(String(3), default='TWD')
    pricing_model = Column(JSON)  # 支援複雜定價：計程、計時、階梯價格等
    
    # 服務類特殊欄位
    service_area = Column(JSON)  # 服務範圍 (GeoJSON)
    availability_schedule = Column(JSON)  # 可預約時段
    capacity_per_day = Column(Integer)  # 每日服務容量
    
    # 物流/載人特殊欄位
    vehicle_type = Column(String(50))  # 車輛類型
    max_capacity_kg = Column(Float)    # 最大載重
    license_plate = Column(String(20)) # 車牌 (加密)
    driver_license_verified = Column(Boolean, default=False)
    
    # 宗教相關
    religious_affinity = Column(JSON)  # 適用宗教類型與儀式
    blessed_by_temple_id = Column(Integer, ForeignKey('temples.id'), nullable=True)
    
    # 智能合規
    compliance_status = Column(String(20), default='pending')
    ai_compliance_score = Column(Float)
    last_compliance_check = Column(DateTime)
    
    def get_pricing(self, context: Dict) -> float:
        """動態定價計算"""
        if self.product_type == ProductType.LOGISTICS:
            # 距離與重量計價
            distance = context.get('distance_km', 0)
            weight = context.get('weight_kg', 0)
            return self.base_price + (distance * 10) + (weight * 5)
        
        elif self.product_type == ProductType.RIDE:
            # 共乘或包車計價
            passengers = context.get('passengers', 1)
            is_pilgrimage = context.get('is_pilgrimage', False)
            base = self.base_price
            if is_pilgrimage and self.religious_affinity:
                base *= 0.85  # 朝聖折扣
            return base * passengers
        
        elif self.product_type == ProductType.SERVICE:
            # 時段定價
            hour = context.get('hour', 12)
            if 9 <= hour <= 18:
                return self.base_price
            else:
                return self.base_price * 1.5  # 夜間加成
        
        return self.base_price

# 服務預約系統
class ServiceBooking:
    __tablename__ = 'service_bookings'
    
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'))
    buyer_id = Column(Integer, ForeignKey('users.id'))
    
    # 服務細節
    scheduled_datetime = Column(DateTime)
    duration_hours = Column(Float)
    location_from = Column(JSON)  # GeoJSON Point
    location_to = Column(JSON)    # GeoJSON Point (若適用)
    
    # 特殊需求
    religious_requirements = Column(JSON)  # 如：素食、誦經、特定儀式
    
    # 即時追蹤 (物流/載人)
    realtime_tracking = Column(JSON)  # GPS座標歷史
    eta_minutes = Column(Integer)
    
    status = Column(String(20))  # pending, confirmed, in_progress, completed, cancelled

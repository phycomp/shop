#### 8. 地圖與朝聖導覽系統 (GIS & Pilgrimage Guide)

# services/pilgrimage_service.py
from shapely.geometry import Point, Polygon
import geopandas as gpd
from geoalchemy2 import Geometry
import googlemaps
from typing import List, Dict

class PilgrimageService:
    """
    宗教旅遊規劃、素食餐廳推薦、名勝古蹟導覽
    """
    
    def __init__(self):
        self.gmaps = googlemaps.Client(key='YOUR_API_KEY')
        self.mapbox_token = 'YOUR_MAPBOX_TOKEN'
        
        # 宗教場所資料庫
        self.religious_sites = {
            'buddhism': self._load_buddhist_temples(),
            'taoism': self._load_taoist_temples(),
            'christianity': self._load_churches(),
            # ... 其他宗教
        }
    
    async def plan_pilgrimage_route(self, preferences: Dict) -> Dict:
        """
        智能朝聖行程規劃
        """
        faith = preferences.get('faith_type', 'buddhism')
        start_location = preferences.get('start_location')  # {lat, lng}
        duration_days = preferences.get('duration_days', 3)
        intensity = preferences.get('intensity', 'moderate')  # relaxed, moderate, intensive
        vegetarian_only = preferences.get('vegetarian_only', True)
        
        # 1. 取得鄰近宗教場所
        nearby_sites = await self._find_nearby_sites(start_location, faith, radius_km=100)
        
        # 2. 使用TSP算法優化路線
        optimized_route = self._optimize_route(start_location, nearby_sites, duration_days)
        
        # 3. 插入素食餐廳 (若需要)
        if vegetarian_only:
            for day in optimized_route:
                day['meals'] = await self._find_vegetarian_restaurants_nearby(day['sites'])
        
        # 4. 加入交通與住宿
        full_itinerary = await self._add_logistics(optimized_route, preferences)
        
        # 5. 計算宗教意義分數
        for item in full_itinerary:
            item['spiritual_significance'] = self._calculate_spiritual_score(item['sites'], faith)
        
        return {
            'itinerary': full_itinerary,
            'total_distance_km': sum(day['distance_km'] for day in full_itinerary),
            'estimated_cost': self._estimate_cost(full_itinerary),
            'map_data': self._generate_map_geojson(full_itinerary),
            'booking_links': await self._generate_booking_links(full_itinerary)
        }
    
    async def find_vegetarian_restaurants(self, location: Dict, filters: Dict) -> List[Dict]:
        """
        素食餐廳智能推薦
        """
        # 使用Google Places API搜尋
        places_result = self.gmaps.places_nearby(
            location=(location['lat'], location['lng']),
            radius=filters.get('radius', 5000),
            keyword='vegetarian restaurant vegan',
            type='restaurant'
        )
        
        restaurants = []
        for place in places_result.get('results', []):
            # 詳細資訊
            details = self.gmaps.place(place['place_id'])['result']
            
            # 宗教友善度評分
            religious_score = await self._assess_religious_friendliness(details, filters.get('faith_type'))
            
            # 檢查認證 (如：佛教素食認證、清真認證)
            certifications = self._extract_certifications(details)
            
            restaurants.append({
                'id': place['place_id'],
                'name': place['name'],
                'location': place['geometry']['location'],
                'rating': place.get('rating', 0),
                'price_level': place.get('price_level', 2),
                'photos': place.get('photos', []),
                'religious_score': religious_score,
                'certifications': certifications,
                'menu_highlights': await self._get_menu_highlights(place['place_id']),
                'distance_km': self._calculate_distance(location, place['geometry']['location']),
                'opening_hours': details.get('opening_hours', {}).get('weekday_text', []),
                'is_vegetarian_verified': any('素食' in str(details) or 'vegan' in str(details).lower() for _ in [1])
            })
        
        # 排序：宗教分數 > 評分 > 距離
        restaurants.sort(key=lambda x: (x['religious_score'], x['rating'], -x['distance_km']), reverse=True)
        
        return restaurants[:20]
    
    async def get_temple_detail(self, temple_id: int, user_faith: str = None) -> Dict:
        """
        寺廟/教堂詳細資訊與AR導覽
        """
        temple = await self._get_temple(temple_id)
        
        return {
            'basic_info': {
                'name': temple.name,
                'faith_type': temple.faith_type,
                'established_year': temple.established_year,
                'history': temple.history_description,
                'architecture_style': temple.architecture_style,
                'relics': temple.important_relics  # 鎮寺之寶
            },
            'visit_info': {
                'opening_hours': temple.opening_hours,
                'admission_fee': temple.admission_fee,
                'dress_code': temple.dress_code,
                'photography_policy': temple.photo_policy,
                'special_events': await self._get_upcoming_events(temple_id)
            },
            'religious_services': {
                'prayer_times': temple.prayer_times if hasattr(temple, 'prayer_times') else None,
                'ritual_booking': await self._get_available_rituals(temple_id),
                'blessing_services': temple.blessing_services,
                'meditation_halls': temple.meditation_spaces
            },
            'ar_navigation': {
                'indoor_map': temple.indoor_3d_model_url,
                'audio_guide_url': f"/api/audio-guide/{temple_id}",
                'ar_markers': temple.ar_marker_positions,  # AR導覽標記點
                'sacred_areas': temple.sacred_zones  # 需特別恭敬的區域標示
            },
            'community': {
                'recent_visitors': await self._get_recent_checkins(temple_id),
                'user_photos': await self._get_user_photos(temple_id),
                'reviews': await self._get_reviews(temple_id, faith_type=user_faith)
            }
        }
    
    def _optimize_route(self, start: Dict, sites: List[Dict], days: int) -> List[Dict]:
        """
        使用遺傳算法或蟻群算法優化多日行程
        """
        # 簡化版：依據距離與宗教重要性排序
        from scipy.spatial.distance import pdist, squareform
        import numpy as np
        
        coords = np.array([[s['location']['lat'], s['location']['lng']] for s in sites])
        distances = squareform(pdist(coords, metric='euclidean'))
        
        # 貪婪算法分群
        daily_routes = []
        visited = set()
        current = start
        
        for day in range(days):
            day_sites = []
            daily_distance = 0
            max_daily_distance = 50 if days <= 3 else 100  # km
            
            while len(day_sites) < 4 and daily_distance < max_daily_distance:  # 每天最多4個點
                nearest = None
                min_dist = float('inf')
                
                for i, site in enumerate(sites):
                    if i in visited:
                        continue
                    dist = self._calculate_distance(current, site['location'])
                    if dist < min_dist:
                        min_dist = dist
                        nearest = i
                
                if nearest is None:
                    break
                
                visited.add(nearest)
                day_sites.append(sites[nearest])
                daily_distance += min_dist
                current = sites[nearest]['location']
            
            daily_routes.append({
                'day': day + 1,
                'sites': day_sites,
                'distance_km': daily_distance,
                'theme': self._determine_day_theme(day_sites)
            })
        
        return daily_routes

# 地圖組件：朝聖規劃與素食餐廳
class MapComponentModule(tornado.web.UIModule):
    def render(self, mode='pilgrimage', **kwargs):
        map_html = '''
        <div class="map-container" id="mapContainer" style="height: 600px;">
            <div id="map" style="width: 100%; height: 100%;"></div>
            <div class="map-controls">
                <button onclick="locateMe()" class="btn-locate">📍 定位</button>
                <button onclick="toggleVegetarian()" class="btn-filter">🥗 素食模式</button>
                <button onclick="toggleTemples()" class="btn-filter">🏛️ 宗教場所</button>
                <button onclick="startNavigation()" class="btn-nav">🧭 開始導航</button>
            </div>
            <div class="route-panel" id="routePanel">
                <h3>行程規劃</h3>
                <div id="routeList"></div>
                <div class="route-stats">
                    <span>總距離: <b id="totalDistance">0</b> km</span>
                    <span>預估時間: <b id="totalTime">0</b> 小時</span>
                </div>
            </div>
        </div>
        <link href='https://api.mapbox.com/mapbox-gl-js/v2.9.2/mapbox-gl.css' rel='stylesheet' />
        <script src='https://api.mapbox.com/mapbox-gl-js/v2.9.2/mapbox-gl.js'></script>
        <script>
            mapboxgl.accessToken = 'YOUR_MAPBOX_TOKEN';
            const map = new mapboxgl.Map({
                container: 'map',
                style: 'mapbox://styles/mapbox/streets-v11',
                center: [121.5654, 25.0330], // 台北市中心
                zoom: 12
            });
            
            // 加載宗教場所圖層
            map.on('load', function() {{
                map.addSource('temples', {{
                    type: 'geojson',
                    data: '/api/map/temples',
                    cluster: true,
                    clusterMaxZoom: 14,
                    clusterRadius: 50
                }});
                
                map.addLayer({
                    id: 'temple-clusters',
                    type: 'circle',
                    source: 'temples',
                    filter: ['has', 'point_count'],
                    paint: {
                        'circle-color': [
                            'step',
                            ['get', 'point_count'],
                            '#51bbd6',
                            100,
                            '#f1f075',
                            750,
                            '#f28cb1'
                        ],
                        'circle-radius': [
                            'step',
                            ['get', 'point_count'],
                            20,
                            100,
                            30,
                            750,
                            40
                        ]
                    }
                });
                
                // 素食餐廳圖層
                map.addSource('restaurants', {
                    type: 'geojson',
                    data: '/api/map/vegetarian-restaurants'
                });
                
                map.addLayer({
                    id: 'restaurants',
                    type: 'symbol',
                    source: 'restaurants',
                    layout: {
                        'icon-image': 'restaurant-15',
                        'icon-allow-overlap': true
                    },
                    paint: {
                        'icon-color': '#2ecc71'
                    }
                });
            }});
            
            // 點擊標記顯示詳情
            map.on('click', 'restaurants', function(e) {
                const coordinates = e.features[0].geometry.coordinates.slice();
                const properties = e.features[0].properties;
                
                new mapboxgl.Popup()
                    .setLngLat(coordinates)
                    .setHTML(`
                        <h4>${properties.name}</h4>
                        <p>⭐ ${properties.rating} | 💰 ${'$'.repeat(properties.price_level)}</p>
                        <p>🙏 宗教友善度: ${properties.religious_score}/10</p>
                        <button onclick="addToRoute(${coordinates[0]}, ${coordinates[1]})">加入行程</button>
                    `)
                    .addTo(map);
            });
        </script>
        '''
        return map_html

# 主要頁面處理器
class PilgrimagePlannerHandler(tornado.web.RequestHandler):
    """朝聖規劃頁面"""
    async def get(self):
        user = self.current_user
        
        # 取得用戶宗教偏好
        faith_type = user.faith_identity.faith_type.value if user.faith_identity else 'buddhism'
        
        # 熱門朝聖路線
        popular_routes = await self.db.query(Route).filter_by(faith_type=faith_type).limit(5).all()
        
        # 推薦素食餐廳
        nearby_restaurants = await self.pilgrimage_service.find_vegetarian_restaurants(
            {'lat': 25.0330, 'lng': 121.5654},
            {'faith_type': faith_type, 'radius': 5000}
        )
        
        self.render("pilgranner.html", 
                   user=user,
                   faith_type=faith_type,
                   popular_routes=popular_routes,
                   restaurants=nearby_restaurants,
                   map_api_key="YOUR_MAPBOX_TOKEN")

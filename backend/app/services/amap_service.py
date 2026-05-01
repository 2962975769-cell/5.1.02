import os
import requests
from typing import Dict, Optional, List, Tuple
from flask import current_app


class AmapService:
    BASE_URL = "https://restapi.amap.com/v3"

    def __init__(self, api_key: str = None):
        self.api_key = api_key or current_app.config.get('AMAP_KEY')

    def get_location_name(self, lat: float, lng: float) -> Optional[str]:
        url = f"{self.BASE_URL}/geocode/regeo"
        params = {
            'key': self.api_key,
            'location': f"{lng},{lat}",
            'extensions': 'base'
        }

        try:
            response = requests.get(url, params=params, timeout=5)
            data = response.json()

            if data.get('status') == '1' and data.get('regeocode'):
                return data['regeocode'].get('formatted_address')
        except Exception as e:
            current_app.logger.warning(f"Amap geocode error: {e}")

        return None

    def calculate_route_distance(self, origin: Tuple[float, float],
                                   destination: Tuple[float, float],
                                   mode: str = 'driving') -> Optional[float]:
        url = f"{self.BASE_URL}/direction/{mode}"
        params = {
            'key': self.api_key,
            'origin': f"{origin[1]},{origin[0]}",
            'destination': f"{destination[1]},{destination[0]}",
            'strategy': 0
        }

        try:
            response = requests.get(url, params=params, timeout=10)
            data = response.json()

            if data.get('status') == '1':
                route = data.get('route', {})
                paths = route.get('paths', [])
                if paths:
                    return float(paths[0].get('distance', 0)) / 1000
        except Exception as e:
            current_app.logger.warning(f"Amap route error: {e}")

        return None

    def get_nearby_places(self, lat: float, lng: float,
                          keyword: str = None, radius: int = 3000) -> List[Dict]:
        url = f"{self.BASE_URL}/place/around"
        params = {
            'key': self.api_key,
            'location': f"{lng},{lat}",
            'radius': radius,
            'extensions': 'base',
            'page': 1,
            'offset': 20
        }

        if keyword:
            params['keywords'] = keyword

        try:
            response = requests.get(url, params=params, timeout=10)
            data = response.json()

            if data.get('status') == '1':
                places = []
                for poi in data.get('pois', []):
                    location = poi.get('location', ',').split(',')
                    places.append({
                        'id': poi.get('id'),
                        'name': poi.get('name'),
                        'address': poi.get('address'),
                        'category': poi.get('type'),
                        'distance': int(poi.get('distance', 0)),
                        'lat': float(location[1]) if len(location) > 1 else None,
                        'lng': float(location[0]) if len(location) > 0 else None
                    })
                return places
        except Exception as e:
            current_app.logger.warning(f"Amap place search error: {e}")

        return []

    def get_weather(self, city: str = None, lat: float = None, lng: float = None) -> Optional[Dict]:
        url = f"{self.BASE_URL}/weather/weatherInfo"
        params = {
            'key': self.api_key,
            'extensions': 'base'
        }

        if city:
            params['city'] = city
        elif lat and lng:
            location_name = self.get_location_name(lat, lng)
            if location_name:
                params['city'] = location_name

        try:
            response = requests.get(url, params=params, timeout=5)
            data = response.json()

            if data.get('status') == '1':
                lives = data.get('lives', [])
                if lives:
                    return {
                        'province': lives[0].get('province'),
                        'city': lives[0].get('city'),
                        'weather': lives[0].get('weather'),
                        'temperature': lives[0].get('temperature'),
                        'humidity': lives[0].get('humidity'),
                        'winddirection': lives[0].get('winddirection'),
                        'windpower': lives[0].get('windpower')
                    }
        except Exception as e:
            current_app.logger.warning(f"Amap weather error: {e}")

        return None

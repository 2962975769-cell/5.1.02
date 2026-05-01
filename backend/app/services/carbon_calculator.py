import math
from typing import List, Tuple
from app.models import db, Activity, ActivityRecord
from datetime import date, datetime
from sqlalchemy import func


class CarbonCalculator:
    TRANSPORT_FACTORS = {
        'walking': {'car': 0.21, 'bus': 0.08, 'factor': 0.0},
        'biking': {'car': 0.21, 'bus': 0.08, 'factor': 0.0},
        'car': {'factor': 0.21},
        'bus': {'factor': 0.08},
        'subway': {'factor': 0.05},
        'train': {'factor': 0.03}
    }

    DIET_FACTORS = {
        'vegetarian': {'daily': 2.5},
        'vegan': {'daily': 3.0},
        'local_food': {'daily': 0.5},
        'organic': {'daily': 0.3}
    }

    PLASTIC_FACTORS = {
        'plastic_bag': 0.01,
        'plastic_bottle': 0.05,
        'plastic_straw': 0.001,
        'plastic_package': 0.02
    }

    ENERGY_FACTORS = {
        'led_light': {'daily': 0.05},
        'solar_power': {'daily': 1.0},
        'energy_saving': {'daily': 0.3}
    }

    @classmethod
    def calculate_transport_emission(cls, mode: str, distance_km: float) -> float:
        if mode not in cls.TRANSPORT_FACTORS:
            return 0.0

        factors = cls.TRANSPORT_FACTORS[mode]
        if mode in ['walking', 'biking']:
            return distance_km * factors['car']
        else:
            return distance_km * factors.get('factor', 0)

    @classmethod
    def calculate_carbon_saved(cls, activity_type: str, value: float, unit: str = None) -> float:
        if activity_type == 'walking' or activity_type == 'biking':
            return cls.calculate_transport_emission(activity_type, value)

        if activity_type == 'no_plastic':
            return value * cls.PLASTIC_FACTORS.get('plastic_bag', 0.01)

        if activity_type == 'vegetarian':
            return value * cls.DIET_FACTORS['vegetarian']['daily']

        if activity_type == 'local_food':
            return value * cls.DIET_FACTORS['local_food']['daily']

        if activity_type == 'energy_saving':
            return value * cls.ENERGY_FACTORS['energy_saving']['daily']

        return value * 0.1

    @classmethod
    def calculate_route_distance(cls, points: List[Tuple[float, float]]) -> float:
        if len(points) < 2:
            return 0.0

        total_distance = 0.0
        for i in range(len(points) - 1):
            total_distance += cls.haversine_distance(
                points[i][0], points[i][1],
                points[i+1][0], points[i+1][1]
            )

        return total_distance

    @classmethod
    def haversine_distance(cls, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371.0

        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)

        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad

        a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return R * c

    @classmethod
    def calculate_heatmap_data(cls, user_id: int = None, group_id: int = None,
                                start_date: date = None, end_date: date = None) -> List[dict]:
        query = db.session.query(
            ActivityRecord.activity_date,
            func.sum(ActivityRecord.carbon_saved).label('total_carbon'),
            func.count(ActivityRecord.id).label('activity_count')
        )

        if user_id:
            query = query.filter(ActivityRecord.user_id == user_id)
        if group_id:
            query = query.filter(ActivityRecord.group_id == group_id)
        if start_date:
            query = query.filter(ActivityRecord.activity_date >= start_date)
        if end_date:
            query = query.filter(ActivityRecord.activity_date <= end_date)

        results = query.group_by(ActivityRecord.activity_date).all()

        heatmap = []
        max_carbon = max([r.total_carbon for r in results]) if results else 0

        for result in results:
            intensity = result.total_carbon / max_carbon if max_carbon > 0 else 0
            heatmap.append({
                'date': result.activity_date.isoformat(),
                'carbon_saved': round(result.total_carbon, 4),
                'activity_count': result.activity_count,
                'intensity': round(intensity, 2)
            })

        return sorted(heatmap, key=lambda x: x['date'])

    @classmethod
    def get_user_progress(cls, user_id: int) -> dict:
        today = date.today()

        today_total = db.session.query(
            func.sum(ActivityRecord.carbon_saved)
        ).filter(
            ActivityRecord.user_id == user_id,
            ActivityRecord.activity_date == today
        ).scalar() or 0.0

        week_total = db.session.query(
            func.sum(ActivityRecord.carbon_saved)
        ).filter(
            ActivityRecord.user_id == user_id,
            ActivityRecord.activity_date >= today.replace(day=today.day - 7)
        ).scalar() or 0.0

        month_total = db.session.query(
            func.sum(ActivityRecord.carbon_saved)
        ).filter(
            ActivityRecord.user_id == user_id,
            ActivityRecord.activity_date >= today.replace(day=1)
        ).scalar() or 0.0

        return {
            'today': round(today_total, 4),
            'week': round(week_total, 4),
            'month': round(month_total, 4)
        }

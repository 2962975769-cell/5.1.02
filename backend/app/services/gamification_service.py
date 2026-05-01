import random
import string
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional
from app.models import db, User, Reward, MerchantDiscount, Achievement, UserAchievement


class GamificationService:
    ACHIEVEMENT_RULES = {
        'first_activity': {
            'name': '环保新手',
            'description': '完成第一个环保活动',
            'icon': '🌱',
            'condition_type': 'total_activities',
            'condition_value': 1,
            'reward_points': 10
        },
        'ten_activities': {
            'name': '环保达人',
            'description': '完成10个环保活动',
            'icon': '🌟',
            'condition_type': 'total_activities',
            'condition_value': 10,
            'reward_points': 50
        },
        'fifty_activities': {
            'name': '环保先锋',
            'description': '完成50个环保活动',
            'icon': '🏆',
            'condition_type': 'total_activities',
            'condition_value': 50,
            'reward_points': 200
        },
        'hundred_activities': {
            'name': '环保大师',
            'description': '完成100个环保活动',
            'icon': '👑',
            'condition_type': 'total_activities',
            'condition_value': 100,
            'reward_points': 500
        },
        'five_kg_carbon': {
            'name': '低碳生活家',
            'description': '累计减少5公斤碳排放',
            'icon': '🌍',
            'condition_type': 'total_carbon',
            'condition_value': 5.0,
            'reward_points': 100
        },
        'fifty_kg_carbon': {
            'name': '地球卫士',
            'description': '累计减少50公斤碳排放',
            'icon': '🛡️',
            'condition_type': 'total_carbon',
            'condition_value': 50.0,
            'reward_points': 300
        },
        'seven_day_streak': {
            'name': '坚持一周',
            'description': '连续7天完成环保活动',
            'icon': '🔥',
            'condition_type': 'streak_days',
            'condition_value': 7,
            'reward_points': 150
        },
        'thirty_day_streak': {
            'name': '月度之星',
            'description': '连续30天完成环保活动',
            'icon': '⭐',
            'condition_type': 'streak_days',
            'condition_value': 30,
            'reward_points': 500
        }
    }

    MERCHANT_REWARDS = [
        {
            'merchant_name': '绿源咖啡',
            'discount_type': 'percentage',
            'discount_value': '8折',
            'min_carbon': 5.0,
            'valid_days': 30
        },
        {
            'merchant_name': '有机超市',
            'discount_type': 'amount',
            'discount_value': '满100减20',
            'min_carbon': 10.0,
            'valid_days': 30
        },
        {
            'merchant_name': '共享单车',
            'discount_type': 'free',
            'discount_value': '免费骑行3次',
            'min_carbon': 3.0,
            'valid_days': 15
        },
        {
            'merchant_name': '素食餐厅',
            'discount_type': 'percentage',
            'discount_value': '75折',
            'min_carbon': 15.0,
            'valid_days': 30
        }
    ]

    @classmethod
    def check_achievements(cls, user: User) -> List[Dict]:
        unlocked = []

        for achievement_key, rules in cls.ACHIEVEMENT_RULES.items():
            condition_type = rules['condition_type']
            condition_value = rules['condition_value']

            user_value = 0
            if condition_type == 'total_activities':
                user_value = user.total_activities
            elif condition_type == 'total_carbon':
                user_value = user.total_carbon_saved
            elif condition_type == 'streak_days':
                user_value = user.streak_days

            if user_value >= condition_value:
                existing = UserAchievement.query.filter_by(
                    user_id=user.id,
                    achievement_id=achievement_key
                ).first()

                if not existing:
                    achievement = UserAchievement(
                        user_id=user.id,
                        achievement_id=achievement_key,
                        progress=1.0
                    )
                    db.session.add(achievement)
                    unlocked.append({
                        'key': achievement_key,
                        **rules
                    })

        db.session.commit()
        return unlocked

    @classmethod
    def unlock_merchant_discount(cls, user: User) -> Optional[Dict]:
        eligible_rewards = [
            r for r in cls.MERCHANT_REWARDS
            if user.total_carbon_saved >= r['min_carbon']
        ]

        if not eligible_rewards:
            return None

        reward = random.choice(eligible_rewards)

        existing = MerchantDiscount.query.filter_by(
            user_id=user.id,
            merchant_name=reward['merchant_name'],
            is_used=False
        ).first()

        if existing:
            return None

        code = cls._generate_discount_code()
        valid_from = date.today()
        valid_until = valid_from + timedelta(days=reward['valid_days'])

        discount = MerchantDiscount(
            user_id=user.id,
            merchant_name=reward['merchant_name'],
            discount_type=reward['discount_type'],
            discount_value=reward['discount_value'],
            code=code,
            valid_from=valid_from,
            valid_until=valid_until
        )

        db.session.add(discount)
        db.session.commit()

        return {
            'merchant_name': reward['merchant_name'],
            'discount_type': reward['discount_type'],
            'discount_value': reward['discount_value'],
            'code': code,
            'valid_until': valid_until.isoformat()
        }

    @classmethod
    def _generate_discount_code(cls, length: int = 8) -> str:
        chars = string.ascii_uppercase + string.digits
        while True:
            code = ''.join(random.choice(chars) for _ in range(length))
            existing = MerchantDiscount.query.filter_by(code=code).first()
            if not existing:
                return code

    @classmethod
    def calculate_streak(cls, user: User, activity_date: date) -> int:
        today = date.today()

        if user.last_activity_date:
            day_diff = (activity_date - user.last_activity_date).days

            if day_diff == 1:
                user.streak_days += 1
            elif day_diff == 0:
                pass
            else:
                user.streak_days = 1
        else:
            user.streak_days = 1

        user.last_activity_date = activity_date
        db.session.commit()

        return user.streak_days

    @classmethod
    def get_user_dashboard(cls, user: User) -> Dict:
        achievements = UserAchievement.query.filter_by(
            user_id=user.id
        ).all()

        discounts = MerchantDiscount.query.filter_by(
            user_id=user.id,
            is_used=False
        ).all()

        unlocked_achievements = []
        for ua in achievements:
            if ua.achievement_id in cls.ACHIEVEMENT_RULES:
                unlocked_achievements.append({
                    'unlocked_at': ua.unlocked_at.isoformat() if ua.unlocked_at else None,
                    **cls.ACHIEVEMENT_RULES[ua.achievement_id]
                })

        next_achievement = cls._get_next_achievement(user)

        return {
            'profile': {
                'total_carbon_saved': round(user.total_carbon_saved, 2),
                'total_activities': user.total_activities,
                'streak_days': user.streak_days
            },
            'achievements': {
                'unlocked': unlocked_achievements,
                'total_count': len(cls.ACHIEVEMENT_RULES),
                'next': next_achievement
            },
            'discounts': [d.to_dict() for d in discounts],
            'eco_level': cls._calculate_eco_level(user)
        }

    @classmethod
    def _get_next_achievement(cls, user: User) -> Optional[Dict]:
        for achievement_key, rules in cls.ACHIEVEMENT_RULES.items():
            condition_type = rules['condition_type']
            condition_value = rules['condition_value']

            user_value = 0
            if condition_type == 'total_activities':
                user_value = user.total_activities
            elif condition_type == 'total_carbon':
                user_value = user.total_carbon_saved
            elif condition_type == 'streak_days':
                user_value = user.streak_days

            if user_value < condition_value:
                progress = user_value / condition_value if condition_value > 0 else 0
                return {
                    'key': achievement_key,
                    'progress': round(progress, 2),
                    'current': user_value,
                    'required': condition_value,
                    **rules
                }

        return None

    @classmethod
    def _calculate_eco_level(cls, user: User) -> Dict:
        levels = [
            {'level': 1, 'name': '环保新手', 'min_activities': 0, 'icon': '🌱'},
            {'level': 2, 'name': '绿色探索者', 'min_activities': 5, 'icon': '🌿'},
            {'level': 3, 'name': '低碳达人', 'min_activities': 15, 'icon': '🌳'},
            {'level': 4, 'name': '环保先锋', 'min_activities': 30, 'icon': '🌲'},
            {'level': 5, 'name': '地球卫士', 'min_activities': 50, 'icon': '🌍'},
            {'level': 6, 'name': '环保大师', 'min_activities': 100, 'icon': '👑'}
        ]

        for i in range(len(levels) - 1, -1, -1):
            if user.total_activities >= levels[i]['min_activities']:
                next_level = levels[i + 1] if i + 1 < len(levels) else None
                progress = 1.0

                if next_level:
                    current = user.total_activities - levels[i]['min_activities']
                    required = next_level['min_activities'] - levels[i]['min_activities']
                    progress = current / required if required > 0 else 1.0

                return {
                    'level': levels[i]['level'],
                    'name': levels[i]['name'],
                    'icon': levels[i]['icon'],
                    'progress': round(progress, 2),
                    'next_level': next_level['name'] if next_level else None
                }

        return levels[0]

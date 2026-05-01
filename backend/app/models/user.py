from datetime import datetime
from app.models import db


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    openid = db.Column(db.String(100), unique=True, nullable=False)
    nickname = db.Column(db.String(50), nullable=False)
    avatar_url = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    total_carbon_saved = db.Column(db.Float, default=0.0)
    total_activities = db.Column(db.Integer, default=0)
    streak_days = db.Column(db.Integer, default=0)
    last_activity_date = db.Column(db.Date)

    groups = db.relationship('GroupMember', back_populates='user', lazy='dynamic')
    activities = db.relationship('ActivityRecord', back_populates='user', lazy='dynamic')
    achievements = db.relationship('UserAchievement', back_populates='user', lazy='dynamic')
    rewards = db.relationship('MerchantDiscount', back_populates='user', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'nickname': self.nickname,
            'avatar_url': self.avatar_url,
            'total_carbon_saved': round(self.total_carbon_saved, 2),
            'total_activities': self.total_activities,
            'streak_days': self.streak_days,
            'created_at': self.created_at.isoformat()
        }

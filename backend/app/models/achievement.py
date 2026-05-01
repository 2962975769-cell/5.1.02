from datetime import datetime
from app.models import db


class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    icon = db.Column(db.String(100))
    condition_type = db.Column(db.String(50), nullable=False)
    condition_value = db.Column(db.Float, nullable=False)
    reward_points = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'icon': self.icon,
            'condition_type': self.condition_type,
            'condition_value': self.condition_value,
            'reward_points': self.reward_points
        }


class UserAchievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    achievement_id = db.Column(db.Integer, db.ForeignKey('achievement.id'), nullable=False)
    unlocked_at = db.Column(db.DateTime, default=datetime.utcnow)
    progress = db.Column(db.Float, default=0.0)
    is_claimed = db.Column(db.Boolean, default=False)

    user = db.relationship('User', back_populates='achievements')

    __table_args__ = (db.UniqueConstraint('user_id', 'achievement_id'),)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'achievement_id': self.achievement_id,
            'unlocked_at': self.unlocked_at.isoformat() if self.unlocked_at else None,
            'progress': self.progress,
            'is_claimed': self.is_claimed
        }

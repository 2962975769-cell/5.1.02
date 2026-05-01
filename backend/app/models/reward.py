from datetime import datetime, date
from app.models import db


class Reward(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    type = db.Column(db.String(50), nullable=False)
    required_carbon = db.Column(db.Float)
    required_days = db.Column(db.Integer)
    required_activities = db.Column(db.Integer)
    icon_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'type': self.type,
            'required_carbon': self.required_carbon,
            'required_days': self.required_days,
            'required_activities': self.required_activities,
            'icon_url': self.icon_url
        }


class MerchantDiscount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reward_id = db.Column(db.Integer, db.ForeignKey('reward.id'))

    merchant_name = db.Column(db.String(200), nullable=False)
    discount_type = db.Column(db.String(50), nullable=False)
    discount_value = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50), unique=True)

    valid_from = db.Column(db.Date, default=date.today)
    valid_until = db.Column(db.Date)
    is_used = db.Column(db.Boolean, default=False)
    used_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', back_populates='rewards')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'reward_id': self.reward_id,
            'merchant_name': self.merchant_name,
            'discount_type': self.discount_type,
            'discount_value': self.discount_value,
            'code': self.code,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_until': self.valid_until.isoformat() if self.valid_until else None,
            'is_used': self.is_used,
            'used_at': self.used_at.isoformat() if self.used_at else None,
            'created_at': self.created_at.isoformat()
        }

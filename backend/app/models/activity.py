from datetime import datetime, date
from app.models import db


class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    carbon_factor = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), default='kg')
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)

    records = db.relationship('ActivityRecord', back_populates='activity', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'type': self.type,
            'name': self.name,
            'carbon_factor': self.carbon_factor,
            'unit': self.unit,
            'description': self.description
        }


class ActivityRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('activity.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'))
    activity_date = db.Column(db.Date, nullable=False, default=date.today)
    activity_time = db.Column(db.DateTime, default=datetime.utcnow)

    value = db.Column(db.Float, nullable=False)
    carbon_saved = db.Column(db.Float, nullable=False)

    location_lat = db.Column(db.Float)
    location_lng = db.Column(db.Float)
    location_name = db.Column(db.String(200))

    image_url = db.Column(db.String(500))
    image_analysis = db.Column(db.JSON)

    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', back_populates='activities')
    activity = db.relationship('Activity', back_populates='records')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'activity_id': self.activity_id,
            'group_id': self.group_id,
            'activity_date': self.activity_date.isoformat(),
            'activity_time': self.activity_time.isoformat() if self.activity_time else None,
            'value': self.value,
            'carbon_saved': round(self.carbon_saved, 4),
            'location_lat': self.location_lat,
            'location_lng': self.location_lng,
            'location_name': self.location_name,
            'image_url': self.image_url,
            'image_analysis': self.image_analysis,
            'notes': self.notes,
            'created_at': self.created_at.isoformat(),
            'activity': self.activity.to_dict() if self.activity else None
        }

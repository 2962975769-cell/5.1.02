from datetime import datetime, date
from app.models import db


class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    theme = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    goal_days = db.Column(db.Integer, default=7)
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    end_date = db.Column(db.Date)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    max_members = db.Column(db.Integer, default=100)

    members = db.relationship('GroupMember', back_populates='group', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'theme': self.theme,
            'description': self.description,
            'goal_days': self.goal_days,
            'start_date': self.start_date.isoformat(),
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'created_by': self.created_by,
            'max_members': self.max_members,
            'member_count': self.members.count()
        }


class GroupMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_days = db.Column(db.Integer, default=0)
    total_carbon_saved = db.Column(db.Float, default=0.0)
    is_active = db.Column(db.Boolean, default=True)

    group = db.relationship('Group', back_populates='members')
    user = db.relationship('User', back_populates='groups')

    __table_args__ = (db.UniqueConstraint('group_id', 'user_id'),)

    def to_dict(self):
        return {
            'id': self.id,
            'group_id': self.group_id,
            'user_id': self.user_id,
            'joined_at': self.joined_at.isoformat(),
            'completed_days': self.completed_days,
            'total_carbon_saved': round(self.total_carbon_saved, 2),
            'is_active': self.is_active,
            'user': self.user.to_dict() if self.user else None
        }

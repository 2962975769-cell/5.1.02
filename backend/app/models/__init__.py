from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


from app.models.user import User
from app.models.group import Group, GroupMember
from app.models.activity import Activity, ActivityRecord
from app.models.reward import Reward, MerchantDiscount
from app.models.achievement import Achievement, UserAchievement

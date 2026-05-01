from flask import Blueprint, request, jsonify, current_app
from app.models import db, User, Activity, ActivityRecord
from app.services import CarbonCalculator, AmapService, GamificationService
from datetime import date, datetime, timedelta
from functools import wraps
import jwt
import os

auth_bp = Blueprint('auth', __name__)


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')

        if not token:
            return jsonify({'error': 'Token missing'}), 401

        try:
            if token.startswith('Bearer '):
                token = token[7:]

            data = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=['HS256']
            )
            current_user = User.query.filter_by(id=data['user_id']).first()

            if not current_user:
                return jsonify({'error': 'User not found'}), 401

        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401

        return f(current_user, *args, **kwargs)

    return decorated


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()

    if not data or 'code' not in data:
        return jsonify({'error': 'Missing code'}), 400

    openid = data.get('code')

    if len(openid) < 5:
        openid = f'local_test_{datetime.now().timestamp()}'

    user = User.query.filter_by(openid=openid).first()

    if not user:
        nickname = data.get('nickname', '环保达人')
        avatar_url = data.get('avatar_url')

        user = User(
            openid=openid,
            nickname=nickname,
            avatar_url=avatar_url
        )
        db.session.add(user)
        db.session.commit()

    token = jwt.encode(
        {
            'user_id': user.id,
            'openid': user.openid,
            'exp': datetime.utcnow() + current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        },
        current_app.config['JWT_SECRET_KEY'],
        algorithm='HS256'
    )

    return jsonify({
        'token': token,
        'user': user.to_dict()
    })


@auth_bp.route('/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    return jsonify(current_user.to_dict())


@auth_bp.route('/profile', methods=['PUT'])
@token_required
def update_profile(current_user):
    data = request.get_json()

    if 'nickname' in data:
        current_user.nickname = data['nickname']
    if 'avatar_url' in data:
        current_user.avatar_url = data['avatar_url']

    db.session.commit()

    return jsonify(current_user.to_dict())


@auth_bp.route('/dashboard', methods=['GET'])
@token_required
def get_dashboard(current_user):
    dashboard = GamificationService.get_user_dashboard(current_user)

    progress = CarbonCalculator.get_user_progress(current_user.id)

    today = date.today()
    week_ago = today - timedelta(days=7)

    heatmap = CarbonCalculator.calculate_heatmap_data(
        user_id=current_user.id,
        start_date=week_ago,
        end_date=today
    )

    dashboard['progress'] = progress
    dashboard['heatmap'] = heatmap

    return jsonify(dashboard)

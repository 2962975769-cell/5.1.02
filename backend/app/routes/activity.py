from flask import Blueprint, request, jsonify, current_app
from app.models import db, Activity, ActivityRecord, User, GroupMember
from app.services import CarbonCalculator, AmapService, GamificationService
from app.routes.auth import token_required
from datetime import date, datetime, timedelta
from typing import List, Tuple
import math

activity_bp = Blueprint('activity', __name__)

VALID_ACTIVITY_TYPES = {
    'walking', 'biking', 'no_plastic', 'vegetarian',
    'local_food', 'energy_saving', 'recycling', 'compost',
    'public_transport'
}

MAX_TRAJECTORY_POINTS = 10000
MIN_TRAJECTORY_POINTS = 2
MAX_DISTANCE_PER_HOUR = {
    'walking': 10.0,
    'biking': 40.0,
    'public_transport': 60.0
}

MIN_VALUE = 0.0
MAX_VALUE = 1000.0

MAX_REQUESTS_PER_MINUTE = 30
MAX_REQUESTS_PER_HOUR = 500

user_request_log = {}


def is_request_rate_limited(user_id: int) -> bool:
    now = datetime.utcnow()
    minute_ago = now - timedelta(minutes=1)
    hour_ago = now - timedelta(hours=1)

    if user_id not in user_request_log:
        user_request_log[user_id] = []

    log = user_request_log[user_id]
    log = [t for t in log if t > minute_ago]
    user_request_log[user_id] = log

    if len(log) >= MAX_REQUESTS_PER_MINUTE:
        return True

    return False


def validate_trajectory(points: List[List[float]], activity_type: str, duration_minutes: float) -> Tuple[bool, str, float]:
    if not points or len(points) < MIN_TRAJECTORY_POINTS:
        return True, 'No valid trajectory', 0.0

    if len(points) > MAX_TRAJECTORY_POINTS:
        return False, 'Too many trajectory points', 0.0

    total_distance = 0.0
    valid_points = []

    for i, point in enumerate(points):
        if len(point) != 2:
            continue

        lat, lng = float(point[0]), float(point[1])

        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            continue

        valid_points.append((lat, lng))

    if len(valid_points) < MIN_TRAJECTORY_POINTS:
        return True, 'Not enough valid points', 0.0

    for i in range(1, len(valid_points)):
        segment_distance = CarbonCalculator.haversine_distance(
            valid_points[i-1][0], valid_points[i-1][1],
            valid_points[i][0], valid_points[i][1]
        )

        if segment_distance > 10.0:
            continue

        total_distance += segment_distance

    if duration_minutes > 0 and activity_type in MAX_DISTANCE_PER_HOUR:
        max_possible = MAX_DISTANCE_PER_HOUR[activity_type] * (duration_minutes / 60.0)
        if total_distance > max_possible * 1.5:
            return False, f'Distance {total_distance:.2f}km exceeds reasonable limit for {activity_type}', 0.0

    return True, 'Valid trajectory', round(total_distance, 4)


def validate_value(value: float, activity_type: str) -> Tuple[bool, str]:
    if value < MIN_VALUE:
        return False, 'Value cannot be negative'

    if value > MAX_VALUE:
        return False, f'Value {value} exceeds maximum allowed {MAX_VALUE}'

    if activity_type in ['no_plastic', 'vegetarian', 'local_food', 'energy_saving', 'recycling', 'compost']:
        if value > 100.0:
            return False, f'Value {value} is too high for activity type {activity_type}'

    return True, 'Valid value'


def validate_timestamps(start_time: float, end_time: float, pause_duration: float) -> Tuple[bool, str, float]:
    now = datetime.utcnow().timestamp() * 1000

    if start_time > now + 300000:
        return False, 'Start time cannot be in the future', 0

    if end_time > now + 300000:
        return False, 'End time cannot be in the future', 0

    if end_time < start_time:
        return False, 'End time cannot be before start time', 0

    duration = end_time - start_time - pause_duration

    if duration < 0:
        return False, 'Invalid pause duration', 0

    max_duration = 24 * 60 * 60 * 1000
    if duration > max_duration:
        return False, 'Activity duration exceeds 24 hours', 0

    duration_minutes = duration / 60000

    return True, 'Valid timestamps', duration_minutes


@activity_bp.route('/list', methods=['GET'])
@token_required
def get_activities(current_user):
    activities = Activity.query.filter_by(is_active=True).all()
    return jsonify([a.to_dict() for a in activities])


@activity_bp.route('/track', methods=['POST'])
@token_required
def track_activity(current_user):
    if is_request_rate_limited(current_user.id):
        return jsonify({
            'error': 'Too many requests. Please wait a moment and try again.'
        }), 429

    data = request.get_json()

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    activity_type = data.get('activity_type')

    if not activity_type:
        return jsonify({'error': 'Activity type is required'}), 400

    if activity_type not in VALID_ACTIVITY_TYPES:
        return jsonify({
            'error': f'Invalid activity type: {activity_type}',
            'valid_types': list(VALID_ACTIVITY_TYPES)
        }), 400

    value = float(data.get('value', 0.0)) if data.get('value') is not None else 0.0
    trajectory = data.get('trajectory')
    group_id = data.get('group_id')

    start_time = data.get('start_time')
    end_time = data.get('end_time')
    pause_duration = data.get('pause_duration', 0)

    duration_minutes = 0.0
    if start_time and end_time:
        valid, msg, duration_minutes = validate_timestamps(
            float(start_time), float(end_time), float(pause_duration)
        )
        if not valid:
            current_app.logger.warning(f'Invalid timestamps for user {current_user.id}: {msg}')

    if trajectory and len(trajectory) >= MIN_TRAJECTORY_POINTS:
        valid, msg, calculated_distance = validate_trajectory(
            trajectory, activity_type, duration_minutes
        )

        if not valid:
            current_app.logger.warning(
                f'Trajectory validation failed for user {current_user.id}: {msg}'
            )
            return jsonify({'error': 'Invalid activity data'}), 400

        if calculated_distance > 0:
            value = calculated_distance
            current_app.logger.info(
                f'Using calculated distance {value}km for user {current_user.id} (type: {activity_type})'
            )
    else:
        valid, msg = validate_value(value, activity_type)
        if not valid:
            current_app.logger.warning(
                f'Value validation failed for user {current_user.id}: {msg}'
            )
            return jsonify({'error': 'Invalid activity value'}), 400

    if value <= 0:
        return jsonify({'error': 'Activity value must be greater than 0'}), 400

    activity = Activity.query.filter_by(type=activity_type, is_active=True).first()

    if not activity:
        activity = Activity(
            type=activity_type,
            name=get_activity_name(activity_type),
            carbon_factor=get_carbon_factor(activity_type),
            description=get_activity_description(activity_type)
        )
        db.session.add(activity)
        db.session.commit()

    location_lat = data.get('location_lat')
    location_lng = data.get('location_lng')
    location_name = None

    if location_lat and location_lng:
        try:
            lat = float(location_lat)
            lng = float(location_lng)
            if -90 <= lat <= 90 and -180 <= lng <= 180:
                amap = AmapService()
                location_name = amap.get_location_name(lat, lng)
        except (ValueError, TypeError):
            current_app.logger.warning(f'Invalid location coordinates: {location_lat}, {location_lng}')

    carbon_saved = CarbonCalculator.calculate_carbon_saved(activity_type, value)

    if carbon_saved <= 0:
        current_app.logger.warning(
            f'Invalid carbon calculation for user {current_user.id}: {carbon_saved}'
        )
        return jsonify({'error': 'Failed to calculate carbon savings'}), 500

    activity_date = data.get('activity_date')
    if activity_date:
        try:
            activity_date = date.fromisoformat(activity_date)
            if activity_date > date.today():
                return jsonify({'error': 'Activity date cannot be in the future'}), 400
        except ValueError:
            activity_date = date.today()
    else:
        activity_date = date.today()

    record = ActivityRecord(
        user_id=current_user.id,
        activity_id=activity.id,
        group_id=group_id,
        activity_date=activity_date,
        activity_time=datetime.utcnow(),
        value=value,
        carbon_saved=carbon_saved,
        location_lat=location_lat,
        location_lng=location_lng,
        location_name=location_name,
        notes=data.get('notes')
    )

    db.session.add(record)

    current_user.total_carbon_saved += carbon_saved
    current_user.total_activities += 1

    GamificationService.calculate_streak(current_user, activity_date)

    if group_id:
        group_member = GroupMember.query.filter_by(
            group_id=group_id,
            user_id=current_user.id
        ).first()
        if group_member:
            group_member.total_carbon_saved += carbon_saved

    db.session.commit()

    achievements = GamificationService.check_achievements(current_user)
    discount = GamificationService.unlock_merchant_discount(current_user)

    progress = CarbonCalculator.get_user_progress(current_user.id)

    response = {
        'record': record.to_dict(),
        'carbon_saved': round(carbon_saved, 4),
        'calculated_distance': round(value, 2) if trajectory else None,
        'user': {
            'total_carbon_saved': round(current_user.total_carbon_saved, 2),
            'total_activities': current_user.total_activities,
            'streak_days': current_user.streak_days
        },
        'progress': progress,
        'server_timestamp': datetime.utcnow().isoformat()
    }

    if achievements:
        response['achievements_unlocked'] = achievements
    if discount:
        response['discount_unlocked'] = discount

    current_app.logger.info(
        f'Activity tracked: user={current_user.id}, type={activity_type}, '
        f'value={value}, carbon={carbon_saved}'
    )

    return jsonify(response)


@activity_bp.route('/history', methods=['GET'])
@token_required
def get_history(current_user):
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    per_page = min(per_page, 100)
    if page < 1:
        page = 1

    query = ActivityRecord.query.filter_by(
        user_id=current_user.id
    ).order_by(ActivityRecord.activity_date.desc())

    group_id = request.args.get('group_id')
    if group_id:
        try:
            group_id = int(group_id)
            query = query.filter_by(group_id=group_id)
        except (ValueError, TypeError):
            pass

    start_date = request.args.get('start_date')
    if start_date:
        try:
            start_date_obj = date.fromisoformat(start_date)
            query = query.filter(ActivityRecord.activity_date >= start_date_obj)
        except ValueError:
            pass

    end_date = request.args.get('end_date')
    if end_date:
        try:
            end_date_obj = date.fromisoformat(end_date)
            query = query.filter(ActivityRecord.activity_date <= end_date_obj)
        except ValueError:
            pass

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    records = []
    for record in pagination.items:
        record_dict = record.to_dict()
        records.append(record_dict)

    return jsonify({
        'records': records,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'has_next': pagination.has_next,
        'has_prev': pagination.has_prev,
        'per_page': per_page
    })


@activity_bp.route('/summary', methods=['GET'])
@token_required
def get_summary(current_user):
    period = request.args.get('period', 'week')
    today = date.today()

    if period == 'week':
        start_date = today - timedelta(days=7)
    elif period == 'month':
        start_date = today.replace(day=1)
    elif period == 'year':
        start_date = today.replace(month=1, day=1)
    else:
        start_date = today - timedelta(days=7)

    heatmap = CarbonCalculator.calculate_heatmap_data(
        user_id=current_user.id,
        start_date=start_date,
        end_date=today
    )

    progress = CarbonCalculator.get_user_progress(current_user.id)

    activities = ActivityRecord.query.filter(
        ActivityRecord.user_id == current_user.id,
        ActivityRecord.activity_date >= start_date
    ).all()

    activity_types = {}
    for record in activities:
        atype = record.activity.type if record.activity else 'unknown'
        if atype not in activity_types:
            activity_types[atype] = {
                'count': 0,
                'carbon_saved': 0.0
            }
        activity_types[atype]['count'] += 1
        activity_types[atype]['carbon_saved'] += record.carbon_saved

    for key in activity_types:
        activity_types[key]['carbon_saved'] = round(activity_types[key]['carbon_saved'], 4)

    return jsonify({
        'period': period,
        'progress': progress,
        'heatmap': heatmap,
        'activity_breakdown': activity_types,
        'server_timestamp': datetime.utcnow().isoformat()
    })


def get_activity_name(activity_type: str) -> str:
    names = {
        'walking': '步行',
        'biking': '骑行',
        'no_plastic': '无塑料',
        'vegetarian': '素食',
        'local_food': '本地食材',
        'energy_saving': '节能',
        'recycling': '回收',
        'compost': '堆肥',
        'public_transport': '公共交通'
    }
    return names.get(activity_type, activity_type)


def get_carbon_factor(activity_type: str) -> float:
    factors = {
        'walking': 0.21,
        'biking': 0.21,
        'no_plastic': 0.01,
        'vegetarian': 2.5,
        'local_food': 0.5,
        'energy_saving': 0.3,
        'recycling': 0.2,
        'compost': 0.5,
        'public_transport': 0.13
    }
    return factors.get(activity_type, 0.1)


def get_activity_description(activity_type: str) -> str:
    descriptions = {
        'walking': '步行出行，减少碳排放',
        'biking': '骑行出行，绿色环保',
        'no_plastic': '减少塑料使用',
        'vegetarian': '选择素食餐食',
        'local_food': '选择本地食材',
        'energy_saving': '节约能源',
        'recycling': '物品回收利用',
        'compost': '堆肥处理厨余',
        'public_transport': '乘坐公共交通'
    }
    return descriptions.get(activity_type, '')

from flask import Blueprint, request, jsonify
from app.models import db, Activity, ActivityRecord, User, GroupMember
from app.services import CarbonCalculator, AmapService, GamificationService
from app.routes.auth import token_required
from datetime import date, datetime, timedelta

activity_bp = Blueprint('activity', __name__)


@activity_bp.route('/list', methods=['GET'])
@token_required
def get_activities(current_user):
    activities = Activity.query.filter_by(is_active=True).all()
    return jsonify([a.to_dict() for a in activities])


@activity_bp.route('/track', methods=['POST'])
@token_required
def track_activity(current_user):
    data = request.get_json()

    activity_type = data.get('activity_type')
    value = data.get('value', 0.0)
    group_id = data.get('group_id')

    if not activity_type:
        return jsonify({'error': 'Activity type is required'}), 400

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
        amap = AmapService()
        location_name = amap.get_location_name(location_lat, location_lng)

    points = data.get('trajectory')
    if points and len(points) >= 2:
        value = CarbonCalculator.calculate_route_distance(points)

    carbon_saved = CarbonCalculator.calculate_carbon_saved(activity_type, value)

    activity_date = data.get('activity_date')
    if activity_date:
        activity_date = date.fromisoformat(activity_date)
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
        'user': {
            'total_carbon_saved': round(current_user.total_carbon_saved, 2),
            'total_activities': current_user.total_activities,
            'streak_days': current_user.streak_days
        },
        'progress': progress
    }

    if achievements:
        response['achievements_unlocked'] = achievements
    if discount:
        response['discount_unlocked'] = discount

    return jsonify(response)


@activity_bp.route('/history', methods=['GET'])
@token_required
def get_history(current_user):
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    query = ActivityRecord.query.filter_by(
        user_id=current_user.id
    ).order_by(ActivityRecord.activity_date.desc())

    group_id = request.args.get('group_id')
    if group_id:
        query = query.filter_by(group_id=group_id)

    start_date = request.args.get('start_date')
    if start_date:
        query = query.filter(ActivityRecord.activity_date >= date.fromisoformat(start_date))

    end_date = request.args.get('end_date')
    if end_date:
        query = query.filter(ActivityRecord.activity_date <= date.fromisoformat(end_date))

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
        'has_prev': pagination.has_prev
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
        'activity_breakdown': activity_types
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

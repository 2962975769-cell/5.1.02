from flask import Blueprint, request, jsonify
from app.models import db, Group, GroupMember, User, ActivityRecord
from app.routes.auth import token_required
from app.services import CarbonCalculator
from datetime import date, timedelta

group_bp = Blueprint('group', __name__)


@group_bp.route('/list', methods=['GET'])
@token_required
def get_groups(current_user):
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    theme = request.args.get('theme')
    my_groups = request.args.get('my', 'false').lower() == 'true'

    if my_groups:
        memberships = GroupMember.query.filter_by(
            user_id=current_user.id
        ).all()
        group_ids = [m.group_id for m in memberships]

        query = Group.query.filter(Group.id.in_(group_ids))
    else:
        query = Group.query

    if theme:
        query = query.filter_by(theme=theme)

    query = query.order_by(Group.created_at.desc())

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    groups = []
    for group in pagination.items:
        group_dict = group.to_dict()

        member_membership = GroupMember.query.filter_by(
            group_id=group.id,
            user_id=current_user.id
        ).first()
        group_dict['is_member'] = member_membership is not None

        if member_membership:
            group_dict['my_progress'] = {
                'completed_days': member_membership.completed_days,
                'total_carbon_saved': round(member_membership.total_carbon_saved, 2)
            }

        groups.append(group_dict)

    return jsonify({
        'groups': groups,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })


@group_bp.route('/themes', methods=['GET'])
@token_required
def get_themes(current_user):
    themes = [
        {'id': 'no_plastic', 'name': '无塑料', 'icon': '🛍️', 'description': '7天不使用一次性塑料制品'},
        {'id': 'vegetarian', 'name': '素食挑战', 'icon': '🥗', 'description': '每周素食计划'},
        {'id': 'green_transport', 'name': '绿色出行', 'icon': '🚴', 'description': '骑行/步行替代开车'},
        {'id': 'energy_saving', 'name': '节能先锋', 'icon': '💡', 'description': '家庭节能挑战'},
        {'id': 'recycling', 'name': '回收达人', 'icon': '♻️', 'description': '全面回收利用'},
        {'id': 'local_food', 'name': '本地食材', 'icon': '🍅', 'description': '支持本地农业'}
    ]

    for theme in themes:
        count = Group.query.filter_by(theme=theme['id']).count()
        theme['group_count'] = count

    return jsonify({'themes': themes})


@group_bp.route('/create', methods=['POST'])
@token_required
def create_group(current_user):
    data = request.get_json()

    name = data.get('name')
    theme = data.get('theme', 'no_plastic')
    goal_days = data.get('goal_days', 7)
    max_members = data.get('max_members', 100)
    description = data.get('description')

    if not name:
        return jsonify({'error': 'Group name is required'}), 400

    start_date = date.today()
    end_date = start_date + timedelta(days=goal_days)

    group = Group(
        name=name,
        theme=theme,
        description=description,
        goal_days=goal_days,
        start_date=start_date,
        end_date=end_date,
        created_by=current_user.id,
        max_members=max_members
    )

    db.session.add(group)
    db.session.flush()

    membership = GroupMember(
        group_id=group.id,
        user_id=current_user.id,
        is_active=True
    )
    db.session.add(membership)
    db.session.commit()

    return jsonify(group.to_dict()), 201


@group_bp.route('/<int:group_id>', methods=['GET'])
@token_required
def get_group(current_user, group_id):
    group = Group.query.get_or_404(group_id)
    group_dict = group.to_dict()

    member = GroupMember.query.filter_by(
        group_id=group_id,
        user_id=current_user.id
    ).first()
    group_dict['is_member'] = member is not None

    if member:
        group_dict['my_progress'] = {
            'completed_days': member.completed_days,
            'total_carbon_saved': round(member.total_carbon_saved, 2)
        }

    members = GroupMember.query.filter_by(
        group_id=group_id,
        is_active=True
    ).order_by(GroupMember.total_carbon_saved.desc()).limit(10).all()

    group_dict['leaderboard'] = [
        {
            'rank': i + 1,
            'user': m.user.to_dict() if m.user else None,
            'total_carbon_saved': round(m.total_carbon_saved, 2),
            'completed_days': m.completed_days
        }
        for i, m in enumerate(members)
    ]

    heatmap = CarbonCalculator.calculate_heatmap_data(
        group_id=group_id,
        start_date=group.start_date,
        end_date=group.end_date or date.today()
    )
    group_dict['heatmap'] = heatmap

    total_carbon = sum(
        m.total_carbon_saved
        for m in GroupMember.query.filter_by(group_id=group_id, is_active=True).all()
    )
    group_dict['group_total_carbon'] = round(total_carbon, 2)

    return jsonify(group_dict)


@group_bp.route('/<int:group_id>/join', methods=['POST'])
@token_required
def join_group(current_user, group_id):
    group = Group.query.get_or_404(group_id)

    existing = GroupMember.query.filter_by(
        group_id=group_id,
        user_id=current_user.id
    ).first()

    if existing:
        existing.is_active = True
        db.session.commit()
        return jsonify(existing.to_dict())

    member_count = GroupMember.query.filter_by(
        group_id=group_id,
        is_active=True
    ).count()

    if member_count >= group.max_members:
        return jsonify({'error': 'Group is full'}), 400

    membership = GroupMember(
        group_id=group_id,
        user_id=current_user.id,
        is_active=True
    )

    db.session.add(membership)
    db.session.commit()

    return jsonify(membership.to_dict()), 201


@group_bp.route('/<int:group_id>/leave', methods=['POST'])
@token_required
def leave_group(current_user, group_id):
    membership = GroupMember.query.filter_by(
        group_id=group_id,
        user_id=current_user.id
    ).first_or_404()

    membership.is_active = False
    db.session.commit()

    return jsonify({'message': 'Successfully left the group'})


@group_bp.route('/<int:group_id>/members', methods=['GET'])
@token_required
def get_members(current_user, group_id):
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    query = GroupMember.query.filter_by(
        group_id=group_id,
        is_active=True
    ).order_by(GroupMember.total_carbon_saved.desc())

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    members = []
    for i, m in enumerate(pagination.items):
        members.append({
            'rank': (page - 1) * per_page + i + 1,
            'user': m.user.to_dict() if m.user else None,
            'total_carbon_saved': round(m.total_carbon_saved, 2),
            'completed_days': m.completed_days,
            'joined_at': m.joined_at.isoformat()
        })

    return jsonify({
        'members': members,
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    })

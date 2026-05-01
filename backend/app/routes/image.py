from flask import Blueprint, request, jsonify, current_app
from app.models import db, Activity, ActivityRecord
from app.routes.auth import token_required
from app.services import ImageRecognizer, GamificationService, CarbonCalculator
from datetime import date, datetime
import os
import uuid

image_bp = Blueprint('image', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@image_bp.route('/analyze', methods=['POST'])
@token_required
def analyze_image(current_user):
    if 'image' not in request.files:
        return jsonify({'error': 'No image provided'}), 400

    file = request.files['image']

    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if not file or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type'}), 400

    image_data = file.read()

    recognizer = ImageRecognizer()
    analysis = recognizer.analyze_image(image_data)

    suggestion = recognizer.get_carbon_suggestion(analysis)
    analysis['suggestion'] = suggestion

    group_id = request.form.get('group_id')

    if analysis.get('primary'):
        primary = analysis['primary']
        carbon_impact = primary.get('carbon_impact', 0)

        if carbon_impact < 0:
            activity_type = get_activity_type_from_category(primary.get('category'))
            value = abs(carbon_impact)

            activity = Activity.query.filter_by(type=activity_type, is_active=True).first()

            if not activity:
                activity = Activity(
                    type=activity_type,
                    name=primary.get('name', activity_type),
                    carbon_factor=abs(carbon_impact),
                    description=f'识别到{primary.get("name")}'
                )
                db.session.add(activity)
                db.session.commit()

            carbon_saved = abs(carbon_impact)

            activity_date = date.today()

            record = ActivityRecord(
                user_id=current_user.id,
                activity_id=activity.id,
                group_id=group_id,
                activity_date=activity_date,
                activity_time=datetime.utcnow(),
                value=1.0,
                carbon_saved=carbon_saved,
                image_analysis=analysis
            )

            db.session.add(record)

            current_user.total_carbon_saved += carbon_saved
            current_user.total_activities += 1

            GamificationService.calculate_streak(current_user, activity_date)

            db.session.commit()

            achievements = GamificationService.check_achievements(current_user)
            discount = GamificationService.unlock_merchant_discount(current_user)

            analysis['activity_recorded'] = True
            analysis['carbon_saved'] = round(carbon_saved, 4)

            if achievements:
                analysis['achievements_unlocked'] = achievements
            if discount:
                analysis['discount_unlocked'] = discount

    return jsonify(analysis)


@image_bp.route('/analyze/base64', methods=['POST'])
@token_required
def analyze_base64(current_user):
    data = request.get_json()

    if not data or 'image' not in data:
        return jsonify({'error': 'No image provided'}), 400

    import base64
    try:
        image_data = base64.b64decode(data['image'])
    except Exception as e:
        return jsonify({'error': f'Invalid base64: {str(e)}'}), 400

    recognizer = ImageRecognizer()
    analysis = recognizer.analyze_image(image_data)

    suggestion = recognizer.get_carbon_suggestion(analysis)
    analysis['suggestion'] = suggestion

    group_id = data.get('group_id')

    if analysis.get('primary'):
        primary = analysis['primary']
        carbon_impact = primary.get('carbon_impact', 0)

        if carbon_impact < 0:
            activity_type = get_activity_type_from_category(primary.get('category'))
            carbon_saved = abs(carbon_impact)

            activity = Activity.query.filter_by(type=activity_type, is_active=True).first()

            if not activity:
                activity = Activity(
                    type=activity_type,
                    name=primary.get('name', activity_type),
                    carbon_factor=carbon_saved,
                    description=f'识别到{primary.get("name")}'
                )
                db.session.add(activity)
                db.session.commit()

            activity_date = date.today()

            record = ActivityRecord(
                user_id=current_user.id,
                activity_id=activity.id,
                group_id=group_id,
                activity_date=activity_date,
                activity_time=datetime.utcnow(),
                value=1.0,
                carbon_saved=carbon_saved,
                image_analysis=analysis
            )

            db.session.add(record)

            current_user.total_carbon_saved += carbon_saved
            current_user.total_activities += 1

            GamificationService.calculate_streak(current_user, activity_date)

            db.session.commit()

            achievements = GamificationService.check_achievements(current_user)
            discount = GamificationService.unlock_merchant_discount(current_user)

            analysis['activity_recorded'] = True
            analysis['carbon_saved'] = round(carbon_saved, 4)

            if achievements:
                analysis['achievements_unlocked'] = achievements
            if discount:
                analysis['discount_unlocked'] = discount

    return jsonify(analysis)


def get_activity_type_from_category(category: str) -> str:
    mapping = {
        'plastic': 'no_plastic',
        'food': 'vegetarian',
        'transport': 'biking',
        'energy': 'energy_saving',
        'eco': 'recycling',
        'paper': 'recycling'
    }
    return mapping.get(category, 'recycling')

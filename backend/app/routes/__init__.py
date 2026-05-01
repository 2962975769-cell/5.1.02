from flask import Blueprint
from app.routes.auth import auth_bp
from app.routes.activity import activity_bp
from app.routes.group import group_bp
from app.routes.image import image_bp

api = Blueprint('api', __name__)

api.register_blueprint(auth_bp, url_prefix='/auth')
api.register_blueprint(activity_bp, url_prefix='/activity')
api.register_blueprint(group_bp, url_prefix='/group')
api.register_blueprint(image_bp, url_prefix='/image')


def register_routes(app):
    app.register_blueprint(api, url_prefix='/api')

    @app.route('/health')
    def health_check():
        return {'status': 'ok', 'message': 'Sustainable Life API is running'}

    @app.route('/')
    def index():
        return {
            'name': 'Sustainable Life API',
            'version': '1.0.0',
            'endpoints': {
                'auth': '/api/auth',
                'activity': '/api/activity',
                'group': '/api/group',
                'image': '/api/image'
            }
        }

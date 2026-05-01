import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'sustainable-life-secret-key-2024'

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///sustainable_life.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    AMAP_KEY = os.environ.get('AMAP_KEY') or 'your-amap-api-key'

    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-sustainable'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)

    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    MODEL_PATH = os.environ.get('MODEL_PATH') or 'app/models/tflite/mobilenet_v2.tflite'

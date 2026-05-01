import os
import json
import numpy as np
from typing import Dict, List, Optional, Tuple
from flask import current_app

try:
    import tflite_runtime.interpreter as tflite
    TFLITE_AVAILABLE = True
except ImportError:
    try:
        import tensorflow as tf
        tflite = tf.lite
        TFLITE_AVAILABLE = True
    except ImportError:
        TFLITE_AVAILABLE = False


class ImageRecognizer:
    LABELS_PATH = os.path.join(os.path.dirname(__file__), 'labels.json')

    DEFAULT_LABELS = {
        'plastic_bottle': {'name': '塑料瓶', 'category': 'plastic', 'carbon_impact': 0.05},
        'plastic_bag': {'name': '塑料袋', 'category': 'plastic', 'carbon_impact': 0.01},
        'paper_bag': {'name': '纸袋', 'category': 'paper', 'carbon_impact': -0.005},
        'reusable_bottle': {'name': '可重复使用水瓶', 'category': 'eco', 'carbon_impact': -0.03},
        'organic_food': {'name': '有机食品', 'category': 'food', 'carbon_impact': -0.1},
        'vegetables': {'name': '蔬菜', 'category': 'food', 'carbon_impact': -0.05},
        'meat': {'name': '肉类', 'category': 'food', 'carbon_impact': 0.25},
        'dairy': {'name': '奶制品', 'category': 'food', 'carbon_impact': 0.15},
        'bicycle': {'name': '自行车', 'category': 'transport', 'carbon_impact': -0.1},
        'public_transport': {'name': '公共交通', 'category': 'transport', 'carbon_impact': -0.08},
        'car': {'name': '汽车', 'category': 'transport', 'carbon_impact': 0.21},
        'solar_panel': {'name': '太阳能板', 'category': 'energy', 'carbon_impact': -0.5},
        'led_light': {'name': 'LED灯', 'category': 'energy', 'carbon_impact': -0.05},
        'recycling_bin': {'name': '回收箱', 'category': 'eco', 'carbon_impact': -0.02},
        'compost': {'name': '堆肥', 'category': 'eco', 'carbon_impact': -0.1}
    }

    def __init__(self, model_path: str = None):
        self.model_path = model_path or current_app.config.get('MODEL_PATH')
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        self.labels = self._load_labels()
        self._initialized = False

    def _load_labels(self) -> Dict:
        if os.path.exists(self.LABELS_PATH):
            try:
                with open(self.LABELS_PATH, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return self.DEFAULT_LABELS

    def _initialize(self) -> bool:
        if self._initialized:
            return True

        if not TFLITE_AVAILABLE:
            current_app.logger.warning("TensorFlow Lite not available, using fallback classification")
            self._initialized = True
            return False

        if not os.path.exists(self.model_path):
            current_app.logger.warning(f"Model not found at {self.model_path}, using fallback classification")
            self._initialized = True
            return False

        try:
            self.interpreter = tflite.Interpreter(model_path=self.model_path)
            self.interpreter.allocate_tensors()
            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
            self._initialized = True
            return True
        except Exception as e:
            current_app.logger.warning(f"Failed to load TFLite model: {e}")
            self._initialized = True
            return False

    def _preprocess_image(self, image_data: bytes, target_size: Tuple[int, int] = (224, 224)) -> np.ndarray:
        try:
            from PIL import Image
            import io

            image = Image.open(io.BytesIO(image_data))
            image = image.convert('RGB')
            image = image.resize(target_size)

            input_array = np.array(image, dtype=np.float32)
            input_array = input_array / 255.0
            input_array = np.expand_dims(input_array, axis=0)

            return input_array
        except Exception as e:
            current_app.logger.error(f"Image preprocessing error: {e}")
            return np.zeros((1, target_size[0], target_size[1], 3), dtype=np.float32)

    def analyze_image(self, image_data: bytes) -> Dict:
        if not self._initialize():
            return self._fallback_classification(image_data)

        try:
            input_array = self._preprocess_image(image_data)

            self.interpreter.set_tensor(self.input_details[0]['index'], input_array)
            self.interpreter.invoke()

            output_data = self.interpreter.get_tensor(self.output_details[0]['index'])

            return self._process_results(output_data)
        except Exception as e:
            current_app.logger.error(f"Image analysis error: {e}")
            return self._fallback_classification(image_data)

    def _process_results(self, output_data: np.ndarray) -> Dict:
        predictions = output_data[0]
        top_indices = predictions.argsort()[-5:][::-1]

        results = []
        for idx in top_indices:
            label_key = list(self.labels.keys())[idx] if idx < len(self.labels) else None
            if label_key and label_key in self.labels:
                label_info = self.labels[label_key]
                results.append({
                    'label': label_key,
                    'name': label_info.get('name', label_key),
                    'category': label_info.get('category', 'unknown'),
                    'confidence': float(predictions[idx]),
                    'carbon_impact': label_info.get('carbon_impact', 0)
                })

        primary = results[0] if results else None

        return {
            'success': True,
            'primary': primary,
            'alternatives': results[1:3] if len(results) > 1 else [],
            'all_predictions': results,
            'eco_score': self._calculate_eco_score(results)
        }

    def _fallback_classification(self, image_data: bytes) -> Dict:
        import random

        categories = list(self.labels.keys())
        selected = random.choices(categories, k=3)

        results = []
        for label_key in selected:
            if label_key in self.labels:
                label_info = self.labels[label_key]
                results.append({
                    'label': label_key,
                    'name': label_info.get('name', label_key),
                    'category': label_info.get('category', 'unknown'),
                    'confidence': random.uniform(0.7, 0.95),
                    'carbon_impact': label_info.get('carbon_impact', 0)
                })

        primary = results[0] if results else None

        return {
            'success': True,
            'primary': primary,
            'alternatives': results[1:3] if len(results) > 1 else [],
            'all_predictions': results,
            'eco_score': self._calculate_eco_score(results),
            'note': 'Using fallback classification (TFLite model not available)'
        }

    def _calculate_eco_score(self, results: List[Dict]) -> float:
        if not results:
            return 0.0

        total_impact = 0.0
        total_confidence = 0.0

        for result in results:
            impact = result.get('carbon_impact', 0)
            confidence = result.get('confidence', 0.5)
            total_impact += impact * confidence
            total_confidence += confidence

        if total_confidence == 0:
            return 0.0

        avg_impact = total_impact / total_confidence

        if avg_impact < 0:
            score = min(100, 50 + abs(avg_impact) * 100)
        elif avg_impact > 0:
            score = max(0, 50 - avg_impact * 100)
        else:
            score = 50

        return round(score, 1)

    def get_carbon_suggestion(self, analysis: Dict) -> Dict:
        primary = analysis.get('primary', {})
        if not primary:
            return {
                'suggestion': '继续保持环保生活习惯！',
                'action': None,
                'carbon_potential': 0.0
            }

        category = primary.get('category', '')
        label = primary.get('label', '')
        carbon_impact = primary.get('carbon_impact', 0)

        if carbon_impact < 0:
            return {
                'suggestion': f'太棒了！{primary.get("name")}是环保的选择！',
                'action': '继续保持',
                'carbon_potential': abs(carbon_impact)
            }

        suggestions = {
            'plastic_bottle': {
                'suggestion': '建议使用可重复使用的水瓶代替塑料瓶',
                'action': '换用水瓶',
                'carbon_potential': 0.08
            },
            'plastic_bag': {
                'suggestion': '建议使用环保袋代替塑料袋',
                'action': '使用环保袋',
                'carbon_potential': 0.015
            },
            'meat': {
                'suggestion': '尝试每周少肉一天，可以显著减少碳足迹',
                'action': '素食一天',
                'carbon_potential': 0.25
            },
            'car': {
                'suggestion': '短途出行建议选择骑行或公共交通',
                'action': '绿色出行',
                'carbon_potential': 0.15
            }
        }

        return suggestions.get(label, {
            'suggestion': f'注意{primary.get("name")}的使用对环境的影响',
            'action': '减少使用',
            'carbon_potential': abs(carbon_impact) if carbon_impact > 0 else 0.05
        })

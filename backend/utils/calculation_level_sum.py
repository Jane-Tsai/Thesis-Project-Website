from django.conf import settings
import os
import json


BASE_DIR = settings.BASE_DIR
BASELINE_FILE = os.path.join(BASE_DIR, 'models_new', 'baseline_thresholds_new.json')

with open(BASELINE_FILE, 'r', encoding='utf-8') as f:
    BASELINE = json.load(f)

MODEL_KEY_MAP = {
    'if': 'isolation_forest',
    'svm': 'oneclass_svm',
    'xgb': 'xgboost',
    'rf': 'random_forest',
    'lgb': 'lightgbm',
}

# 计算模型的各风险等级总数
def calculation_level_sum(model_name, alarms):
    score_field = f'{model_name}_score'

    # 获取告警等级阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    high, medium, low = 0, 0, 0
    for alarm in alarms:
        score = getattr(alarm, score_field, 0)
        # 无监督模型
        if direction == 'lower':
            if score < alert_levels['high']:  # 分数越小越异常
                high += 1
            elif score < alert_levels['medium']:
                medium += 1
            elif score < alert_levels['low']:
                low += 1
        else:  # 有监督模型
            if score > alert_levels['high']:  # 分数越大越异常
                high += 1
            elif score > alert_levels['medium']:
                medium += 1
            elif score > alert_levels['low']:
                low += 1

    return high, medium, low
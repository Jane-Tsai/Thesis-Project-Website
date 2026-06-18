from django.conf import settings
import numpy as np 
import joblib
import os

BASE_DIR = settings.BASE_DIR
MODEL_DIR = os.path.join(BASE_DIR, 'models')
ENCODER_DIR = os.path.join(MODEL_DIR, 'labelEncoder')
# 无监督模型
UNSUPERVISECD_MODELS = {"model1", "model2"}

REALTIME_MODEL = settings.CONSTANTS.get('REALTIME_MODEL', 'model1')
model_file_map = settings.CONSTANTS.get('model_file_map', {})
model_features = settings.CONSTANTS.get('model_features')


# 对随机森林分数转换成（0，1）之间
def sigmoid(x_val):
    return 1 / (1 + np.exp(-x_val))


# 针对所有模型统一预测
def predict_flow(flow, model_name=REALTIME_MODEL):
    # if和sgd用
    scaler_path = os.path.join(MODEL_DIR, 'scaler.pkl')
    scaler = joblib.load(scaler_path) if os.path.exists(scaler_path) else None 

    # 加载模型
    model_dict = {}
    for key, file in model_file_map.items():
        model_path = os.path.join(MODEL_DIR, file)
        if os.path.exists(model_path):
            model_dict[key] = joblib.load(model_path)
            print(f"✅ 加载模型: {key} -> {model_path}")
        else:
            print(f"❌ 模型文件不存在: {model_path}")
            model_dict[key] = None


    x = [getattr(flow, f) for f in model_features]
    x = np.array(x).reshape(1, -1)

    model = model_dict[model_name]
    if model is None:
        print(f"模型 {model_name} 未加载")
        return False, 0.0
    
    is_unsupervised = model_name in UNSUPERVISECD_MODELS

    # 标准化无监督模型
    if is_unsupervised and scaler is not None:
        x = scaler.transform(x)
    
    # 预测
    try:
        pred = model.predict(x)[0]
        score = 0.0

        # 无监督模型输出异常结果（-1=异常，1=正常）
        if is_unsupervised:
            is_anomaly = (pred==-1)
            
            if model_name == 'model1' and hasattr(model, 'decision_function'):
               raw_score = model.decision_function(x)[0]
               score = 1 - sigmoid(raw_score * 5)
               score = max(0.0, min(1.0, score))
            else: # SVM无分数，根据是否遗产直接给固定分数
                score = 0.85 if is_anomaly else 0.15
        else:
            is_anomaly = (pred==1)  # 1 = 异常，0 = 正常
            if hasattr(model, 'predict_proba'):
                proba = model.predict_proba(x)[0]
                score = float(proba[1]) if len(proba) > 1 else 0.0
    except Exception as e:
        print(f"预测失败: {e}")
        return False, 0.0
    return is_anomaly, score
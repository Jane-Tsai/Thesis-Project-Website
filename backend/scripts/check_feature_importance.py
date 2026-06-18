import joblib
import os
import numpy as np


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR_OLD = os.path.join(BASE_DIR, "models")
MODEL_DIR_NEW = os.path.join(BASE_DIR, "models_new")

# 剔除后特征重要性打印
model_xgb_file = 'model_xgboost.pkl'
model_rf_file = 'model_random_forest.pkl'
model_lgb_file = 'model_lightgbm.pkl'

model_features_old = [
    'hour','is_work_hour','duration',
    'orig_bytes','resp_bytes','orig_ip_bytes','resp_ip_bytes',
    'orig_pkts','resp_pkts','dest_port_zeek',
    'local_orig','local_resp',
    'proto_code','service_code','conn_state_code'
]

model_features_new = [
    'hour', 'is_work_hour', 'duration',
    'orig_bytes', 'resp_bytes', 'resp_ip_bytes',
    'orig_pkts', 'resp_pkts', 'dest_port_zeek',
    'bytes_ratio', 'pkts_ratio', 'bytes_per_pkt', 'is_empty_response',
    'proto_code', 'service_code', 'conn_state_code'
]

best_xgb_old_path = os.path.join(MODEL_DIR_OLD, model_xgb_file)
best_rf_old_path = os.path.join(MODEL_DIR_OLD, model_rf_file)
best_lgb_old_path = os.path.join(MODEL_DIR_OLD, model_lgb_file)

best_xgb_new_path = os.path.join(MODEL_DIR_NEW, model_xgb_file)
best_rf_new_path = os.path.join(MODEL_DIR_NEW, model_rf_file)
best_lgb_new_path = os.path.join(MODEL_DIR_NEW, model_lgb_file)


def check_feature_importance(model_path, model_name, is_run_new):
    print("=" * 60)
    if is_run_new:
        print(f" 剔除后特征重要性分析：{model_name}")
    else:
        print(f" 原始特征重要性分析：{model_name}")
    print("=" * 60)

    model = joblib.load(model_path)
    importance = model.feature_importances_
    if is_run_new:
        features_name = model_features_new
    else:
        features_name = model_features_old

    # 排序
    indices = np.argsort(importance)[::-1]

    print(f"\n   Top 10 重要特征:")
    for i in range(min(10, len(importance))):
        idx = indices[i]
        print(f"   {i+1}. {features_name[idx]}: {importance[idx]:.4f}")
    

    # 判断是否集中
    max_imp = importance.max()
    max_idx = importance.argmax()

    if model_name == 'LightGBM':
        total = importance.sum()
        ratio = max_imp / total if total > 0 else 0

        if ratio > 0.5:
            print(f"\n警告: 特征 '{features_name[max_idx]}' 重要性 = {max_imp:.0f} 占据 {ratio:.2%} 的重要性")
        elif ratio > 0.3:
            print(f"\n注意: 特征 '{features_name[max_idx]}' 重要性 = {max_imp:.0f} 占据 {ratio:.2%} 的重要性")
        else:
            print(f"\n✅特征分布正常，最高重要性 {max_imp} 占比 {ratio:.2%}")
    else:
        if max_imp > 0.5:
            print(f"\n警告: 特征 '{features_name[max_idx]}' 重要性 = {max_imp:.4f} (>50%)")
        elif max_imp > 0.3:
            print(f"\n注意: 特征 '{features_name[max_idx]}' 重要性 = {max_imp:.4f} (>30%)")
        else:
            print(f"\n✅特征分布正常，最高重要性 {max_imp:.4f}")

    print('='*60)

    return importance


if __name__ == '__main__':
    models = {
        'old': [
            (best_xgb_old_path, "XGBoost"),
            (best_rf_old_path, "RandomForest"),
            (best_lgb_old_path, "LightGBM"),
        ],
        'new': [
            (best_xgb_new_path, "XGBoost"),
            (best_rf_new_path, "RandomForest"),
            (best_lgb_new_path, "LightGBM"),
        ]
    }

    for model_path, model_name in models['old']:
        if os.path.exists(model_path):
            check_feature_importance(model_path, model_name, is_run_new=False)
        else:
            print(f"模型文件不存在: {model_path}")

    for model_path, model_name in models['new']:
        if os.path.exists(model_path):
            check_feature_importance(model_path, model_name, is_run_new=True)
        else:
            print(f"模型文件不存在: {model_path}")












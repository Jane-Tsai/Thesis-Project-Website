import numpy as np


def analyze_feature_importance(model, X_train, model_name):
    """分析并打印特征重要性"""
    importance = model.feature_importances_
    if hasattr(X_train, 'columns'):
        feature_names = X_train.columns
    else:
        feature_names = [f"feature_{i}" for i in range(len(importance))]
    
    indices = np.argsort(importance)[::-1]
    print(f"   {model_name} Top 10 重要特征:")
    for i in range(min(10, len(importance))):
        idx = indices[i]
        print(f"   {i+1}. {feature_names[idx]}: {importance[idx]:.4f}")
    
    max_imp = importance.max()
    max_idx = importance.argmax()
    
    if model_name == 'LightGBM': # 针对LightGBM的分裂次数
        total = importance.sum()
        ratio = max_imp / total if total > 0 else 0
        if ratio > 0.5:
            print(f"\n警告: 特征 '{feature_names[max_idx]}' 重要性 = {max_imp} 占据 {ratio:.2%} 的重要性")
        elif ratio > 0.3:
            print(f"\n注意: 特征 '{feature_names[max_idx]}' 重要性 = {max_imp} 占据 {ratio:.2%} 的重要性")
        else:
            print(f"\n✅特征分布正常，最高重要性 {max_imp} 占比 {ratio:.2%}")
    else:
        if max_imp > 0.5:
            print(f"\n警告: 特征 '{feature_names[max_idx]}' 重要性 = {max_imp:.4f} (>50%)")
        elif max_imp > 0.3:
            print(f"\n注意: 特征 '{feature_names[max_idx]}' 重要性 = {max_imp:.4f} (>30%)")
        else:
            print(f"\n✅特征分布正常，最高重要性 {max_imp:.4f}")

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sklearn.metrics import f1_score, accuracy_score, roc_auc_score
from machineLearning.Generalization_experiment.feature_engineering_new import feature_engineering_new
from machineLearning.feature_engineering import feature_engineering
import numpy as np
import joblib

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR_OLD = os.path.join(BASE_DIR, "models")
MODEL_DIR_NEW = os.path.join(BASE_DIR, "models_new")
old_scaler_path = os.path.join(MODEL_DIR_OLD, 'scaler.pkl')
new_scaler_path = os.path.join(MODEL_DIR_NEW, 'scaler.pkl')

model_if_file = 'model_isolation_forest.pkl'
model_svm_file = 'model_oneclass_svm.pkl'
model_xgb_file = 'model_xgboost.pkl'
model_rf_file = 'model_random_forest.pkl'
model_lgb_file = 'model_lightgbm.pkl'

model_if_old = os.path.join(MODEL_DIR_OLD, model_if_file)
model_svm_old = os.path.join(MODEL_DIR_OLD, model_svm_file)
model_xgb_old = os.path.join(MODEL_DIR_OLD, model_xgb_file)
model_rf_old = os.path.join(MODEL_DIR_OLD, model_rf_file)
model_lgb_old = os.path.join(MODEL_DIR_OLD, model_lgb_file)

model_if_new = os.path.join(MODEL_DIR_NEW, model_if_file)
model_svm_new = os.path.join(MODEL_DIR_NEW, model_svm_file)
model_xgb_new = os.path.join(MODEL_DIR_NEW, model_xgb_file)
model_rf_new = os.path.join(MODEL_DIR_NEW, model_rf_file)
model_lgb_new = os.path.join(MODEL_DIR_NEW, model_lgb_file)


IS_RUN_NEW = True
merged_path = "G:/internal_threat_dectection/UWF-ZeekDataSum25-2/csv/merged_total.csv"


def check_overfitting(model, model_name, X_train, X_test, y_train, y_test, is_unsupervised=False, threshold=None, direction='lower'):
    print("="*60)
    print(f" 过拟合检验：{model_name}")
    print("="*60)
    
    # 预测结果
    if is_unsupervised:  
        scores_train = model.decision_function(X_train)
        scores_test  = model.decision_function(X_test)
        
        # 训练集阈值
        if threshold is None:
            threshold = np.percentile(scores_train, 10)

        # 判断异常
        if direction == 'lower':
            y_train_pred = (scores_train < threshold).astype(int)
            y_test_pred  = (scores_test < threshold).astype(int)
            train_auc = roc_auc_score(y_train, -scores_train)
            test_auc = roc_auc_score(y_test, -scores_test)
        else:
            y_train_pred = (scores_train > threshold).astype(int)
            y_test_pred  = (scores_test > threshold).astype(int)
            train_auc = roc_auc_score(y_train, scores_train)
            test_auc = roc_auc_score(y_test, scores_test)

        # 分数分布分析
        print("\n✅ 分数分布分析:")
        print(f"  训练集: min={scores_train.min():.4f}, max={scores_train.max():.4f}, mean={scores_train.mean():.4f}, std={scores_train.std():.4f}")
        print(f"  测试集: min={scores_test.min():.4f}, max={scores_test.max():.4f}, mean={scores_test.mean():.4f}, std={scores_test.std():.4f}")
        
        # 异常率分析
        train_anomaly_rate = y_train_pred.mean()
        test_anomaly_rate = y_test_pred.mean()
        print('\n✅ 异常率分析:')
        print(f"  训练集异常率: {train_anomaly_rate:.2%}")
        print(f"  测试集异常率: {test_anomaly_rate:.2%}")
        print(f"  差异: {abs(train_anomaly_rate - test_anomaly_rate)*100:.2f}%")
        
        # AUC分析
        print('\n✅ AUC分析:')
        print(f'  训练集 AUC: {train_auc:.4f}')
        print(f'  测试集 AUC: {test_auc:.4f}')
        print(f'  AUC 差距: {abs(train_auc - test_auc):.4f}')
    else:
        y_train_pred = model.predict(X_train)
        y_test_pred = model.predict(X_test)

        # AUC分析
        if hasattr(model, 'predict_proba'):
            train_proba = model.predict_proba(X_train)[:, 1]
            test_proba = model.predict_proba(X_test)[:, 1]

            train_auc = roc_auc_score(y_train, train_proba)
            test_auc = roc_auc_score(y_test, test_proba)

            print('\n✅ AUC分析:')
            print(f'训练集AUC: {train_auc:.4f}')
            print(f'测试集AUC: {test_auc:.4f}')
            print(f'AUC差距: {abs(train_auc - test_auc):.4f}')

            print('\n✅ 概率分布分析:')
            print(f"  训练集: min={train_proba.min():.4f}, max={train_proba.max():.4f}, mean={train_proba.mean():.4f}")
            print(f"  测试集: min={test_proba.min():.4f}, max={test_proba.max():.4f}, mean={test_proba.mean():.4f}")    

            zero_ratio_train = (train_proba < 0.01).mean()
            one_ratio_train  = (train_proba > 0.99).mean()
            zero_ratio_test  = (test_proba < 0.01).mean()
            one_ratio_test   = (test_proba > 0.99).mean()
            
            print('\n✅ 两极分化比例分析:')
            print(f"    训练集: ≈0比例={zero_ratio_train:.2%}, ≈1比例={one_ratio_train:.2%}")
            print(f"    测试集: ≈0比例={zero_ratio_test:.2%}, ≈1比例={one_ratio_test:.2%}")
            
            if zero_ratio_test > 0.8:
                print(f"  ⚠️ 警告: 测试集 {zero_ratio_test:.1%} 的概率接近0，模型过于保守")

            extreme_high_mask = test_proba > 0.99
            extreme_low_mask = test_proba < 0.01
            extreme_mask = extreme_high_mask | extreme_low_mask
            
            if extreme_mask.sum() > 0:
                extreme_acc = accuracy_score(y_test[extreme_mask], (test_proba[extreme_mask] > 0.5).astype(int))
                high_acc = accuracy_score(y_test[extreme_high_mask], np.ones_like(y_test[extreme_high_mask])) if extreme_high_mask.sum() > 0 else None
                low_acc = accuracy_score(y_test[extreme_low_mask], np.zeros_like(y_test[extreme_low_mask])) if extreme_low_mask.sum() > 0 else None
                
                print('\n✅ 极端概率样本验证（过拟合核心指标）:')
                print(f"  极端样本占比: {extreme_mask.mean():.2%}")
                print(f"  极端样本准确率: {extreme_acc:.2%}")
                if extreme_high_mask.sum() > 0:
                    print(f"    - 预测>0.99样本: {extreme_high_mask.sum()}个, 准确率={high_acc:.2%}")
                if extreme_low_mask.sum() > 0:
                    print(f"    - 预测<0.01样本: {extreme_low_mask.sum()}个, 准确率={low_acc:.2%}")
                # 过拟合判断
                if extreme_acc < 0.85 and extreme_mask.mean() > 0.1:
                    print(f"  ⚠️ 过拟合警告: {extreme_mask.mean():.1%}的样本预测极端但准确率仅{extreme_acc:.1%}")


    # 计算指标
    train_f1 = f1_score(y_train, y_train_pred, zero_division=0)
    test_f1 = f1_score(y_test, y_test_pred, zero_division=0)
    f1_diff = abs(train_f1 - test_f1)

    train_acc = accuracy_score(y_train, y_train_pred)
    test_acc = accuracy_score(y_test, y_test_pred)
    acc_diff = abs(train_acc - test_acc)
    
    print(f"训练集 F1: {train_f1:.4f}, 准确率: {train_acc*100:.2f}%")
    print(f"测试集 F1: {test_f1:.4f},  准确率: {test_acc*100:.2f}%")
    print(f"差距:  F1 {f1_diff:.4f},  准确率 {acc_diff*100:.2f}%")
     
    # 过拟合等级
    level = ""
    if f1_diff <= 0.02:
        level = "✅ F1差距<=0.02，无过拟合（优秀）"
    elif f1_diff <= 0.05:
        level = "✅ F1差距在[0.02,0.05]，轻微过拟合（可接受）"
    elif f1_diff <= 0.10:
        level = "⚠️ F1差距在[0.05, 0.10]，中度过拟合（需要优化）"
    elif f1_diff <= 0.15:
        level = "🛑 F1差距在[0.10, 0.15]，高度过拟合（建议调参）"
    else:
        level = "🚨 F1差距在[0.15, 1]，严重过拟合（模型失效）"

    print(f"过拟合等级 : {level}")
    print("="*60+'\n')

    return {
        "model": model_name,
        "train_acc": round(train_acc, 6),
        "test_acc": round(test_acc, 6),
        "train_f1": round(train_f1,6),
        "test_f1": round(test_f1,6),
        "f1_diff": round(f1_diff,6),
        "level": level
    }



if __name__ == '__main__':
    X_train_old, X_test_old, y_train_old, y_test_old = feature_engineering(merged_path)
    X_train_new, X_test_new, y_train_new, y_test_new = feature_engineering_new(merged_path)
    
    # 加载标准化器
    old_scaler = joblib.load(old_scaler_path)
    new_scaler = joblib.load(new_scaler_path)
    
    X_train_scaled_old = old_scaler.transform(X_train_old)
    X_test_scaled_old = old_scaler.transform(X_test_old)
    X_train_scaled_new = new_scaler.transform(X_train_new)
    X_test_scaled_new = new_scaler.transform(X_test_new)

    print('\n'+'='*60)
    print('开始全模型过拟合检验')
    print('='*60)

    model = {
        'if': 'IsolationForest',
        'svm': 'OneClassSVM',
        'xgb': 'XGBoost',
        'rf': 'RandomForest',
        'lgb': 'LightGBM'
    }

    print('原始特征集过拟合检验：')
    check_overfitting(joblib.load(model_if_old), model['if'], X_train_scaled_old, X_test_scaled_old, y_train_old, y_test_old, is_unsupervised=True)
    check_overfitting(joblib.load(model_svm_old), model['svm'], X_train_scaled_old, X_test_scaled_old, y_train_old, y_test_old, is_unsupervised=True)
    check_overfitting(joblib.load(model_xgb_old), model['xgb'], X_train_old, X_test_old, y_train_old, y_test_old)
    check_overfitting(joblib.load(model_rf_old), model['rf'], X_train_old, X_test_old, y_train_old, y_test_old)
    check_overfitting(joblib.load(model_lgb_old), model['lgb'], X_train_old, X_test_old, y_train_old, y_test_old)

    print('剔除后特征集过拟合检验：')
    check_overfitting(joblib.load(model_if_new), model['if'], X_train_scaled_new, X_test_scaled_new, y_train_new, y_test_new, is_unsupervised=True)
    check_overfitting(joblib.load(model_svm_new), model['svm'], X_train_scaled_new, X_test_scaled_new, y_train_new, y_test_new, is_unsupervised=True)
    check_overfitting(joblib.load(model_xgb_new), model['xgb'], X_train_new, X_test_new, y_train_new, y_test_new)
    check_overfitting(joblib.load(model_rf_new), model['rf'], X_train_new, X_test_new, y_train_new, y_test_new)
    check_overfitting(joblib.load(model_lgb_new), model['lgb'], X_train_new, X_test_new, y_train_new, y_test_new)

    print('🎉全模型过拟合检验完成！')
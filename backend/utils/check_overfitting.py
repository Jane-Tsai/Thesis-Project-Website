from sklearn.metrics import f1_score, accuracy_score, roc_auc_score
import numpy as np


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
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
from detection.models import NetworkFlow
import numpy as np


"""跨数据集预测效果评估"""
def evaluate_cross_dataset_predictions():
    print("\n" + "=" * 100)
    print(" 跨数据集预测效果评估")
    print("=" * 100)
    
    total = NetworkFlow.objects.count()

    if total == 0:
        print("⚠️ 数据库中没有数据")
        return
    
    print(f"评估数据量: {total:,} 条\n")
    
    # 各模型评估
    models = {
        'if': ('Isolation Forest', '无监督'),
        'svm': ('OneClass SVM', '无监督'), 
        'xgb': ('XGBoost', '有监督'),
        'rf': ('RandomForest', '有监督'),
        'lgb': ('LightGBM', '有监督')
    }
    
    results = []
    
    for model_key, (model_name, model_type) in models.items():
        print(f"  正在评估 {model_name}")

        anomaly_field = f'{model_key}_is_anomaly'
        score_field = f'{model_key}_score'

        # 获取真实标签和预测标签
        y_true = []
        y_pred = []
        y_scores = []
        
        # 用 iterator 流式读取，避免内存溢出
        flows = NetworkFlow.objects.all().iterator(chunk_size=50000)
        for flow in flows:
            real_label = flow.real_label
            pred_label = 1 if getattr(flow, anomaly_field) else 0
            score = getattr(flow, score_field)
            
            if real_label is not None:
                y_true.append(real_label)
                y_pred.append(pred_label)
                y_scores.append(score)
        
        if len(y_true) == 0:
            print(f"    注意：{model_name} 没有有效数据")
            continue
        
        y_true = np.array(y_true)
        y_pred = np.array(y_pred)
        y_scores = np.array(y_scores)
        
        # 计算指标
        acc = accuracy_score(y_true, y_pred)
        prec = precision_score(y_true, y_pred, zero_division=0)
        rec = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        
        # 计算 AUC（需要分数）
        if len(np.unique(y_true)) > 1:
            if model_type == '无监督':
                auc = roc_auc_score(y_true, -y_scores)
            else:
                auc = roc_auc_score(y_true, y_scores)
        else:
            auc = 0.0
        
        # 计算误报率
        cm = confusion_matrix(y_true, y_pred)
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
            fpr = fp / (fp + tn) if (fp + tn) > 0 else 0
        else:
            tn = fp = fn = tp = 0
            fpr = 0
        
        results.append({
            'name': model_name,
            'key': model_key,
            'acc': acc,
            'prec': prec,
            'rec': rec,
            'f1': f1,
            'auc': auc,
            'fpr': fpr,
            'tp': tp,
            'tn': tn,
            'fp': fp,
            'fn': fn
        })

        print(f"    ✅ 完成，准确率: {acc*100:.2f}%")
    
    if len(results) == 0:
        print("⚠️ 没有可评估的模型结果")
        return
    
    # 打印表格
    print("\n" + "=" * 100)
    print(f"{'模型':<17} {'准确率':<15} {'精确率':<8} {'召回率':<10} {'F1':<10} {'AUC':<12} {'误报率':<12}")
    print("-" * 100)
    
    for r in results:
        print(f"{r['name']:<17} {r['acc']:<17.6f} {r['prec']:<12.6f} {r['rec']:<12.6f} {r['f1']:<12.6f} {r['auc']:<12.6f} {r['fpr']:<12.6f}")
    
    print("-" * 100)
    
    # 打印混淆矩阵汇总
    print("\n✅ 混淆矩阵汇总:")
    print(f"{'模型':<17} {'TP':<15} {'TN':<10} {'FP':<10} {'FN':<10}")
    print("-" * 100)
    for r in results:
        print(f"{r['name']:<17} {r['tp']:<15} {r['tn']:<10} {r['fp']:<10} {r['fn']:<10}")
    
    # 找出最佳模型
    print("\n✅ 最佳模型:")
    best_f1 = max(results, key=lambda x: x['f1'])
    best_auc = max(results, key=lambda x: x['auc'])
    best_acc = max(results, key=lambda x: x['acc'])
    best_prec = max(results, key=lambda x: x['prec'])
    best_rec = max(results, key=lambda x: x['rec'])
    best_fpr = min(results, key=lambda x: x['fpr'])
    
    print(f"  F1分数最高:   {best_f1['name']} ({best_f1['f1']:.4f})")
    print(f"  AUC最高:      {best_auc['name']} ({best_auc['auc']:.4f})")
    print(f"  召回率最高:   {best_rec['name']} ({best_rec['rec']:.4f})")
    print(f"  准确率最高:   {best_acc['name']} ({best_acc['acc']*100:.2f}%)")
    print(f"  精确率最高:   {best_prec['name']} ({best_prec['prec']:.4f})")
    print(f"  误报率最低:   {best_fpr['name']} ({best_fpr['fpr']*100:.2f}%)")
    
    print("=" * 100)
    
    return results
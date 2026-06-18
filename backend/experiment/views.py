from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from utils.return_format import success_response, error_response
from django.conf import settings
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, roc_curve
from detection.models import NetworkFlow
from django.db.models import Count, Q
import numpy as np
import os
import json
import traceback
import joblib

BASE_DIR = settings.BASE_DIR
results_old = os.path.join(BASE_DIR, 'results', 'predictions.npz')
baseline_old = os.path.join(BASE_DIR, 'models', 'baseline_thresholds.json')
results_new = os.path.join(BASE_DIR, 'results_new', 'predictions.npz')
baseline_new = os.path.join(BASE_DIR, 'models_new', 'baseline_thresholds_new.json')

with open(baseline_new, 'r', encoding='utf-8') as f:
    BASELINE = json.load(f)

model_key_map = {
    'if': 'isolation_forest',
    'svm': 'oneclass_svm',
    'xgb': 'xgboost',
    'rf': 'random_forest',
    'lgb': 'lightgbm'
}


# 获取模型训练结果
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def experiment_train_results(request):
    if not os.path.exists(results_new) or not os.path.exists(results_old):
        return error_response(message='训练结果文件不存在, 请检查是否有模型训练结果文件', code=404)
    
    try:
        models = [
            {'key': 'IF', 'name': '孤立森林', 'type': '无监督', 'pred_key': 'y_pred_if', 'score_key': 'score_if'},
            {'key': 'SVM', 'name': 'OneClass SVM', 'type': '无监督', 'pred_key': 'y_pred_svm', 'score_key': 'score_svm'},
            {'key': 'XGB', 'name': 'XGBoost', 'type': '有监督', 'pred_key': 'y_pred_xgb', 'score_key': 'prob_xgb'},
            {'key': 'RF', 'name': '随机森林', 'type': '有监督', 'pred_key': 'y_pred_rf', 'score_key': 'prob_rf'},
            {'key': 'LGB', 'name': 'LightGBM', 'type': '有监督', 'pred_key': 'y_pred_lgb', 'score_key': 'prob_lgb'},
        ]
        # 预测结果
        data_old = np.load(results_old)
        data_new = np.load(results_new)

        y_test_old = data_old['y_test']
        y_test_new = data_new['y_test']
  
        old_models = calculate_metrics(y_test_old, data_old, models)
        new_models = calculate_metrics(y_test_new, data_new, models)

        old_roc_data = calculate_roc_data(y_test_old, data_old, models)
        new_roc_data = calculate_roc_data(y_test_new, data_new, models)

        # 数据集信息
        dataset_info = {
            'name': 'UWF-ZeekDataSum25-2',
            'train_samples': 36299,
            'test_samples': len(y_test_new),
            'anomaly_ratio': f"{(y_test_new.sum() / len(y_test_new) * 100):.1f}%"
        }   
        
        # 训练结论
        conclusion = generate_train_conclusion(old_models, new_models)
        
        data = {
            'dataset': dataset_info,
            'old_models': old_models,
            'new_models': new_models,
            'old_roc_data': old_roc_data,
            'new_roc_data': new_roc_data,
            'conclusion': conclusion
        }

        return success_response(data=data)
    
    except Exception as e:
        traceback.print_exc()
        return error_response(message=str(e), code=500)


# 计算模型指标
def calculate_metrics(y_true, data, models):
    result = []
    for m in models:
        y_pred = data[m['pred_key']]
        scores = data[m['score_key']]

        acc = float(accuracy_score(y_true, y_pred))
        prec = float(precision_score(y_true, y_pred, zero_division=0))
        rec = float(recall_score(y_true, y_pred, zero_division=0))
        f1 = float(f1_score(y_true, y_pred, zero_division=0))

        # 计算AUC
        if m['type'] == '无监督':
            auc = roc_auc_score(y_true, -scores)  # 分数越小越异常
        else:
            auc = roc_auc_score(y_true, scores)

        # 计算混淆矩阵和误报率
        cm = confusion_matrix(y_true, y_pred)
        tn, fp, fn, tp = cm.ravel() if cm.size == 4 else (0, 0, 0, 0)
        fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

        result.append({
            'key': m['key'],
            'name': m['name'],
            'type': m['type'],
            'accuracy': round(acc, 6),     
            'precision': round(prec, 6),
            'recall': round(rec, 6),
            'f1': round(f1, 6),
            'auc': round(auc, 6),
            'fpr': round(fpr, 6),       
            'cm': cm.tolist() if cm.size == 4 else [[0, 0], [0, 0]]
        })
    
    return result

def calculate_roc_data(y_true, data, models):
    """计算 ROC 曲线数据"""
    roc_data = {}
    for m in models:
        scores = data[m['score_key']]
        
        if m['type'] == '无监督':
            scores = -scores
        
        fpr, tpr, thresholds = roc_curve(y_true, scores)
        
        # 降采样，保留约50个点
        if len(fpr) > 50:
            indices = np.linspace(0, len(fpr)-1, 50, dtype=int)
            fpr = fpr[indices]
            tpr = tpr[indices]
        
        roc_data[m['key']] = {
            'fpr': fpr.tolist(),
            'tpr': tpr.tolist()
        }
    
    return roc_data

# 生成训练结论
def generate_train_conclusion(old_models, new_models):
    if_old = next((m for m in old_models if m['key'] == 'IF'), None)
    if_new = next((m for m in new_models if m['key'] == 'IF'), None)
    
    svm_old = next((m for m in old_models if m['key'] == 'SVM'), None)
    svm_new = next((m for m in new_models if m['key'] == 'SVM'), None)

    xgb_old = next((m for m in old_models if m['key'] == 'XGB'), None)
    xgb_new = next((m for m in new_models if m['key'] == 'XGB'), None)

    rf_old = next((m for m in old_models if m['key'] == 'RF'), None)
    rf_new = next((m for m in new_models if m['key'] == 'RF'), None)
    
    lgb_old = next((m for m in old_models if m['key'] == 'LGB'), None)
    lgb_new = next((m for m in new_models if m['key'] == 'LGB'), None)

    # 指标变化
    if_recall_old = round(if_old['recall'] * 100, 1) if if_old else 0
    if_recall_new = round(if_new['recall'] * 100, 1) if if_new else 0
    if_recall_change = round(if_recall_new - if_recall_old, 1)
    
    if_fpr_old = round(if_old['fpr'] * 100, 2) if if_old else 0
    if_fpr_new = round(if_new['fpr'] * 100, 2) if if_new else 0
    
    svm_recall = round(svm_new['recall'] * 100, 1) if svm_new else 0
    svm_f1_old = round(svm_old['f1'], 4) if svm_old else 0
    svm_f1_new = round(svm_new['f1'], 4) if svm_new else 0

    xgb_acc_new = round(xgb_new['accuracy'] * 100, 2) if xgb_new else 0
    rf_acc_new = round(rf_new['accuracy'] * 100, 2) if rf_new else 0
    lgb_acc_new = round(lgb_new['accuracy'] * 100, 2) if lgb_new else 0

    sup_accuracies = [m['accuracy'] for m in new_models if m['type'] == '有监督']
    best_acc = round(max(sup_accuracies) * 100, 2) if sup_accuracies else 0

    return {
        # 泄露特征信息
        'leakage_feature': 'orig_ip_bytes',
        'leakage_importance': '33%~36%',
        'lgb_leakage_importance_ratio': '55.94%', 

        # 孤立森林变化
        'if_recall_old': if_recall_old,
        'if_recall_new': if_recall_new,
        'if_recall_change': if_recall_change,
        'if_fpr_old': if_fpr_old,
        'if_fpr_new': if_fpr_new,
        
        # OneClass SVM 变化
        'svm_recall': svm_recall,
        'svm_f1_old': svm_f1_old,
        'svm_f1_new': svm_f1_new,
        
        # 有监督模型
        'xgb_acc': xgb_acc_new,
        'rf_acc': rf_acc_new,
        'lgb_acc': lgb_acc_new,
        'supervised_models': ['XGBoost', '随机森林', 'LightGBM'],
        
        # 新增特征
        'new_features': ['bytes_ratio', 'pkts_ratio', 'bytes_per_pkt', 'is_empty_response'],
        'key_new_feature': 'bytes_per_pkt',
        'key_feature_importance': '23.2%',
        'lgb_key_feature': 'dest_port_zeek', 
        'lgb_key_importance': '80.0'
    }


# 有监督模型的特征重要性 
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def experiment_feature_importance(request):
    model_name = request.GET.get('model', 'rf')
    data_type = request.GET.get('type', 'new')

    supported_models = ['xgb', 'lgb', 'rf']
    
    if model_name not in supported_models:
        return error_response(message=f'模型 {model_name} 不支持特征重要性分析。仅支持 XGBoost、LightGBM、RandomForest', code=400)
    
    old_feature_names = [
        'hour', 'is_work_hour', 'duration',
        'orig_bytes', 'resp_bytes', 'orig_ip_bytes', 'resp_ip_bytes',
        'orig_pkts', 'resp_pkts', 'dest_port_zeek',
        'local_orig', 'local_resp',
        'proto_code', 'service_code', 'conn_state_code'
    ]
    new_model_features = [
        'hour','is_work_hour','duration',
        'orig_bytes','resp_bytes','resp_ip_bytes',
        'orig_pkts','resp_pkts','dest_port_zeek',
        'bytes_ratio', 'pkts_ratio', 'bytes_per_pkt', 'is_empty_response',
        'proto_code','service_code','conn_state_code'
    ]
    
    model_path_map = {
        'xgb': 'model_xgboost.pkl',
        'lgb': 'model_lightgbm.pkl',
        'rf': 'model_random_forest.pkl',
    }

    model_dir_map = {
        'old': 'models',
        'new': 'models_new'
    }

    try:
        model_dir = model_dir_map.get(data_type, 'models_new')
        model_file_name = model_path_map[model_name]
        model_path = os.path.join(settings.BASE_DIR, model_dir, model_file_name)
        
        if not os.path.exists(model_path):
            return error_response(message=f'模型文件不存在: {model_path}', code=404)
        
        model = joblib.load(model_path)
        
        if not hasattr(model, 'feature_importances_'):
            return error_response(message=f'模型 {model_name} 没有特征重要性属性', code=500)
        
        importance = model.feature_importances_
        feature_names = new_model_features if data_type == 'new' else old_feature_names

        if len(importance) != len(feature_names):
            return error_response(message='特征数量不匹配', code=500)
        
        # 排序并取前10
        pairs = sorted(zip(feature_names, importance), key=lambda x: x[1], reverse=True)[:10]
        features = [p[0] for p in pairs]
        values = [round(float(p[1]), 6) for p in pairs]
        
        data = {
            'model': model_name,
            'type': data_type,
            'features': features,
            'importance': values
        }
        return success_response(data=data)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return error_response(message=str(e), code=500)


# 跨数据集泛化分析结果
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def experiment_generalization_results(request):
    total = NetworkFlow.objects.count()

    if total == 0:
        return error_response(message='暂无24数据集流量数据', code=404)
    
    # 统计真实标签分布
    normal = NetworkFlow.objects.filter(real_label=0).count()
    anomaly = NetworkFlow.objects.filter(real_label=1).count()
    
    models = []
    model_configs = [
        ('if', 'Isolation Forest', '无监督'),
        ('svm', 'OneClass SVM', '无监督'),
        ('xgb', 'XGBoost', '集成学习'),
        ('rf', 'RandomForest', '集成学习'),
        ('lgb', 'LightGBM', '集成学习'),
    ]
    
    for model_key, model_name, model_type in model_configs:
        anomaly_field = f'{model_key}_is_anomaly'
        score_field = f'{model_key}_score'

        flows = NetworkFlow.objects.values_list(
            'real_label', 
            anomaly_field, 
            score_field
        )
        y_true = np.array([f[0] for f in flows])
        y_pred = np.array([1 if f[1] else 0 for f in flows])
        scores = np.array([f[2] if f[2] is not None else 0.0 for f in flows])

        # 混淆矩阵统计
        tp = np.sum((y_true == 1) & (y_pred == 1))
        tn = np.sum((y_true == 0) & (y_pred == 0))
        fp = np.sum((y_true == 0) & (y_pred == 1))
        fn = np.sum((y_true == 1) & (y_pred == 0))

        total_pred = tp + tn + fp + fn

        # 计算指标
        acc = (tp + tn) / total_pred * 100 if total_pred > 0 else 0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        rec = tp / (tp + fn) * 100 if (tp + fn) > 0 else 0
        f1 = 2 * prec * (rec / 100) / (prec + (rec / 100)) if (prec + (rec / 100)) > 0 else 0
        fpr = fp / (fp + tn) * 100 if (fp + tn) > 0 else 0
        
        if model_type == '无监督':
            auc = float(roc_auc_score(y_true, -scores))
        else:
            auc = float(roc_auc_score(y_true, scores))

        # 计算异常率
        anomaly_rate = (tp + fp) / total_pred * 100 if total_pred > 0 else 0

        data = {
            'key': model_key,
            'name': model_name,
            'type': model_type,
            'accuracy': round(acc, 2),
            'precision': round(prec, 4),
            'recall': round(rec, 2),
            'f1': round(f1, 4),
            'auc': round(auc, 4),  
            'fpr': round(fpr, 2),
            'anomaly_rate': round(anomaly_rate, 2),
            'tp': int(tp),
            'tn': int(tn),
            'fp': int(fp),
            'fn': int(fn),
            'total': int(total_pred)
        }

        models.append(data)
    
    # 获取训练指标结果
    train_metrics = get_train_metrics()
    
    # 添加训练集指标和衰减率
    for m in models:
        train = train_metrics.get(m['name'], {
            'accuracy': 0, 'precision': 0, 'recall': 0, 'f1': 0, 'auc': 0, 'fpr': 0
        })

        m['train_accuracy'] = train.get('accuracy', 0)
        m['train_precision'] = train.get('precision', 0)
        m['train_recall'] = train.get('recall', 0)
        m['train_f1'] = train.get('f1', 0)
        m['train_auc'] = train.get('auc', 0)
        m['train_fpr'] = train.get('fpr', 0)
        m['accuracy_decay'] = round(m['train_accuracy'] - m['accuracy'], 2)
        m['recall_decay'] = round(m['train_recall'] - m['recall'], 2)
        m['f1_decay'] = round(m['train_f1'] - m['f1'], 4)
        m['auc_decay'] = round(m['train_auc'] - m['auc'], 4)  
        m['fpr_change'] = round(m['fpr'] - m['train_fpr'] * 100, 2)

    # 结论
    best_f1_model = max(models, key=lambda x: x['f1'])
    best_auc_model = max(models, key=lambda x: x['auc'])    
    best_acc_model = max(models, key=lambda x: x['accuracy'])  
    best_recall_model = max(models, key=lambda x: x['recall'])  
    best_precision_model = max(models, key=lambda x: x['precision'])  
    best_fpr_model = min(models, key=lambda x: x['fpr'])   
    
    worst_decay_model = max(models, key=lambda x: x['recall_decay'])
    
    avg_accuracy_decay = sum(m['accuracy_decay'] for m in models) / len(models)
    avg_recall_decay = sum(m['recall_decay'] for m in models) / len(models)
    avg_f1_decay = sum(m['f1_decay'] for m in models) / len(models)
    avg_auc_decay = sum(m['auc_decay'] for m in models) / len(models)

    diagnosis = {
        'total_samples': total,
        'normal_samples': normal,
        'anomaly_samples': anomaly,
        'anomaly_ratio': round(anomaly / total * 100, 2),
        'avg_accuracy_decay': round(avg_accuracy_decay, 2),
        'avg_recall_decay': round(avg_recall_decay, 2),
        'avg_f1_decay': round(avg_f1_decay, 4),
        'avg_auc_decay': round(avg_auc_decay, 4),

        'best_model': best_f1_model['name'],
        'best_f1': best_f1_model['f1'],
        'best_auc': best_auc_model['auc'],
        'best_accuracy': best_acc_model['accuracy'],
        'best_recall': best_recall_model['recall'],
        'best_precision': best_precision_model['precision'],
        'best_fpr': best_fpr_model['fpr'],

        'worst_decay_model': worst_decay_model['name'],
        'worst_recall_decay': worst_decay_model['recall_decay'],
        'conclusion': generate_conclusion(models, best_f1_model, avg_recall_decay)
    }
    
    data = {
        'datasetInfo': {
            'name': 'UWF-ZeekData24 (模拟流量)',
            'total': total,
            'normal': normal,
            'anomaly': anomaly,
            'anomaly_ratio': round(anomaly / total * 100, 2) if total > 0 else 0
        },
        'models': models,
        'diagnosis': diagnosis
    }

    return success_response(data=data)


# 从训练结果文件获取25-2数据集上的指标
def get_train_metrics():
    results_path = os.path.join(settings.BASE_DIR, 'results_new', 'predictions.npz')
    
    if not os.path.exists(results_path):
        return {}
    
    try:
        data = np.load(results_path)
        y_test = data['y_test']
        
        train_metrics = {}
        
        model_configs = [
            ('Isolation Forest', data['y_pred_if'], data['score_if'], '无监督'),
            ('OneClass SVM', data['y_pred_svm'], data['score_svm'], '无监督'),
            ('XGBoost', data['y_pred_xgb'], data['prob_xgb'], '有监督'),
            ('RandomForest', data['y_pred_rf'], data['prob_rf'], '有监督'),
            ('LightGBM', data['y_pred_lgb'], data['prob_lgb'], '有监督')
        ]
        
        for name, y_pred, scores, model_type in model_configs:
            acc = float(accuracy_score(y_test, y_pred)) * 100
            prec = float(precision_score(y_test, y_pred, zero_division=0))
            rec = float(recall_score(y_test, y_pred, zero_division=0)) * 100
            f1 = float(f1_score(y_test, y_pred, zero_division=0))
            
            cm = confusion_matrix(y_test, y_pred)
            if cm.shape == (2, 2):
                tn, fp, fn, tp = cm.ravel()
                fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
            else:
                fpr = 0.0
            
            if model_type == '无监督':
                auc = float(roc_auc_score(y_test, -scores))
            else:
                auc = float(roc_auc_score(y_test, scores))

            train_metrics[name] = {
                'accuracy': round(acc, 2),
                'precision': round(prec, 4),
                'recall': round(rec, 2),
                'f1': round(f1, 4),
                'auc': round(auc, 4),
                'fpr': round(fpr, 4)
            }
        
        return train_metrics
        
    except Exception as e:
        print(f"读取训练指标失败: {e}")
        return {}


# 生成诊断结论
def generate_conclusion(models, best_model, avg_recall_decay):
    rf_model = next((m for m in models if m['name'] == 'RandomForest'), None)
    lgb_model = next((m for m in models if m['name'] == 'LightGBM'), None)
    xgb_model = next((m for m in models if m['name'] == 'XGBoost'), None)

    conclusion = [
        "数据集分布偏移明显，模型泛化性能出现显著分化。",
        "无监督模型（孤立森林、OneClass SVM）虽召回率达100%，但FPR飙升至86%~95%，AUC严重失效，泛化稳定性极差。"
    ]
    if rf_model and lgb_model:
        conclusion.append(
            f"有监督集成模型泛化能力更强，随机森林的AUC={rf_model['auc']:.4f}、F1={rf_model['f1']:.4f}，"
            f"LightGBM的AUC={lgb_model['auc']:.4f}、F1={lgb_model['f1']:.4f}，综合表现最优。"
        )
    
    if xgb_model:
        conclusion.append(
            f"XGBoost 召回率从训练集的 {xgb_model['train_recall']:.1f}% 暴跌至 {xgb_model['recall']:.2f}%，"
            f"在此数据分布下检测能力严重退化，不适用于当前场景。"
        )
    
    conclusion.append(
        f"推荐使用 {best_model['name']} 进行实际内部威胁检测部署，"
        f"其 F1={best_model['f1']:.4f}，AUC={best_model['auc']:.4f}，误报率仅 {best_model['fpr']:.2f}%。"
    )
    
    return conclusion
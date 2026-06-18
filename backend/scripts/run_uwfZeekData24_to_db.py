"""
批量入库, 批量预测, 24数据集部分文件, 均匀映射到90天
- 模拟时间戳: 2026-03-01起90天, 每天条数±20%波动，保留原始时分秒

"""
import pandas as pd
import numpy as np 
import os
import sys
from django.utils import timezone
from django.conf import settings
import joblib
import json
import random
import time
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

from detection.models import NetworkFlow
from machineLearning.model_predict import extract_features_from_row, get_real_label_from_row
from utils.evaluate_cross_dataset_predictions import evaluate_cross_dataset_predictions
from datetime import datetime, timedelta

BASE_DIR = settings.BASE_DIR

DRY_RUN = False  # True:只统计不入库
MERGED_CSV_PATH = os.path.join(BASE_DIR, 'data', 'merged_24.csv')
CHUNK_SIZE = 50000
RANDOM_SEED = 42
SPAN_DAYS = 90  # 映射到90天
# 基准日期
BASE_DATE = datetime(2026, 3, 1)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "models_new")

# 统计变量
stats = {
    'total': 0, 'success': 0, 'skip': 0, 'error': 0,
    'if': {'correct': 0, 'wrong': 0, 'tp': 0, 'tn': 0, 'fp': 0, 'fn': 0},
    'svm': {'correct': 0, 'wrong': 0, 'tp': 0, 'tn': 0, 'fp': 0, 'fn': 0},
    'xgb': {'correct': 0, 'wrong': 0, 'tp': 0, 'tn': 0, 'fp': 0, 'fn': 0},
    'rf': {'correct': 0, 'wrong': 0, 'tp': 0, 'tn': 0, 'fp': 0, 'fn': 0},
    'lgb': {'correct': 0, 'wrong': 0, 'tp': 0, 'tn': 0, 'fp': 0, 'fn': 0},
}

def load_models():
    # if和svm用
    scaler = joblib.load(os.path.join(MODEL_DIR, 'scaler.pkl'))

    # 加载模型
    model_if_file = 'model_isolation_forest.pkl'
    model_svm_file = 'model_oneclass_svm.pkl'
    model_xgb_file = 'model_xgboost.pkl'
    model_rf_file = 'model_random_forest.pkl'
    model_lgb_file = 'model_lightgbm.pkl'

    model_if = joblib.load(os.path.join(MODEL_DIR, model_if_file))
    model_svm = joblib.load(os.path.join(MODEL_DIR, model_svm_file))
    model_xgb = joblib.load(os.path.join(MODEL_DIR, model_xgb_file))
    model_rf = joblib.load(os.path.join(MODEL_DIR, model_rf_file))
    model_lgb = joblib.load(os.path.join(MODEL_DIR, model_lgb_file))
    
    with open(os.path.join(MODEL_DIR, 'baseline_thresholds_new.json'), 'r', encoding='utf-8') as f:
        baseline = json.load(f)
    
    # 训练好的固定阈值
    train_thresholds = {
        'if': baseline['isolation_forest']['anomaly_threshold'],
        'svm': baseline['oneclass_svm']['anomaly_threshold'],
        'xgb': baseline['xgboost']['anomaly_threshold'],
        'rf': baseline['random_forest']['anomaly_threshold'],
        'lgb': baseline['lightgbm']['anomaly_threshold'],
    }
    
    print("=" * 100)
    print("✅ 配置信息")
    print("=" * 100)
    print(f"  数据文件: {MERGED_CSV_PATH}")
    print(f"  基准日期: {BASE_DATE.date()}")
    print(f"  映射天数: {SPAN_DAYS} 天")
    print(f"  随机种子: {RANDOM_SEED}")
    print("=" * 100)
    print("✅ 加载训练集固定阈值:")
    print("-" * 100)
    print(f"  IsolationForest: < {train_thresholds['if']:.4f} → 异常")
    print(f"  OneClassSVM:     < {train_thresholds['svm']:.4f} → 异常")
    print(f"  XGBoost:         > {train_thresholds['xgb']:.6f} → 异常")
    print(f"  RandomForest:    > {train_thresholds['rf']:.6f} → 异常")
    print(f"  LightGBM:        > {train_thresholds['lgb']:.6f} → 异常")
    print("=" * 100)

    _models = {
        'scaler': scaler,
        'if': model_if,
        'svm': model_svm,
        'xgb': model_xgb,
        'rf': model_rf,
        'lgb': model_lgb,
        'train_thresholds': train_thresholds,
    }
    
    return _models

def generate_simulated_timestamps(all_datetimes, n_samples, span_days=90, random_seed=42):
    """
    将打乱后的数据均匀分配到 span_days 天内
    - 每天条数有正常波动(±20%)，不会出现空白天或超级多的情况
    - 保留每条数据原始的时分秒
    - 日期从 2026-03-01 开始
    
    Args:
        all_datetimes: 原始时间列表（只用于提取时分秒）
        n_samples: 总样本数
        span_days: 映射天数
        random_seed: 随机种子
    """
    np.random.seed(random_seed)
    random.seed(random_seed)
    
    # 每天的基础分配量
    base_per_day = n_samples // span_days  # 约 568
    remainder = n_samples % span_days       # 余数
    
    # 为每一天分配样本数（加入 ±20% 的随机波动）
    day_samples = []
    total_allocated = 0
    
    for day in range(span_days):
        if day < span_days - 1:
            # 前 span_days-1 天：基础量 + 波动（±20%）
            fluctuation = np.random.uniform(-0.2, 0.2)
            n = int(base_per_day * (1 + fluctuation))
            # 确保不会太少或太多（限制在 ±30% 内）
            n = max(int(base_per_day * 0.7), min(int(base_per_day * 1.3), n))
        else:
            # 最后一天
            n = n_samples - total_allocated
        
        day_samples.append(n)
        total_allocated += n
    
    # 微调使总数精确等于 n_samples
    diff = n_samples - sum(day_samples)
    if diff != 0:
        # 均匀分配到各天
        for i in range(abs(diff)):
            idx = i % span_days
            if diff > 0:
                day_samples[idx] += 1
            else:
                if day_samples[idx] > int(base_per_day * 0.5):
                    day_samples[idx] -= 1
    
    print(f"  每天样本数: 最小 {min(day_samples)} 条, 最大 {max(day_samples)} 条")
    print(f"  平均每天: {sum(day_samples)/span_days:.1f} 条")
    
    # 为每一天生成时间戳
    timestamps = []
    time_idx = 0
    
    for day_offset, n_day in enumerate(day_samples):
        # 当天的日期
        day_date = BASE_DATE + timedelta(days=day_offset)
        
        # 为当天分配 n_day 个时间戳
        for _ in range(n_day):
            # 取一个时分秒
            t = all_datetimes[time_idx].time()
            time_idx += 1
            
            # 组合日期和时分秒
            dt = datetime.combine(day_date, t)
            aware_dt = timezone.make_aware(dt)
            timestamps.append(aware_dt)
    
    # 按时间排序
    timestamps.sort()
    
    print(f"  时间范围: {timestamps[0]} → {timestamps[-1]}")
    
    return timestamps

def save_random_process_file(all_rows_data, all_scores, all_real_labels):
    print("\n保存打乱后的数据")
    
    # 构建 DataFrame
    df_shuffled = pd.DataFrame([row.to_dict() for row in all_rows_data])
    
    # 添加预测分数
    df_shuffled['if_score'] = all_scores['if']
    df_shuffled['svm_score'] = all_scores['svm']
    df_shuffled['xgb_prob'] = all_scores['xgb']
    df_shuffled['rf_prob'] = all_scores['rf']
    df_shuffled['lgb_prob'] = all_scores['lgb']
    
    # 添加真实标签
    df_shuffled['real_label'] = all_real_labels
    
    # 保存到 CSV
    output_path = MERGED_CSV_PATH.replace('.csv', '_shuffled_with_scores.csv')
    df_shuffled.to_csv(output_path, index=False)
    print(f"  已保存至: {output_path}")
    print(f"  包含列: {df_shuffled.columns.tolist()}")


# 处理合并的24数据集
def process_merged_file():
    models = load_models()
    
    print(f"\n{'='*100}")
    print(f"    处理文件: {MERGED_CSV_PATH}")
    print(f"{'='*100}")

    # 统计文件行数
    print("\n统计文件行数...")
    total_rows = 0
    for chunk in pd.read_csv(MERGED_CSV_PATH, chunksize=CHUNK_SIZE):
        total_rows += len(chunk)
    print(f"  文件总行数: {total_rows:,} 条")

    # 预分配numpy数组
    print("\n预分配内存")
    all_scores = {
        'if': np.zeros(total_rows, dtype=np.float32),
        'svm': np.zeros(total_rows, dtype=np.float32),
        'xgb': np.zeros(total_rows, dtype=np.float32),
        'rf': np.zeros(total_rows, dtype=np.float32),
        'lgb': np.zeros(total_rows, dtype=np.float32),
    }
    all_real_labels = np.zeros(total_rows, dtype=np.int8)
    all_rows_data = [None] * total_rows 
    all_datetimes = [None] * total_rows
    print(f"  预分配内存: {total_rows * 5 * 4 / (1024*1024):.2f} MB")

    print("\n收集全文件预测分数")
    current_idx = 0
    chunk_idx = 0
    
    for chunk in pd.read_csv(MERGED_CSV_PATH, chunksize=CHUNK_SIZE):
        chunk_idx += 1
        n_chunk = len(chunk)
        print(f"  处理块 {chunk_idx}，行数: {n_chunk:,}")
        
        features_list = []
        
        for i, (_, row) in enumerate(chunk.iterrows()):
            try:
                feat = extract_features_from_row(row)
                features_list.append(feat)
                all_rows_data[current_idx] = row
                all_real_labels[current_idx] = get_real_label_from_row(row)
                all_datetimes[current_idx] = pd.to_datetime(row['datetime']) 
                current_idx += 1
            except Exception as e:
                stats['error'] += 1
                if stats['error'] <= 5:  # 打印前5个错误
                    print(f"    特征提取错误: {e}")
                    print(f"    行数据: {row.to_dict() if hasattr(row, 'to_dict') else row}")
                continue
        
        if not features_list:
            continue

        # 批量预测
        X = np.array(features_list, dtype=np.float32)
        X_scaled = models['scaler'].transform(X)
        n_valid = len(features_list)
        start = current_idx - n_valid

        all_scores['if'][start:current_idx] = models['if'].decision_function(X_scaled)
        all_scores['svm'][start:current_idx] = models['svm'].decision_function(X_scaled)
        all_scores['xgb'][start:current_idx] = models['xgb'].predict_proba(X)[:, 1]
        all_scores['rf'][start:current_idx] = models['rf'].predict_proba(X)[:, 1]
        all_scores['lgb'][start:current_idx] = models['lgb'].predict_proba(X)[:, 1]

        # 释放内存
        del features_list, X, X_scaled
    
    actual_rows = current_idx
    print(f"\n  实际有效行数: {actual_rows:,} 条")

    # 获取有效数据
    for key in all_scores:
        all_scores[key] = all_scores[key][:actual_rows]

    all_real_labels = all_real_labels[:actual_rows]
    all_rows_data = all_rows_data[:actual_rows]
    all_datetimes = all_datetimes[:actual_rows]

    # 随机打乱数据
    print("\n随机打乱数据顺序...")
    np.random.seed(RANDOM_SEED)
    shuffle_idx = np.random.permutation(actual_rows)

    # 对所有数组按相同顺序打乱
    for key in all_scores:
        all_scores[key] = all_scores[key][shuffle_idx]
    all_real_labels = all_real_labels[shuffle_idx]
    all_rows_data = [all_rows_data[i] for i in shuffle_idx]
    all_datetimes = [all_datetimes[i] for i in shuffle_idx]
    print(f"  打乱完成，随机种子: {RANDOM_SEED}")

    # 保存打乱的文件
    save_random_process_file(all_rows_data, all_scores, all_real_labels)

    print("\n使用训练集固定阈值进行预测")
    preds = {}
    # 无监督模型：分数小于阈值 → 异常
    preds['if'] = (all_scores['if'] < models['train_thresholds']['if']).astype(np.int8)
    preds['svm'] = (all_scores['svm'] < models['train_thresholds']['svm']).astype(np.int8)
    
    # 有监督模型：概率大于阈值 → 异常
    preds['xgb'] = (all_scores['xgb'] >= models['train_thresholds']['xgb']).astype(np.int8)
    preds['rf'] = (all_scores['rf'] >= models['train_thresholds']['rf']).astype(np.int8)
    preds['lgb'] = (all_scores['lgb'] >= models['train_thresholds']['lgb']).astype(np.int8)
    
    print(f"  IsolationForest: 阈值={models['train_thresholds']['if']:.4f}, 异常率={preds['if'].mean():.2%}")
    print(f"  OneClassSVM: 阈值={models['train_thresholds']['svm']:.4f}, 异常率={preds['svm'].mean():.2%}")
    print(f"  XGBoost: 阈值={models['train_thresholds']['xgb']:.6f}, 异常率={preds['xgb'].mean():.2%}")
    print(f"  RandomForest: 阈值={models['train_thresholds']['rf']:.6f}, 异常率={preds['rf'].mean():.2%}")
    print(f"  LightGBM: 阈值={models['train_thresholds']['lgb']:.6f}, 异常率={preds['lgb'].mean():.2%}")

    # 生成模拟时间戳
    print(f"\n生成模拟时间戳: {BASE_DATE.date()} 起 {SPAN_DAYS} 天")
    simulated_timestamps = generate_simulated_timestamps(
        all_datetimes, actual_rows, SPAN_DAYS, RANDOM_SEED
    )

    return actual_rows, all_rows_data, all_real_labels, all_scores, preds, simulated_timestamps

# 验证结果完，更新统计
def update_stats_for_model(model_name, pred_label, real_label):
    model_stats = stats[model_name]

    if pred_label == real_label:
        model_stats['correct'] += 1
        model_stats['tp' if pred_label == 1 else 'tn'] += 1
    else:
        model_stats['wrong'] += 1
        model_stats['fp'  if pred_label == 1 else 'fn'] += 1


def update_all_models_stats(predictions, real_label):
    model_map = {
        'if': predictions['if']['is_anomaly'],
        'svm': predictions['svm']['is_anomaly'],
        'xgb': predictions['xgb']['is_anomaly'],
        'rf': predictions['rf']['is_anomaly'],
        'lgb': predictions['lgb']['is_anomaly'],
    }
    
    for model_name, is_anomaly in model_map.items():
        pred_label = 1 if is_anomaly else 0
        update_stats_for_model(model_name, pred_label, real_label)


def print_stats():
    print("\n" + "=" * 100)
    print(" 各模型预测统计报告")
    print("=" * 100)
    print(f"总处理: {stats['total']} | 成功: {stats['success']} | 跳过: {stats['skip']} | 错误: {stats['error']}")
    print("=" * 100)

    for model_name in ['if', 'svm', 'xgb', 'rf', 'lgb']:
        m = stats[model_name]
        model_display = {
            'if': 'IsolationForest',
            'svm': 'OneClassSVM',
            'xgb': 'XGBoost',
            'rf': 'RandomForest',
            'lgb': 'LightGBM'
        }[model_name]

        print("\n" + "-" * 100)
        print(f"{model_display} 预测统计报告")
        print("-" * 100)
        
        print(f"✅ 正确: {m['correct']} | ❌ 错误: {m['wrong']}")
        
        total_pred = m['correct'] + m['wrong']
        if total_pred > 0:
            print(f"准确率: {m['correct'] / total_pred * 100:.2f}%")
        
        print(f"TP: {m['tp']} | TN: {m['tn']} | FP: {m['fp']} | FN: {m['fn']}")
        
        if m['tp'] + m['fp'] > 0:
            precision = m['tp'] / (m['tp'] + m['fp'])
            print(f"精确率: {precision:.4f}")
        
        if m['tp'] + m['fn'] > 0:
            recall = m['tp'] / (m['tp'] + m['fn'])
            print(f"召回率: {recall:.4f}")
        
        if m['tp'] + m['fp'] > 0 and m['tp'] + m['fn'] > 0:
            precision = m['tp'] / (m['tp'] + m['fp'])
            recall = m['tp'] / (m['tp'] + m['fn'])
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
            print(f"F1分数: {f1:.4f}")

    print("\n" + "=" * 100)

def dry_run(actual_rows, all_real_labels, all_scores, preds):
    print("\n" + "=" * 100)
    print("\n✅ 干运行模式：只统计，不入库")
    print(f"  有效数据: {actual_rows:,} 条")
    print(f"  真实攻击: {all_real_labels.sum():,} 条 ({all_real_labels.mean()*100:.2f}%)")
    print("\n" + "=" * 100)

    # 统计各模型预测结果
    for model in ['if', 'svm', 'xgb', 'rf', 'lgb']:
        anomaly_count = preds[model].sum()
        print(f"  {model}: 预测异常 {anomaly_count:,} 条 ({anomaly_count/actual_rows*100:.2f}%)")
    
    # 统计与真实标签对比
    for model in ['if', 'svm', 'xgb', 'rf', 'lgb']:
        pred = preds[model]
        real = all_real_labels
        
        tp = ((pred == 1) & (real == 1)).sum()
        tn = ((pred == 0) & (real == 0)).sum()
        fp = ((pred == 1) & (real == 0)).sum()
        fn = ((pred == 0) & (real == 1)).sum()
        
        acc = (tp + tn) / actual_rows * 100
        prec = tp / (tp + fp) * 100 if (tp + fp) > 0 else 0
        rec = tp / (tp + fn) * 100 if (tp + fn) > 0 else 0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0
        fpr = fp / (fp + tn) * 100 if (fp + tn) > 0 else 0
        
        model_name = {'if': 'IsolationForest', 'svm': 'OneClassSVM', 
                        'xgb': 'XGBoost', 'rf': 'RandomForest', 'lgb': 'LightGBM'}[model]
        
        print(f"\n  {model_name}:")
        print(f"    TP: {tp:,}, TN: {tn:,}, FP: {fp:,}, FN: {fn:,}")
        print(f"    准确率: {acc:.2f}%, 精确率: {prec:.2f}%, 召回率: {rec:.2f}%, F1: {f1:.2f}%, 误报率: {fpr:.2f}%")
    

# 模拟流量入库
def process_file_to_db():
    actual_rows, all_rows_data, all_real_labels, all_scores, preds, simulated_timestamps =  process_merged_file()
    
    if DRY_RUN:
        dry_run(actual_rows, all_real_labels, all_scores, preds)
        return

    # 入库
    print("\n✅预测完成, 开始入库")
    start_time = time.time()
    existing_uids = set(NetworkFlow.objects.values_list('uid', flat=True))
    
    success_count = 0
    skip_count = 0
    error_count = 0

    for i in range(actual_rows):
        try:
            row = all_rows_data[i]
            uid = str(row.get('uid', f'unknown_{i}'))
            real_label = int(all_real_labels[i])
            simulated_at = simulated_timestamps[i]
            
            if uid in existing_uids:
                skip_count += 1
                continue
            
            feat = extract_features_from_row(row)
            (hour, is_work_hour, duration, orig_bytes, resp_bytes, 
            resp_ip_bytes, orig_pkts, resp_pkts, dest_port_zeek, 
            bytes_ratio, pkts_ratio, bytes_per_pkt, is_empty_response, 
            proto_code, service_code, conn_state_code) = feat

            # 获取原始字段
            orig_ip_bytes = float(row.get('orig_ip_bytes')) if pd.notna(row.get('orig_ip_bytes', 0)) else 0.0
            local_orig = 1 if row.get('local_orig', False) in [True, 1, 'True'] else 0
            local_resp = 1 if row.get('local_resp', False) in [True, 1, 'True'] else 0
            proto = row.get('proto', 'tcp')
            service = row.get('service', 'unknown')
            conn_state = row.get('conn_state', 'OTH')
            if pd.isna(proto):
                proto = 'tcp'
            if pd.isna(service):
                service = 'unknown'
            if pd.isna(conn_state):
                conn_state = 'OTH'
            
            src_ip = str(row.get('src_ip_zeek', row.get('src_ip', '')))
            dest_ip = str(row.get('dest_ip_zeek', row.get('dest_ip', '')))

            # 入库
            NetworkFlow.objects.create(
                uid=uid,
                src_ip=src_ip,
                dest_ip=dest_ip,
                dest_port=dest_port_zeek,
                # 原始字段
                proto=proto,
                service=service,
                conn_state=conn_state,
                orig_ip_bytes=orig_ip_bytes,
                local_orig=local_orig,
                local_resp=local_resp,
                # 时间特征
                hour=hour,
                is_work_hour=is_work_hour,
                # 基础特征
                duration=duration,
                orig_bytes=orig_bytes,
                resp_bytes=resp_bytes,
                resp_ip_bytes=resp_ip_bytes,
                orig_pkts=orig_pkts,
                resp_pkts=resp_pkts,
                # 衍生特征
                bytes_ratio=bytes_ratio,
                pkts_ratio=pkts_ratio,
                bytes_per_pkt=bytes_per_pkt,
                is_empty_response=is_empty_response,
                # 编码特征
                proto_code=proto_code,
                service_code=service_code,
                conn_state_code=conn_state_code,
                # 结果
                if_is_anomaly=bool(preds['if'][i]),
                if_score=float(all_scores['if'][i]),
                svm_is_anomaly=bool(preds['svm'][i]),
                svm_score=float(all_scores['svm'][i]),
                xgb_is_anomaly=bool(preds['xgb'][i]),
                xgb_score=float(all_scores['xgb'][i]),
                rf_is_anomaly=bool(preds['rf'][i]),
                rf_score=float(all_scores['rf'][i]),
                lgb_is_anomaly=bool(preds['lgb'][i]),
                lgb_score=float(all_scores['lgb'][i]),

                real_label=real_label,
                simulated_at=simulated_at,
            )

            # 将新入库的 uid 加入已存在集合
            existing_uids.add(uid)
            success_count += 1
            stats['total'] += 1
            stats['success'] += 1

            # 更新统计
            predictions = {
                'if': {'is_anomaly': bool(preds['if'][i])},
                'svm': {'is_anomaly': bool(preds['svm'][i])},
                'xgb': {'is_anomaly': bool(preds['xgb'][i])},
                'rf': {'is_anomaly': bool(preds['rf'][i])},
                'lgb': {'is_anomaly': bool(preds['lgb'][i])},
            }

            update_all_models_stats(predictions, real_label)
            if success_count % 10000 == 0:
                print(f"    已入库: {stats['success']} 条 | 时间: {simulated_at}")

        except Exception as e:
            stats['error'] += 1
            error_count += 1
            if error_count <= 10:
                print(f"    错误: {e}")
            continue
    
    elapsed_time = time.time() - start_time

    print(f"\n✅ 入库完成:")
    print(f"  有效数据: {actual_rows:,} 条")
    print(f"  成功入库: {success_count:,} 条")
    print(f"  跳过(uid重复): {skip_count:,} 条")
    print(f"  错误: {error_count:,} 条")
    print(f"  耗时: {elapsed_time:.1f} 秒") 

    # 释放内存
    del preds, all_rows_data, all_real_labels, all_scores, simulated_timestamps


def run():
    print("=" * 100)
    print("UWF-ZeekData24 流量数据入库")
    print("=" * 100)
    print(f"分块大小: {CHUNK_SIZE} 行/块")
    print("=" * 100)
    
    if DRY_RUN:  # 入库前检查
        process_file_to_db()
    else:
        process_file_to_db()
        print_stats()
        # 模型预测评估结果
        evaluate_cross_dataset_predictions()
    # 测试
    # evaluate_cross_dataset_predictions()

if __name__ == '__main__':
    run()
    



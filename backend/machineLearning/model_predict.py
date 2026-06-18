"""用UWF-ZeekData24数据集来模拟实时流量"""
import os
import joblib
import pandas as pd
import json


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "models")
ENCODER_DIR = os.path.join(MODEL_DIR, 'labelEncoder')
MODEL_DIR_NEW = os.path.join(BASE_DIR, "models_new")


# 编码器
le_proto = joblib.load(os.path.join(ENCODER_DIR, "le_proto.pkl"))
le_service = joblib.load(os.path.join(ENCODER_DIR, "le_service.pkl"))
le_conn = joblib.load(os.path.join(ENCODER_DIR, "le_conn_state.pkl"))

# 加载基准阈值
baseline_thresholds_file = os.path.join(MODEL_DIR_NEW, "baseline_thresholds_new.json")
with open(baseline_thresholds_file, 'r', encoding='utf-8') as f:
    BASELINE = json.load(f)

print("=" * 100)
print("✅ 加载基准阈值配置:")
print("-" * 100)
for name, info in BASELINE.items():
    threshold = info['anomaly_threshold']
    direction = info['direction']
    if direction == 'lower':
        print(f"  {name:18s}: 分数 < {threshold:.4f} → 异常")
    else:
        print(f"  {name:18s}: 分数 > {threshold:.6f} → 异常")
print("=" * 100)



# 提取16维特征
def extract_features_from_row(row):
    dt = pd.to_datetime(row['datetime'])
    hour = dt.hour
    is_work_hour = 1 if 9 <= hour <= 18 else 0

    # 基础特征
    duration = float(row['duration']) if pd.notna(row['duration']) else 0.0
    orig_bytes = float(row['orig_bytes']) if pd.notna(row['orig_bytes']) else 0.0
    resp_bytes = float(row['resp_bytes']) if pd.notna(row['resp_bytes']) else 0.0
    resp_ip_bytes = float(row['resp_ip_bytes']) if pd.notna(row['resp_ip_bytes']) else 0.0
    orig_pkts = float(row['orig_pkts']) if pd.notna(row['orig_pkts']) else 0.0
    resp_pkts = float(row['resp_pkts']) if pd.notna(row['resp_pkts']) else 0.0
    dest_port_zeek = int(row['dest_port_zeek']) if pd.notna(row['dest_port_zeek']) else 0

    # 衍生特征
    bytes_ratio = orig_bytes / (resp_bytes + 1) if (resp_bytes + 1) > 0 else 0.0
    pkts_ratio = orig_pkts / (resp_pkts + 1) if (resp_pkts + 1) > 0 else 0.0
    bytes_per_pkt = orig_bytes / (orig_pkts + 1) if (orig_pkts + 1) > 0 else 0.0
    is_empty_response = 1 if resp_bytes == 0 else 0

    # 分类特征编码
    proto = row.get('proto', 'tcp')
    if pd.isna(proto):
        proto='tcp'
    service = row.get('service', 'unknown')
    if pd.isna(service):
        service = 'unknown'
    conn_state = row.get('conn_state', 'OTH')
    if pd.isna(conn_state):
        conn_state = 'OTH'
    
    # 处理未知类别
    proto_code = le_proto.transform([proto])[0] if proto in le_proto.classes_ else 0
    service_code = le_service.transform([service])[0] if service in le_service.classes_ else 0
    conn_state_code = le_conn.transform([conn_state])[0] if conn_state in le_conn.classes_ else 0

    # 返回16个特征
    features = [
        hour, is_work_hour, duration,
        orig_bytes, resp_bytes, resp_ip_bytes,
        orig_pkts, resp_pkts, dest_port_zeek,
        bytes_ratio, pkts_ratio, bytes_per_pkt, is_empty_response,
        proto_code, service_code, conn_state_code
    ]

    return features


# 获取真实标签
def get_real_label_from_row(row):
    label = row.get('label_binary', 0)
    if pd.isna(label):
        return 0
    return int(label)

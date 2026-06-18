"""
UWF-ZeekData25数据集
模型特征加工：缺值补全 + 异常值过滤 + 编码转换, 一定一定要保存编码器！
15个特征 (源IP、目的IP,不需要放进 model_features 里训练模型, 因为IP是字符串/标识，不是机器学习能学习的"行为特征"
"""

import pandas as pd
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
import joblib
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def feature_engineering(merged_path):  
    df_keep = pd.read_csv(merged_path)

    # 时间特征
    df_keep['datetime'] = pd.to_datetime(df_keep['datetime'], utc=True, errors='coerce')
    df_keep['hour'] = df_keep['datetime'].dt.hour
    df_keep['is_work_hour'] = df_keep['hour'].apply(lambda h: 1 if 9 <= h <= 18 else 0)  # 行业通用工作时间：9:00 ~ 18:00 
    
    numeric_cols = [
        'duration', 'orig_bytes', 'resp_bytes', 
        'orig_ip_bytes', 'resp_ip_bytes', 
        'orig_pkts', 'resp_pkts', 'dest_port_zeek'
    ]

    # 缺失值填充
    for col in numeric_cols:
        if col in df_keep.columns:
            df_keep[col] = df_keep[col].fillna(0)

    df_keep['service'] = df_keep['service'].fillna('unknown')

    # 分类特征编码（文字转数字）
    le_proto = LabelEncoder()
    le_service = LabelEncoder()
    le_conn_state = LabelEncoder()

    df_keep['proto_code'] = le_proto.fit_transform(df_keep['proto'])
    df_keep['service_code'] = le_service.fit_transform(df_keep['service'])
    df_keep['conn_state_code'] = le_conn_state.fit_transform(df_keep['conn_state'])

    # 保存编码器！
    os.makedirs("models/labelEncoder", exist_ok=True)
    joblib.dump(le_proto,  "models/labelEncoder/le_proto.pkl")
    joblib.dump(le_service, "models/labelEncoder/le_service.pkl")
    joblib.dump(le_conn_state, "models/labelEncoder/le_conn_state.pkl")

    # 布尔值转数字
    df_keep['local_orig'] = df_keep['local_orig'].astype(int)
    df_keep['local_resp'] = df_keep['local_resp'].astype(int)
    df_keep['label_binary'] = df_keep['label_binary'].astype(int)

    # 模型最终特征 (15维)
    model_features = [
        'hour','is_work_hour','duration',
        'orig_bytes','resp_bytes','orig_ip_bytes','resp_ip_bytes',
        'orig_pkts','resp_pkts','dest_port_zeek',
        'local_orig','local_resp',
        'proto_code','service_code','conn_state_code'
    ]

    X = df_keep[model_features]
    y = df_keep['label_binary']

    # 随机划分
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=42, stratify=y
    )

    print("\n✅ 特征加工完成!")
    print(f"    训练集: {X_train.shape}")
    print(f"    测试集: {X_test.shape}")
    print(f"    特征数: {len(model_features)}")
    print("\n✅ 3个编码器已保存:")
    print("    le_proto.pkl")
    print("    le_service.pkl")
    print("    le_conn_state.pkl")

    return X_train, X_test, y_train, y_test
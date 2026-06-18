"""实时读取conn.log内容, 存入数据库"""
import pandas as pd 
import joblib
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from detection.models import NetworkFlow
import time

ZEEK_LOG_PATH = r"\\wsl.localhost\Ubuntu\home\wsl-ubuntu\conn.log"
ENCODER_DIR = 'models/labelEncoder'


# 只读取有用列（列索引）
usecols = [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16, 17, 18, 19]

# 对应的列名
column_names = [
    'ts', 'uid', 'id.orig_h', 'id.resp_h', 'id.resp_p',    
    'proto', 'service', 'duration', 'orig_bytes',  
    'resp_bytes', 'conn_state', 'local_orig', 'local_resp',   
    'orig_pkts', 'orig_ip_bytes', 'resp_pkts', 'resp_ip_bytes'
]


"""
    16个原始特征         Zeek特征列
    1. src_ip_zeek      - id.orig_h
    2. dest_ip_zeek     - id.resp_h  
    3. datetime         - ts (转换后)
    4. duration         - duration
    5. orig_bytes       - orig_bytes
    6. resp_bytes       - resp_bytes
    7. orig_pkts        - orig_pkts
    8. resp_pkts        - resp_pkts
    9. orig_ip_bytes    - orig_ip_bytes
    10. resp_ip_bytes   - resp_ip_bytes
    11. proto           - proto
    12. service         - service
    13. conn_state      - conn_state
    14. local_orig      - local_orig
    15. local_resp      - local_resp
    16. dest_port_zeek  - id.resp_p
"""


# 清洗数据
def clean_zeek_data(df):
    df = df.copy()

    df['service'] = df['service'].replace('-', 'unknown').fillna('unknown')
    df['proto'] = df['proto'].replace('-', 'unknown').fillna('unknown')
    df['conn_state'] = df['conn_state'].replace('-', 'OTH').fillna('OTH')
    
    # 数值类
    numeric_cols = ['duration', 'orig_bytes', 'resp_bytes', 
                    'orig_ip_bytes', 'resp_ip_bytes', 'orig_pkts', 'resp_pkts']
    for col in numeric_cols:
        df[col] = df[col].replace('-', '0')
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # 端口
    df['dest_port_zeek'] = pd.to_numeric(df['id.resp_p'].replace('-', '0'), 
                            errors='coerce').fillna(0).astype(int)
    
    # 布尔类
    for col in ['local_orig', 'local_resp']:
        df[col] = df[col].map({'T': 1, 'F': 0}).fillna(0).astype(int)

    # 时间
    df['ts'] = pd.to_numeric(df['ts'], errors='coerce')

    return df


# 特征加工成15维特征 + 保留IP字段
def extract_features_from_log(df, encoder_dir=ENCODER_DIR):
    df = df.copy()
    df['datetime'] = pd.to_datetime(df['ts'], unit='s', errors='coerce')
    df['hour'] = df['datetime'].dt.hour.fillna(0).astype(int)
    df['is_work_hour'] = df['hour'].apply(lambda h: 1 if 9 <= h <= 18 else 0)
    
    # 加载编码器
    le_proto = joblib.load(os.path.join(encoder_dir, 'le_proto.pkl'))
    le_service = joblib.load(os.path.join(encoder_dir, 'le_service.pkl'))
    le_conn_state = joblib.load(os.path.join(encoder_dir, 'le_conn_state.pkl'))
    
    def safe_transform(encoder, values, default=0):
        result = []
        for val in values:
            try:
                result.append(encoder.transform([val])[0])
            except ValueError:
                result.append(default)
        return result

    df['proto_code'] = safe_transform(le_proto, df['proto'])
    df['service_code'] = safe_transform(le_service, df['service'])
    df['conn_state_code'] = safe_transform(le_conn_state, df['conn_state'])

    return df

def save_to_db(full_df):
    new_uids = set(full_df['uid'].dropna())

    if not new_uids:
        print('没有新数据')
        return 
    
    # 获取uid
    existed_uids = set(NetworkFlow.objects.filter(uid__in=new_uids).values_list('uid', flat=True))
    # 需要入库的新纪录
    uids_to_insert = new_uids - existed_uids
    if not uids_to_insert:
        print(' 所有流量记录已存在')
        return 
    
    # 筛选需要插入的数据
    df_to_insert = full_df[full_df['uid'].isin(uids_to_insert)]
    inserted_count = 0

    # 只保留新记录
    new_records = []
    for idx, row in df_to_insert.iterrows():
        try:
            NetworkFlow.objects.create(
                uid = row['uid'],
                src_ip = row['id.orig_h'],
                dest_ip = row['id.resp_h'],
                dest_port = row['dest_port_zeek'],
                hour = row['hour'],
                is_work_hour = row['is_work_hour'],
                duration = row['duration'],
                orig_bytes = row['orig_bytes'],
                resp_bytes = row['resp_bytes'],
                orig_ip_bytes = row['orig_ip_bytes'],
                resp_ip_bytes = row['resp_ip_bytes'],
                orig_pkts = row['orig_pkts'],
                resp_pkts = row['resp_pkts'],
                local_orig = row['local_orig'],
                local_resp = row['local_resp'],
                proto_code = row['proto_code'],
                service_code = row['service_code'],
                conn_state_code = row['conn_state_code'],
            )
            inserted_count += 1
        except Exception as e:
            print(f"插入记录失败 (uid: {row['uid']}): {e}")
    print(f"✅ 入库完成: 新增 {inserted_count} 条流量 (IP + 15维特征已保存)")
    print(f"✅ 实时入库 {inserted_count} 条流量")

# 实时增量读取，并监听conn.log状态，发生重写时从头读
def run_realtime_zeek_conn_log():
    last_pos = 0
    file_incode = None  # 检测是否被覆盖
    print("✅ 实时流量监控已启动, 正在监听 Zeek 流量...")

    while(True):
        if not os.path.exists(ZEEK_LOG_PATH):
            print(f'流量日志找不到, 请检查zeek流量日志路径!')
            time.sleep(1)
            continue
        
        # 检查conn.log文件是否更新
        current_stat = os.stat(ZEEK_LOG_PATH)
        current_inode = current_stat.st_ino
        current_size = current_stat.st_size

        if file_incode is None: # 第一次运行zeek
            print('第一次运行zeek, 从头读取conn.log')
            file_incode = current_inode
            last_pos = 0  # 重新读取
        elif current_inode != file_incode or current_size < last_pos:
            print('zeek再次开启, 从头读取conn.log')
            file_incode = current_inode
            last_pos = 0

        # 打开文件，跳转到上次读取位置，继续往下读文件
        with open(ZEEK_LOG_PATH, 'r', encoding='utf-8') as f:
            f.seek(last_pos)
            lines = f.readlines()
            last_pos = f.tell()

        # 过滤新行
        valid_lines = []
        close_detected = False

        for line in lines:
            line = line.strip()
            if line:
                if line.startswith('#close'):
                    close_detected = True
                    print(f' 检测到zeek关闭: {line}')
                elif not line.startswith('#'):
                    valid_lines.append(line)
        if close_detected:
            print(' zeek已关闭, 等待zeek重启...')
            time.sleep(2)
            continue

        if not valid_lines:
            time.sleep(0.5)
            continue

        # 把新行转成dataframe
        data = [line.split('\t') for line in valid_lines]
        df = pd.DataFrame([r for r in data if len(r) >= len(column_names)])
        
        if df.empty:
            time.sleep(0.5)
            continue
        df = df.iloc[:, usecols]
        df.columns = column_names
        
        # 清洗数据
        df = clean_zeek_data(df)
        # 加工为15维模型特征
        df_full = extract_features_from_log(df)
        save_to_db(df_full)
        time.sleep(0.5)

if __name__ == '__main__':
    run_realtime_zeek_conn_log()

    



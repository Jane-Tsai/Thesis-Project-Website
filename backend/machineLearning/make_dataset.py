"""
UWF-ZeekData25数据集特征提取与平衡构造
特征提取 (合并+保存): 16个原始特征 + 1个标签 label_binary
构造真实异常流量通常只有 7%-30%, 远低于50%。
原始数据: Benign(46,671), Discovery(23,720), Reconnaissance(22,860)
原始异常比: 49.95%
目标异常比: 20%
攻击类型比例: 保持原始比例 (Discovery : Reconnaissance ≈ 1 : 0.96)
"""

import pandas as pd
import numpy as np

RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

def make_dataset(random_state=42):
    csv_path = "G:/UWF-ZeekDataSum25-2/csv/"   # 最后的/一定要保留
    benign_filepath = csv_path + "benign.csv"
    discovery_filepath = csv_path + "discovery.csv"
    reconnaissance_filepath = csv_path + "reconnaissance.csv"
    merged_filepath = csv_path + "merged_total.csv"

    # 三个csv文件的路径
    df_benign = pd.read_csv(benign_filepath)
    df_discovery = pd.read_csv(discovery_filepath)
    df_reconnaissance = pd.read_csv(reconnaissance_filepath)
    
    n_normal = len(df_benign)  # 46,671
    
    # 目标：异常比 10% → 异常总量 = 正常量 / 9
    target_n_anomaly = n_normal // 9  

    # 原始比例 Discovery : Reconnaissance =  23720 : 22860 ≈ 1 : 0.96
    n_discovery_orig = len(df_discovery)
    n_recon_orig = len(df_reconnaissance)
    total_anomaly_orig = n_discovery_orig + n_recon_orig

    # 按原始比例分配
    n_discovery_sample = int(target_n_anomaly * n_discovery_orig / total_anomaly_orig)
    n_recon_sample = target_n_anomaly - n_discovery_sample

    # 采样
    df_discovery_sample = df_discovery.sample(n=n_discovery_sample, random_state=random_state)
    df_recon_sample = df_reconnaissance.sample(n=n_recon_sample, random_state=random_state)

    # 合并正常流量+异常样本
    df_data = pd.concat([df_benign, df_discovery_sample, df_recon_sample], ignore_index=True)
    # 打乱数据
    df_data = df_data.sample(frac=1, random_state=random_state).reset_index(drop=True)
    
    len_anomaly = len(df_discovery_sample)+len(df_recon_sample)

    print("\n" + "=" * 60)
    print("UWF-ZeekData25 数据集构造报告")
    print("=" * 60)
    print(f"\n原始正常流量: {len(df_benign)} 条")
    print(f"原始Discovery攻击: {len(df_discovery)} 条")
    print(f"原始Reconnaissance攻击: {len(df_reconnaissance)} 条")
    print(f"原始异常比: {(len(df_discovery) + len(df_reconnaissance)) / (len(df_benign) + len(df_discovery) + len(df_reconnaissance)) * 100:.2f}%")
    print("-" * 60)
    print(f"采样后Discovery: {len(df_discovery_sample)} 条")
    print(f"采样后Reconnaissance: {len(df_recon_sample)} 条")
    print(f"采样异常流量总计: {len_anomaly} 条")
    print(f"总合并数据量: {len(df_data)} 条")
    print(f"最终异常占比: {len_anomaly/len(df_data)*100:.2f}%")
    print(f"攻击类型比例 Discovery:Recon = 1 : {len(df_recon_sample)/len(df_discovery_sample):.2f}")
    print("=" * 60)

    # 16个原始特征 + 1标签
    keep_col = [  
        'src_ip_zeek', 'dest_ip_zeek', 'datetime','duration', 
        'orig_bytes', 'resp_bytes','orig_pkts', 'resp_pkts', 
        'orig_ip_bytes', 'resp_ip_bytes','proto', 'service', 'conn_state',
        'local_orig', 'local_resp', 'dest_port_zeek','label_binary'
    ]
    
    # 先筛选再保存
    df_keep = df_data[keep_col].copy()
    df_keep.to_csv(merged_filepath, index=False, encoding="utf-8")
    
    print(f"\n数据合并文件保存至: {merged_filepath}")
    print("共筛选出16个原始特征 + 1标签")

if __name__ == '__main__':
    make_dataset()
"""
uid去重合并,输出优先攻击的顺序日期的采样文件
"""
import pandas as pd
import os
import numpy as np
from django.conf import settings

BASE_DIR = settings.BASE_DIR
CSV_DIR = r'G:/UWF-ZeekData24/'


OUTPUT_FILE = os.path.join(BASE_DIR, 'data', 'merged_24.csv')
os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
FILES = ['1.csv', '3.csv', '4.csv', '6.csv', '7.csv', '8.csv']


def convert_label(val):
    if isinstance(val, str):
        return 1 if val.lower() == 'true' else 0
    return int(val) if not pd.isna(val) else 0


print("✅ 开始读取文件")
# 1. 读取所有文件
all_dfs = []
for i, f in enumerate(FILES, 1):
    path = os.path.join(CSV_DIR, f)
    print(f"  读取 {f} ({i}/{len(FILES)})...")
    df = pd.read_csv(path)
    
    # 标签转换（向量化操作）
    df['label'] = df['label_binary'].apply(convert_label)
    
    # 转时间
    df['datetime'] = pd.to_datetime(df['datetime'], errors='coerce')
    
    all_dfs.append(df)

# 2. 合并
print("✅ 合并数据")
df_merged = pd.concat(all_dfs, ignore_index=True)
print(f"  合并后总记录数: {len(df_merged):,}")

print("✅ 开始高性能去重")

# 先按时间排序
df_merged = df_merged.sort_values('datetime').reset_index(drop=True)

# 为每个uid保留最优先的记录
def deduplicate_fast(df):
    # 添加优先级列（攻击=2，正常=1，这样攻击优先）
    df['_priority'] = np.where(df['label'] == 1, 2, 1)
    
    # 添加行号（用于保持最早出现的记录）
    df['_row_num'] = np.arange(len(df))
    
    # 方法：对每个uid，找优先级最高且行号最小的记录
    # 先按uid、优先级(降序)、行号(升序)排序
    df_sorted = df.sort_values(['uid', '_priority', '_row_num'], 
                                ascending=[True, False, True])
    
    # 去重：每个uid保留第一条（即优先级最高、最早出现的）
    df_dedup = df_sorted.drop_duplicates('uid', keep='first')
    
    # 恢复时间顺序
    df_dedup = df_dedup.sort_values('datetime').reset_index(drop=True)
    
    # 删除辅助列
    df_dedup = df_dedup.drop(columns=['_priority', '_row_num'], errors='ignore')
    
    return df_dedup

# 执行去重
df_final = deduplicate_fast(df_merged)

# 3. 验证和统计
print("\n✅ 数据验证:")
print(f"是否严格递增: {df_final['datetime'].is_monotonic_increasing}")

# 检查重复
duplicate_count = df_final['uid'].duplicated().sum()
print(f"剩余重复uid数: {duplicate_count}")

# 检查攻击的分布（快速统计）
df_final['hour'] = df_final['datetime'].dt.hour
hourly_stats = df_final.groupby('hour').agg({
    'label': ['count', 'mean']
}).round(4)

print(f"\n各时段统计:")
for hour in sorted(df_final['hour'].unique()):
    count = len(df_final[df_final['hour'] == hour])
    attack_ratio = df_final[df_final['hour'] == hour]['label'].mean()
    print(f"  {hour:02d}:00 - 总数:{count:6,} 攻击比例:{attack_ratio:.2%}")

# 4. 保存（使用高效压缩格式）
print(f"\n✅ 保存文件")
df_final.to_csv(OUTPUT_FILE, index=False, encoding='utf-8')

print(f"\n✅ 处理完成！")
print(f"原始记录数: {len(df_merged):,}")
print(f"去重后记录数: {len(df_final):,}")
print(f"删除重复数: {len(df_merged) - len(df_final):,}")
print(f"攻击条数: {df_final['label'].sum():,}")
print(f"异常比例: {df_final['label'].mean() * 100:.2f}%")
print(f"已保存到: {OUTPUT_FILE}")
"""
检查 UWF-ZeekData24 数据集质量（跨数据集评估专用：按UID去重）
- 使用 label_binary 作为标签
- 输出：文件内部去重 + 全局去重汇总
- 用于跨数据集泛化分析
"""
import pandas as pd
import os

CSV_DIR = r'G:/UWF-ZeekData24/'
# FILES = ['1.csv', '2.csv', '3.csv', '4.csv', '5.csv', '6.csv', '7.csv', '8.csv']
FILES = ['1.csv', '3.csv', '4.csv', '5.csv', '6.csv', '7.csv', '8.csv']
print("=" * 80)
print("UWF-ZeekData24 数据质量检查（跨数据集评估专用 - 按 UID 去重）")
print("基于 label_binary 标签")
print("=" * 80)


def convert_label(val):
    """将字符串 'True'/'False' 转换为数字 1/0"""
    if isinstance(val, str):
        return 1 if val.lower() == 'true' else 0
    return int(val) if val else 0


# 逐个文件内部去重统计
print("\n📊 1. 每个文件内部去重统计（按 UID，优先保留攻击）")
print("-" * 95)
print(f"{'文件名':<12} {'原始行数':<12} {'去重后行数':<12} {'正常':<12} {'攻击':<12} {'异常比':<10}")
print("-" * 95)

all_dedup_data = []
file_stats = {}

for f in FILES:
    path = os.path.join(CSV_DIR, f)
    if not os.path.exists(path):
        print(f"{f:<12} 文件不存在")
        continue

    df = pd.read_csv(path)
    raw_total = len(df)

    # ✅ 转换标签为数字
    df['label'] = df['label_binary'].apply(convert_label)

    # ✅ 按 UID 去重：保留攻击记录（label=1 优先）
    df_sorted = df.sort_values('label', ascending=False)
    df_dedup = df_sorted.drop_duplicates(subset='uid', keep='first')
    
    dedup_total = len(df_dedup)
    attack = int(df_dedup['label'].sum())
    normal = dedup_total - attack
    ratio = attack / dedup_total * 100 if dedup_total > 0 else 0

    print(f"{f:<12} {raw_total:<12,} {dedup_total:<12,} {normal:<12,} {attack:<12,} {ratio:.2f}%")

    file_stats[f] = {
        'raw': raw_total,
        'dedup': dedup_total,
        'normal': normal,
        'attack': attack,
        'ratio': ratio
    }
    
    all_dedup_data.append(df_dedup)

print("\n" + "=" * 80)
print("📊 2. 各文件汇总统计")
print("-" * 80)
print(f"{'文件名':<12} {'原始行数':<12} {'去重后':<12} {'重复数':<12} {'重复率':<10}")
print("-" * 80)

total_raw = 0
total_dedup = 0
total_attack = 0

for f in FILES:
    if f in file_stats:
        stats = file_stats[f]
        duplicate = stats['raw'] - stats['dedup']
        dup_rate = duplicate / stats['raw'] * 100 if stats['raw'] > 0 else 0
        
        total_raw += stats['raw']
        total_dedup += stats['dedup']
        total_attack += stats['attack']
        
        print(f"{f:<12} {stats['raw']:<12,} {stats['dedup']:<12,} {duplicate:<12,} {dup_rate:.2f}%")

print("-" * 80)
print(f"{'合计':<12} {total_raw:<12,} {total_dedup:<12,} {total_raw - total_dedup:<12,} {(total_raw - total_dedup)/total_raw*100:.2f}%")

# 全局合并去重（最终评估集）
print("\n" + "=" * 80)
print("📊 3. 全局合并去重统计（所有文件合并 → 跨数据集评估数据）")
print("-" * 80)

# 合并所有文件的去重数据
df_global = pd.concat(all_dedup_data, ignore_index=True)

# 全局再按 UID 去重（跨文件重复，优先保留攻击）
df_global_sorted = df_global.sort_values('label', ascending=False)
df_final = df_global_sorted.drop_duplicates(subset='uid', keep='first')

total = len(df_final)
attack_total = int(df_final['label'].sum())
normal_total = total - attack_total
final_ratio = attack_total / total * 100 if total > 0 else 0

print(f"✅ 文件内部去重后合计： {total_dedup:,} 行")
print(f"✅ 全局去重后总行数：   {total:,} 行")
print(f"✅ 跨文件重复数：       {total_dedup - total:,} 行")
print(f"✅ 正常样本数：         {normal_total:,}")
print(f"✅ 攻击样本数：         {attack_total:,}")
print(f"✅ 最终异常比例：       {final_ratio:.2f}%")

# 攻击类型分布
if 'mitre_attack_tactics' in df_final.columns:
    print("\n" + "=" * 80)
    print("📊 4. 攻击类型分布")
    print("-" * 60)
    attack_df = df_final[df_final['label'] == 1]
    if len(attack_df) > 0:
        attack_types = attack_df['mitre_attack_tactics'].value_counts()
        for attack_type, count in attack_types.items():
            pct = count / attack_total * 100 if attack_total > 0 else 0
            print(f"  - {attack_type}: {count:,} ({pct:.2f}%)")
    else:
        print("  无攻击样本")

# 时间范围检查
if 'datetime' in df_final.columns:
    print("\n" + "=" * 80)
    print("📅 5. 时间范围检查")
    print("-" * 60)
    df_final['datetime'] = pd.to_datetime(df_final['datetime'], errors='coerce')
    valid_dt = df_final['datetime'].dropna()
    if len(valid_dt) > 0:
        print(f"  开始时间: {valid_dt.min()}")
        print(f"  结束时间: {valid_dt.max()}")
        print(f"  时间跨度: {(valid_dt.max() - valid_dt.min()).days} 天")
    else:
        print("  无有效时间数据")

# 结论输出
print("\n" + "=" * 80)
print("📋 6. 跨数据集评估结论")
print("-" * 60)
print(f"✅ 评估数据量： {total:,} 行（已按 UID 全局去重）")
print(f"✅ 真实异常比例： {final_ratio:.2f}%")
if final_ratio > 20:
    print(f"✅ 与训练集(25-2)异常比(20.0%)对比：偏高 {final_ratio - 20:.2f}%")
elif final_ratio < 20:
    print(f"✅ 与训练集(25-2)异常比(20.0%)对比：偏低 {20 - final_ratio:.2f}%")
else:
    print(f"✅ 与训练集(25-2)异常比(20.0%)对比：相同")
print("✅ 可直接用于跨数据集泛化分析")
print("=" * 80)
import pdfplumber
import pandas as pd
from pathlib import Path

def extract_admission_clean(pdf_path, output_folder=None):
    """
    智能提取复试名单，自动过滤重复表头
    """
    
    # 设置输出路径
    if output_folder is None:
        pdf_name = Path(pdf_path).stem
        output_folder = Path(r"H:\考研\华科\华科复试名单分类") / pdf_name
    else:
        output_folder = Path(output_folder)
    
    output_folder.mkdir(parents=True, exist_ok=True)
    
    # 定义正确的列名
    columns = [
        '考生编号', '姓名', '报考专业码', '报考专业',
        '研究方向码', '研究方向', '学习方式', '专项计划',
        '政治理论成绩', '外国语成绩', '业务课1成绩',
        '业务课2成绩', '总分', '备注'
    ]
    
    print(f"开始处理PDF: {pdf_path}")
    print("=" * 60)
    
    all_valid_data = []
    header_count = 0
    
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            print(f"正在处理第 {page_num} 页...")
            
            # 提取表格
            tables = page.extract_tables()
            
            for table in tables:
                if not table:
                    continue
                
                # 转换为DataFrame
                df = pd.DataFrame(table)
                
                # 检查每一行是否是表头
                for idx, row in df.iterrows():
                    # 将行转换为字符串
                    row_str = ' '.join([str(cell) for cell in row if pd.notna(cell)])
                    
                    # 判断是否为表头的条件（包含多个关键字段）
                    header_keywords = ['考生编号', '姓名', '报考专业', '总分']
                    match_count = sum(1 for keyword in header_keywords if keyword in row_str)
                    
                    # 如果匹配3个以上关键词，判定为表头
                    if match_count >= 3:
                        header_count += 1
                        print(f"  检测到表头行（第{page_num}页，第{idx+1}行）")
                        continue
                    
                    # 如果不是表头，检查是否是有效数据行
                    # 有效数据行应该包含考生编号（通常是18位数字）或姓名
                    has_student_id = any(str(cell).isdigit() and len(str(cell)) >= 10 for cell in row)
                    has_name = any('考' not in str(cell) and len(str(cell).strip()) >= 2 for cell in row[:2])
                    
                    if has_student_id or (has_name and len(row) >= 4):
                        # 确保行有足够的列
                        if len(row) >= 14:
                            # 只取前14列
                            clean_row = [str(cell).strip() if pd.notna(cell) else '' for cell in row[:14]]
                            all_valid_data.append(clean_row)
    
    print("=" * 60)
    print(f"检测到并过滤了 {header_count} 行表头")
    print(f"提取到 {len(all_valid_data)} 条有效数据")
    
    if not all_valid_data:
        print("❌ 未提取到有效数据！")
        return
    
    # 创建DataFrame
    final_df = pd.DataFrame(all_valid_data, columns=columns)
    
    # 清理数据
    final_df = final_df[~final_df['考生编号'].astype(str).str.contains('考生|编号', na=False)]
    final_df = final_df[final_df['考生编号'].astype(str).str.strip() != '']
    final_df = final_df[final_df['姓名'].astype(str).str.strip() != '']
    
    print(f"清理后有效数据: {len(final_df)} 条")
    
    # 保存原始清理数据
    clean_raw_path = output_folder / '01_清理后完整数据.xlsx'
    final_df.to_excel(clean_raw_path, index=False)
    print(f"\n✅ 完整数据已保存: {clean_raw_path}")
    
    # 按专业分类
    print("\n" + "=" * 60)
    print("开始按专业分类...")
    
    grouped = final_df.groupby('报考专业码')
    summary_list = []
    
    for code, group in grouped:
        if pd.isna(code) or str(code).strip() == '':
            continue
        
        # 获取专业名称
        major_name = group['报考专业'].dropna().iloc[0] if len(group['报考专业'].dropna()) > 0 else "未知"
        major_name = str(major_name).strip()
        
        # 清理文件名
        safe_name = "".join(c for c in major_name if c.isalnum() or c in (' ', '-', '_', '（', '）', '(', ')'))
        filename = f"{code}_{safe_name}.xlsx"
        
        # 保存该专业数据
        filepath = output_folder / filename
        group_reset = group.reset_index(drop=True)
        group_reset.to_excel(filepath, index=False)
        
        print(f"✓ {filename}: {len(group)}人")
        summary_list.append({'专业码': code, '专业名称': major_name, '人数': len(group)})
    
    # 保存汇总
    summary_df = pd.DataFrame(summary_list)
    summary_path = output_folder / '00_专业汇总.xlsx'
    summary_df.to_excel(summary_path, index=False)
    
    print("=" * 60)
    print(f"\n🎉 处理完成！")
    print(f"📁 输出文件夹: {output_folder}")
    print(f"📊 总计: {len(final_df)}人, {len(summary_df)}个专业")
    print(f"\n专业分布:")
    print(summary_df.to_string(index=False))
    
    return final_df, summary_df


# 如果上面的方法仍有问题，使用更严格的版本
def extract_with_strict_filter(pdf_path, output_folder=None):
    """
    更严格的提取方法 - 基于考生编号格式过滤
    """
    
    if output_folder is None:
        pdf_name = Path(pdf_path).stem
        output_folder = Path(r"H:\考研\华科\华科复试名单分类") / pdf_name
    else:
        output_folder = Path(output_folder)
    
    output_folder.mkdir(parents=True, exist_ok=True)
    
    columns = [
        '考生编号', '姓名', '报考专业码', '报考专业',
        '研究方向码', '研究方向', '学习方式', '专项计划',
        '政治理论成绩', '外国语成绩', '业务课1成绩',
        '业务课2成绩', '总分', '备注'
    ]
    
    print(f"开始处理PDF: {pdf_path}")
    print("=" * 60)
    
    all_rows = []
    
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            print(f"处理第 {page_num} 页...")
            
            tables = page.extract_tables()
            
            for table in tables:
                if not table:
                    continue
                
                for row in table:
                    if not row or len(row) < 3:
                        continue
                    
                    # 转换为字符串列表
                    row_str_list = [str(cell).strip() if cell else '' for cell in row]
                    
                    # 条件1: 第一列应该是考生编号（通常是15-20位数字）
                    first_cell = row_str_list[0] if len(row_str_list) > 0 else ''
                    is_student_id = first_cell.isdigit() and 10 <= len(first_cell) <= 20
                    
                    # 条件2: 第二列应该是姓名（2-4个中文字符，不含"姓名"）
                    second_cell = row_str_list[1] if len(row_str_list) > 1 else ''
                    # 检查是否为中文姓名（简单判断）
                    is_name = 2 <= len(second_cell) <= 4 and not any(k in second_cell for k in ['姓名', '考生'])
                    
                    # 条件3: 整行不包含表头关键词的组合
                    row_joined = ' '.join(row_str_list)
                    is_header = sum(1 for k in ['考生编号', '姓名', '报考专业', '总分'] if k in row_joined) >= 3
                    
                    # 如果是有效数据行
                    if (is_student_id or is_name) and not is_header:
                        # 确保有足够列
                        if len(row_str_list) >= 14:
                            clean_row = row_str_list[:14]
                            all_rows.append(clean_row)
    
    print(f"提取到 {len(all_rows)} 条有效数据")
    
    if not all_rows:
        print("❌ 未提取到数据！")
        return None, None
    
    # 创建DataFrame
    final_df = pd.DataFrame(all_rows, columns=columns)
    
    # 保存
    final_df.to_excel(output_folder / '01_清理数据.xlsx', index=False)
    
    # 按专业分类
    print("\n按专业分类...")
    for code, group in final_df.groupby('报考专业码'):
        if pd.isna(code):
            continue
        
        major_name = group['报考专业'].iloc[0] if len(group['报考专业']) > 0 else "未知"
        safe_name = "".join(c for c in str(major_name) if c.isalnum() or c in ' _-')
        filename = f"{code}_{safe_name}.xlsx"
        
        group.to_excel(output_folder / filename, index=False)
        print(f"  {filename}: {len(group)}人")
    
    # 汇总
    summary = final_df.groupby(['报考专业码', '报考专业']).size().reset_index(name='人数')
    summary.to_excel(output_folder / '00_汇总.xlsx', index=False)
    
    print(f"\n✅ 完成！共 {len(final_df)} 人")
    
    return final_df, summary


# 运行主程序
if __name__ == "__main__":
    pdf_file = r"H:\考研\华科\人工智能085410专硕\人工智能与自动化学院2026年度硕士研究生招生考试复试名单.pdf"
    
    # 方法1：智能过滤（推荐）
    print("使用智能过滤方法...\n")
    df_result, summary_result = extract_admission_clean(pdf_file)
    
    # 如果方法1效果不好，尝试方法2
    if df_result is None or len(df_result) == 0:
        print("\n尝试使用严格过滤方法...\n")
        df_result, summary_result = extract_with_strict_filter(pdf_file)
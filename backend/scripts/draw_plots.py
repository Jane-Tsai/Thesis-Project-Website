import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sklearn.metrics import f1_score
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, roc_curve, auc, f1_score, accuracy_score, precision_score, recall_score, roc_auc_score

# 剔除前后roc对比图
RUN_ROC_COMPARISON = False

plt.rcParams['font.sans-serif'] = ['SimSun', 'STSong', 'Times New Roman']
plt.rcParams['axes.unicode_minus'] = False   
# 创建保存图表文件夹
os.makedirs("figures", exist_ok=True)


# 绘制混淆矩阵热力图
def plot_confusion(y_true, y_pred, title, save_name):
    plt.figure(figsize=(6, 5))
    cm = confusion_matrix(y_true, y_pred)
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", cbar=False)
    plt.title(title)
    plt.xlabel("预测标签")
    plt.ylabel("真实标签")
    plt.tight_layout()
    plt.savefig(f"figures/{save_name}.png", dpi=300)
    plt.close()


# 绘制所有的混淆矩阵
def all_plot_confusions(models):
    for name, y_pred, _ in models:
        plot_confusion(y_test, y_pred, f"{name} 混淆矩阵", f"confusion_{name.lower()}")
    
    print("\n✅ 5个模型的混淆矩阵均已保存到 figures/ 文件夹!")


# ROC曲线对比图
def plot_multi_models_roc(models, y_test):
    plt.figure(figsize=(10, 6))
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    for i, (name, y_pred, scores) in enumerate(models):
        if name in ['IsolationForest', 'OneClassSVM']:
            fpr, tpr, _ = roc_curve(y_test, -scores)
        else:
            fpr, tpr, _ = roc_curve(y_test, scores)

        roc_auc = auc(fpr, tpr)
        plt.plot(fpr, tpr, color=colors[i], linewidth=2, label=f"{name} | AUC = {roc_auc:.4f}")
    
    plt.plot([0, 1], [0, 1], "k--", linewidth=1, label="随机猜测 (AUC = 0.5000)")
    plt.xlabel("假阳性率 (FPR)", fontsize=12)
    plt.ylabel("真阳性率 (TPR)", fontsize=12)
    plt.title("ROC 曲线对比", fontsize=14)
    plt.legend(loc="lower right")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig("figures/roc_curve.png", dpi=300)
    plt.close()    
    print("\n✅ ROC曲线对比图已保存到: figures/roc_curve.png")


# 多模型准确率柱状图
def plot_multi_models_acc(names, models):
    acc_list = [accuracy_score(y_test, y_pred) * 100 for _, y_pred, _ in models]

    plt.figure(figsize=(10, 6))
    bars = plt.bar(names, acc_list, color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"])
    plt.title("五大模型准确率对比", fontsize=14)
    plt.ylabel("准确率(%)", fontsize=12)
    plt.ylim(80, 105)

    # 显示数值
    for bar, acc in zip(bars, acc_list):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{acc:.4f}%", ha="center", fontsize=12)

    plt.tight_layout()
    plt.savefig("figures/bar_accuracy.png", dpi=300)
    plt.close()

    print("\n✅ 多模型准确率柱状图已保存到: figures/bar_accuracy.png")


# 多模型 F1 分数柱状图
def plot_multi_models_f1(names, models):
    f1_list = [f1_score(y_test, y_pred) for _, y_pred, _ in models]

    plt.figure(figsize=(9, 6))
    bars = plt.bar(names, f1_list, color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"])
    plt.title("五大模型 F1 分数对比", fontsize=14)
    plt.ylabel("F1 分数", fontsize=12)
    plt.ylim(0.5, 1.05)

    for bar, f1 in zip(bars, f1_list):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                f"{f1:.4f}", ha="center", fontsize=11)

    plt.tight_layout()
    plt.savefig("figures/bar_f1.png", dpi=300)
    plt.close()

    print("\n✅ 多模型F1分数柱状图已保存到: figures/bar_f1.png")

# 多模型召回率柱状图
def plot_multi_models_recall(names, models):
    recall_list = [recall_score(y_test, y_pred) for _, y_pred, _ in models]

    plt.figure(figsize=(10, 6))
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    bars = plt.bar(names, recall_list, color=colors)
    plt.title("五大模型召回率对比", fontsize=14)
    plt.ylabel("召回率", fontsize=12)
    plt.ylim(0.5, 1.05)

    for bar, rec in zip(bars, recall_list):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                f"{rec:.4f}", ha="center", fontsize=11)

    plt.tight_layout()
    plt.savefig("figures/bar_recall.png", dpi=300)
    plt.close()
    print("\n✅ 多模型召回率柱状图已保存到: figures/bar_recall.png")

# 性能汇总表
def performance_table(models, y_test):
    print("\n" + "=" * 80)
    print("✅ 模型性能汇总表")
    print("=" * 80)
    print(f"{'模型':<16} {'准确率':<7} {'精确率':<7} {'召回率':<8} {'F1':<9} {'AUC':<10} {'误报率':<10}")
    print("-" * 80)

    for name, y_pred, scores in models:
        acc = float(accuracy_score(y_test, y_pred)*100)
        prec = float(precision_score(y_test, y_pred, zero_division=0))
        rec = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))
        if name in ['IsolationForest', 'OneClassSVM']:
            auc_score = float(roc_auc_score(y_test, -scores))
        else:
            auc_score = float(roc_auc_score(y_test, scores))
        
        cm = confusion_matrix(y_test, y_pred)
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
            fpr = float(fp / (fp + tn)*100) if (fp + tn) > 0 else 0.0
        else:
            fpr = 0

        acc_str = f"{acc:.2f}%"
        fpr_str = f"{fpr:.2f}%"
        
        print(f"{name:<18} {acc_str:<10} {prec:<10.4f} {rec:<10.4f} {f1:<10.4f} {auc_score:<10.4f} {fpr_str:<10}")

    print("=" * 80)


# ROC曲线对比图（剔除前后合并）
def plot_roc_comparison(models_old, models_new, y_test_old, y_test_new):
    fig, ax = plt.subplots(1, 1, figsize=(12, 8))
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
    model_names = ['IF', 'SVM', 'XGB', 'RF', 'LGB']
    
    # 剔除前（虚线）主图
    for i, (name, y_pred, scores) in enumerate(models_old):
        if name in ['IsolationForest', 'OneClassSVM']:
            fpr, tpr, _ = roc_curve(y_test_old, -scores)
        else:
            fpr, tpr, _ = roc_curve(y_test_old, scores)

        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, color=colors[i], linestyle='--', linewidth=1.5,
                label=f"{model_names[i]} (剔除前) AUC={roc_auc:.3f}")
    
    # 剔除后（实线）
    for i, (name, y_pred, scores) in enumerate(models_new):
        if name in ['IsolationForest', 'OneClassSVM']:
            fpr, tpr, _ = roc_curve(y_test_new, -scores)
        else:
            fpr, tpr, _ = roc_curve(y_test_new, scores)

        roc_auc = auc(fpr, tpr)
        ax.plot(fpr, tpr, color=colors[i], linestyle='-', linewidth=2,
                label=f"{model_names[i]} (剔除后) AUC={roc_auc:.3f}")
    
    # 随机猜测线
    ax.plot([0, 1], [0, 1], 'k:', linewidth=1, label="随机猜测 (AUC = 0.500)")
    
    ax.set_xlabel("假阳性率 (FPR)", fontsize=12)
    ax.set_ylabel("真阳性率 (TPR)", fontsize=12)
    ax.set_title("特征筛选前后 ROC 曲线对比", fontsize=14)
    ax.grid(alpha=0.3)

    # 添加局部放大子图
    axins = ax.inset_axes([0.5, 0.1, 0.45, 0.45])  # [x, y, width, height]
    axins.set_xlim(-0.002, 0.05)
    axins.set_ylim(0.85, 1.02)
    axins.grid(alpha=0.3)

    # 子图中绘制曲线
    for i, (name, y_pred, scores) in enumerate(models_old):
        if name in ['IsolationForest', 'OneClassSVM']:
            fpr, tpr, _ = roc_curve(y_test_old, -scores)
        else:
            fpr, tpr, _ = roc_curve(y_test_old, scores)

        axins.plot(fpr, tpr, color=colors[i], linestyle='--', linewidth=1.5)
    
    for i, (name, y_pred, scores) in enumerate(models_new):
        if name in ['IsolationForest', 'OneClassSVM']:
            fpr, tpr, _ = roc_curve(y_test_new, -scores)
        else:
            fpr, tpr, _ = roc_curve(y_test_new, scores)

        axins.plot(fpr, tpr, color=colors[i], linestyle='-', linewidth=2)
    
    axins.plot([0, 1], [0, 1], 'k:', linewidth=1)
    
    # 主图标注放大区域
    ax.indicate_inset_zoom(axins, edgecolor="gray")
    
    # 图例放在图外右侧
    ax.legend(loc='center left', bbox_to_anchor=(1.02, 0.5), fontsize=9)
    
    plt.tight_layout()
    plt.savefig("figures/roc_comparison.png", dpi=500, bbox_inches='tight')
    plt.close()
    
    print("\n✅ ROC对比图已保存到: figures/roc_comparison.png")

def diagnose_data_issues(pred_data):
    print("\n" + "=" * 80)
    print("数据诊断")
    print("=" * 80)
    
    for key in pred_data.keys():
        data = pred_data[key]
        print(f"\n{key}:")
        print(f"  形状: {data.shape}")
        print(f"  NaN数量: {np.isnan(data).sum()}")
        print(f"  Inf数量: {np.isinf(data).sum()}")
        print(f"  范围: [{np.nanmin(data):.4f}, {np.nanmax(data):.4f}]")
        
        # 特别检查 RF 的 prob_rf
        if key == 'prob_rf':
            print(f"  前10个值: {data[:10]}")
            print(f"  唯一值数量: {len(np.unique(data))}")


if __name__ == '__main__':
    # 加载保存的预测结果
    pred_data = np.load("results/predictions.npz")
    diagnose_data_issues(pred_data)
    
    y_test = pred_data["y_test"]
    y_pred_if = pred_data["y_pred_if"]
    y_pred_svm = pred_data["y_pred_svm"]
    y_pred_xgb = pred_data["y_pred_xgb"]
    y_pred_rf = pred_data["y_pred_rf"]
    y_pred_lgb = pred_data["y_pred_lgb"]

    score_if = pred_data["score_if"]
    score_svm = pred_data["score_svm"]
    prob_xgb = pred_data["prob_xgb"]
    prob_rf = pred_data["prob_rf"]
    prob_lgb = pred_data["prob_lgb"]

    models = [
        ("IsolationForest", y_pred_if, score_if),
        ("OneClassSVM", y_pred_svm, score_svm),
        ("XGBoost", y_pred_xgb, prob_xgb),
        ("RandomForest", y_pred_rf, prob_rf),
        ("LightGBM", y_pred_lgb, prob_lgb),
    ]

    names = ["IF", "SVM", "XGB", "RF", "LGB"]
    
    # 打印性能汇总表
    performance_table(models, y_test)
    # 绘制所有的混淆矩阵
    all_plot_confusions(models)
    # 绘制ROC对比图
    plot_multi_models_roc(models, y_test)
    # 多模型准确率柱状图
    plot_multi_models_acc(names, models)
    # 多模型 F1 分数柱状图
    plot_multi_models_f1(names, models)
    # 多模型召回率柱状图
    plot_multi_models_recall(names, models)
    # 绘制合并的ROC对比图
    if RUN_ROC_COMPARISON:
        pred_data_old = np.load("results/predictions.npz")
        y_test_old = pred_data_old["y_test"]
        models_old = [
            ("IsolationForest", pred_data_old["y_pred_if"], pred_data_old["score_if"]),
            ("OneClassSVM", pred_data_old["y_pred_svm"], pred_data_old["score_svm"]),
            ("XGBoost", pred_data_old["y_pred_xgb"], pred_data_old["prob_xgb"]),
            ("RandomForest", pred_data_old["y_pred_rf"], pred_data_old["prob_rf"]),
            ("LightGBM", pred_data_old["y_pred_lgb"], pred_data_old["prob_lgb"]),
        ]
        plot_roc_comparison(models_old, models, y_test_old, y_test)
        
    print("\n✅ 图表已全部保存在 figures/ 文件夹中!")


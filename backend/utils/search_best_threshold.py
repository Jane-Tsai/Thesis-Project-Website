import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score, confusion_matrix

def search_best_threshold(
    scores, y_test,
    percentile_range=None,  # 无监督用百分位数
    max_fpr=0.1,
    direction='lower'  # 'lower': 分数越低越异常(IF/SVM), 'higher': 分数越高越异常(有监督概率)
):
    """统一阈值搜索：无监督/有监督通用"""
    best = {
        "f1": 0, "precision": 0, "recall": 0, "fpr": 1.0,
        "percentile": None, "threshold": None, "y_pred": None
    }

    # 百分位数搜索
    if percentile_range is not None:
        for p in percentile_range:
            threshold = np.percentile(scores, p)

            if direction == 'lower':
                y_pred = (scores < threshold).astype(int)   # 分数低 = 异常
            elif direction == 'higher':
                y_pred = (scores >= threshold).astype(int)  # 分数高 = 异常
            else:
                raise ValueError(f"direction必须是'lower'或'higher'，得到: {direction}")
            
            f1 = f1_score(y_test, y_pred, zero_division=0)
            prec = precision_score(y_test, y_pred, zero_division=0)
            recall = recall_score(y_test, y_pred, zero_division=0)

            cm = confusion_matrix(y_test, y_pred)
            fpr = 1.0
            if cm.shape == (2, 2):
                tn, fp, fn, tp = cm.ravel()
                fpr = fp / (fp + tn) if (fp + tn) > 0 else 1.0

            if fpr >= max_fpr:
                continue

            if (prec > best["precision"]) or (prec == best["precision"] and f1 > best["f1"]):
                best.update({
                    "f1": f1, "precision": prec, "recall": recall, "fpr": fpr,
                    "percentile": p, "y_pred": y_pred
                })

    if best["y_pred"] is None:
        print(f"\n警告: 未找到满足FPR < {max_fpr} 约束的阈值，使用默认百分位数10%")
        default_percentile = 10.0
        threshold = np.percentile(scores, default_percentile)

        if direction == 'lower':
            y_pred = (scores < threshold).astype(int)
        elif direction == 'higher':
            y_pred = (scores >= threshold).astype(int)

        # 计算指标
        f1 = f1_score(y_test, y_pred, zero_division=0)
        prec = precision_score(y_test, y_pred, zero_division=0)
        recall = recall_score(y_test, y_pred, zero_division=0)
        
        cm = confusion_matrix(y_test, y_pred)
        fpr = 1.0
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
            fpr = fp / (fp + tn) if (fp + tn) > 0 else 1.0
        
        # 更新best字典
        best.update({
            "f1": f1,
            "precision": prec,
            "recall": recall,
            "fpr": fpr,
            "percentile": default_percentile,
            "threshold": threshold,
            "y_pred": y_pred
        })
        
        print(f"   使用百分位数: {default_percentile}%")
        print(f"   实际阈值: {threshold:.6f}")
        print(f"   误报率FPR: {fpr:.6f}")
        
    return best
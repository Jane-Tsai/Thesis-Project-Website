import numpy as np
from sklearn.metrics import roc_auc_score, accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from django.conf import settings
import numpy as np
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

is_run_old = True
is_run_new = True

BASE_DIR = settings.BASE_DIR

predictions_path_old= os.path.join(BASE_DIR, 'results', 'predictions.npz')
predictions_path_new= os.path.join(BASE_DIR, 'results_new', 'predictions.npz')


def load_score_pred(pred_data):
    y_test = pred_data["y_test"]

    score_if = pred_data["score_if"]
    score_svm = pred_data["score_svm"]
    prob_xgb = pred_data["prob_xgb"]
    prob_rf = pred_data["prob_rf"]
    prob_lgb = pred_data["prob_lgb"]

    y_pred_if = pred_data["y_pred_if"]
    y_pred_svm = pred_data["y_pred_svm"]
    y_pred_xgb = pred_data["y_pred_xgb"]
    y_pred_rf = pred_data["y_pred_rf"]
    y_pred_lgb = pred_data["y_pred_lgb"]

    return y_test, score_if, score_svm, prob_xgb, prob_rf, prob_lgb, y_pred_if, y_pred_svm, y_pred_xgb, y_pred_rf, y_pred_lgb

def evaluate(y_true, y_pred, y_score, model_name):
    acc = accuracy_score(y_true, y_pred)
    prec = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    auc = roc_auc_score(y_true, y_score)
    
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = cm.ravel() if cm.shape == (2, 2) else (0, 0, 0, 0)
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0

    return [model_name, acc, prec, recall, f1, auc, fpr]


def evaluate_all(y_test, y_pred_if, score_if, y_pred_svm, score_svm, y_pred_xgb, prob_xgb, y_pred_rf, prob_rf, y_pred_lgb, prob_lgb):
    results = []
    results.append(evaluate(y_test, y_pred_if, -score_if, "IsolationForest"))
    results.append(evaluate(y_test, y_pred_svm, -score_svm, "OneClassSVM"))
    results.append(evaluate(y_test, y_pred_xgb, prob_xgb, "XGBoost-Optuna"))
    results.append(evaluate(y_test, y_pred_rf, prob_rf, "RandomForest-Optuna"))
    results.append(evaluate(y_test, y_pred_lgb, prob_lgb, "LightGBM-Optuna"))

    print(f"{'模型':<17} {'准确率':<15} {'精确率':<8} {'召回率':<10} {'F1':<10} {'AUC':<12} {'误报率':<12}")
    print("-" * 100)

    for res in results:
        name, acc, prec, rec, f1, auc, fpr = res
        print(f"{name:<23} {acc:<12.6f} {prec:<12.6f} {rec:<12.6f} {f1:<12.6f} {auc:<12.6f} {fpr:<12.6f}")

    print('='*100)


if __name__ == '__main__':
    if is_run_old:
        print("=" * 100)
        print('\n原始特征集（15维）- 模型评估结果')
        print("=" * 100)
        pred_data = np.load(predictions_path_old)
        y_test, score_if, score_svm, prob_xgb, prob_rf, prob_lgb, y_pred_if, y_pred_svm, y_pred_xgb, y_pred_rf, y_pred_lgb = load_score_pred(pred_data)
        evaluate_all(y_test, y_pred_if, score_if, y_pred_svm, score_svm, y_pred_xgb, prob_xgb, y_pred_rf, prob_rf, y_pred_lgb, prob_lgb)
    if is_run_new:
        print('\n'+"=" * 100)
        print('剔除后特征集（16维）- 模型评估结果')
        print("=" * 100)
        pred_data = np.load(predictions_path_new)
        y_test, score_if, score_svm, prob_xgb, prob_rf, prob_lgb, y_pred_if, y_pred_svm, y_pred_xgb, y_pred_rf, y_pred_lgb = load_score_pred(pred_data)
        evaluate_all(y_test, y_pred_if, score_if, y_pred_svm, score_svm, y_pred_xgb, prob_xgb, y_pred_rf, prob_rf, y_pred_lgb, prob_lgb)
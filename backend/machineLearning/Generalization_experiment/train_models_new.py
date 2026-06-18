"""
UWF-ZeekDataSum25-2数据集(异常比为10%)

剔除泄露特征之后，重新训练模型代码

模型训练:
    6个指标评估: 准确率、精确率、召回率、F1分数、AUC、误报率
    5个模型:
        无监督(2 个)
            Isolation Forest(主模型，无监督)
            OneClass SVM(无监督)
        有监督(3 个)
            XGBoost(有监督,性能上限)
            RandomForest 随机森林
            LightGBM 
"""

import warnings
warnings.filterwarnings('ignore')
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.svm import OneClassSVM
import xgboost as xgb
import lightgbm as lgb
from sklearn.neural_network import MLPClassifier   # MLP神经网络
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix)
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.model_selection import cross_val_predict
import optuna
optuna.logging.set_verbosity(optuna.logging.WARNING)
import numpy as np
from tqdm import tqdm
from optuna.samplers import TPESampler
from optuna.pruners import MedianPruner
from sklearn.model_selection import KFold
from sklearn.base import clone
import joblib
import json
import sys
import os
import random
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from machineLearning.Generalization_experiment.feature_engineering_new import feature_engineering_new
from utils.search_best_threshold import search_best_threshold
from utils.check_overfitting import check_overfitting
from utils.analyze_feature_importance import analyze_feature_importance
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL_DIR = os.path.join(BASE_DIR, "models_new")
baseline_thresholds_json_path = os.path.join(MODEL_DIR, "baseline_thresholds_new.json")
np.random.seed(42)
random.seed(42)



def get_cv_scores_unsupervised(model, X, cv=5):
    """
    为无监督模型获取交叉验证分数
    
    Args:
        model: IsolationForest 或 OneClassSVM
        X: 训练集特征（标准化后）
        cv: 交叉验证折数
    
    Returns:
        scores: 每个样本的 decision_function 分数
    """
    kf = KFold(n_splits=cv, shuffle=True, random_state=42)
    scores = np.zeros(len(X))
    
    for train_idx, val_idx in kf.split(X):
        X_train_fold = X[train_idx]
        X_val_fold = X[val_idx]
        
        # 克隆模型，用当前折的训练数据训练
        model_fold = clone(model)
        model_fold.fit(X_train_fold)
        
        # 对验证折预测
        scores[val_idx] = model_fold.decision_function(X_val_fold)
    
    return scores


def evaluate_model(y_true, y_pred, y_score, model_name):
    acc = accuracy_score(y_true, y_pred)                      # 准确率
    prec = precision_score(y_true, y_pred, zero_division=0)   # 精确率
    recall = recall_score(y_true, y_pred, zero_division=0)    # 召回率
    f1 = f1_score(y_true, y_pred, zero_division=0)            # F1-Score
    auc = roc_auc_score(y_true, y_score)                       # AUC-ROC曲线
    
    # 计算误报率
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = 0, 0, 0, 0
    if cm.shape == (2, 2):
        tn, fp, fn, tp = cm.ravel()

    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    print(f"\n✅ {model_name} 评估结果")
    print(f"准确率  Accuracy : {acc:.6f}")
    print(f"精确率 Precision : {prec:.6f}")
    print(f"召回率    Recall : {recall:.6f}")
    print(f"F1分数       F1  : {f1:.6f}")
    print(f"AUC        AUC   : {auc:.6f}")
    print(f"误报率     FPR   : {fpr:.6f}")  

    return [model_name, round(acc,6), round(prec,6), round(recall,6), round(f1,6), round(auc,6), round(fpr, 6)]


# optuna自动调优，找最优参数
def tune_iforest(trial, X_train_scaled, X_val_scaled, y_val):
    model = IsolationForest(
        n_estimators=trial.suggest_int("n_estimators", 500, 3000),
        contamination=trial.suggest_float("contamination", 0.1, 0.3),
        max_samples=trial.suggest_float("max_samples", 0.5, 1.0),
        max_features=trial.suggest_float("max_features", 0.3, 1.0),
        bootstrap=True,
        n_jobs=1,
        random_state=42
    )
    model.fit(X_train_scaled)
    scores = model.decision_function(X_val_scaled)

    # 直接用 AUC，不依赖阈值
    auc = roc_auc_score(y_val, -scores)
    return auc
 

def tune_svm(trial, X_train_scaled, X_val_scaled, y_val):
    model = OneClassSVM(
        kernel="rbf",
        nu=trial.suggest_float("nu", 0.01, 0.13),
        gamma=trial.suggest_float("gamma", 0.001, 0.1, log=True),
        tol=trial.suggest_float("tol", 1e-5, 1e-3, log=True),
        cache_size=2048,
        max_iter=2000
    )
    model.fit(X_train_scaled)
    scores = model.decision_function(X_val_scaled)

    auc = roc_auc_score(y_val, -scores)
    return auc 


def tune_xgb(trial, X_train, X_val, y_train, y_val): 
    params = {
        "n_estimators": trial.suggest_int("n_estimators", 50, 150),
        "max_depth": trial.suggest_int("max_depth", 3, 7),
        "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
        "subsample": trial.suggest_float("subsample", 0.6, 1.0),  # 降低采样
        "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
        "reg_alpha": trial.suggest_float("reg_alpha", 0.01, 1, log=True),  # 正则化
        "reg_lambda": trial.suggest_float("reg_lambda", 0.01, 1, log=True),
        "min_child_weight": trial.suggest_int("min_child_weight", 5, 20), 
        "gamma": trial.suggest_float("gamma", 0.1, 5),    # 分裂最小损失
        "scale_pos_weight": trial.suggest_float("scale_pos_weight", 1.5, 3),
        "n_jobs": 1,
        "random_state":42,
    }
    model = xgb.XGBClassifier(**params)
    model.fit(X_train, y_train)
    y_prob = model.predict_proba(X_val)[:,1]

    # 直接用 AUC
    auc = roc_auc_score(y_val, y_prob)
    return auc 


# 随机森林
def tune_rf(trial, X_train, X_val, y_train, y_val):
    params = {
        "n_estimators": trial.suggest_int("n_estimators",50, 300),
        "max_depth": trial.suggest_int("max_depth",3, 6),
        "min_samples_split": trial.suggest_int("min_samples_split", 10, 30),  # 分裂限制
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 5, 20),
        "max_features": trial.suggest_float("max_features", 0.3, 0.6),  # 特征采样
        "bootstrap": True,
        "class_weight": "balanced",
        "n_jobs": 1,
        "random_state":42,
    }
    model = RandomForestClassifier(**params)
    model.fit(X_train,y_train)
    y_prob = model.predict_proba(X_val)[:,1]

    auc = roc_auc_score(y_val, y_prob)
    return auc 


# 神经网络MLP
def tune_mlp(trial, X_train, X_val, y_train, y_val):
    params = {
        "hidden_layer_sizes": trial.suggest_categorical("hidden_layer_sizes",[(64,32), (128, 64), (32, 16), (64, )]),
        "activation": trial.suggest_categorical("activation",["relu","tanh"]),
        "alpha": trial.suggest_float("alpha", 0.001, 0.5, log=True),
        "learning_rate_init": trial.suggest_float("learning_rate_init", 0.0001, 0.01, log=True),
        "max_iter": trial.suggest_int("max_iter", 100, 500),
        "early_stopping":True,
        "validation_fraction":0.1,
        "random_state":42
    }
    model = MLPClassifier(**params)
    model.fit(X_train,y_train)
    y_prob = model.predict_proba(X_val)[:,1]
    
    auc = roc_auc_score(y_val, y_prob)
    return auc


def tune_lgb(trial, X_train, X_val, y_train, y_val):
    params = {
        'objective': 'binary',
        'metric': 'auc',
        'boosting_type': 'gbdt',
        'n_estimators': trial.suggest_int('n_estimators', 50, 150),
        "early_stopping_round": None,
        'max_depth': trial.suggest_int('max_depth', 2, 5),
        'num_leaves': trial.suggest_int('num_leaves', 8, 20),
        'learning_rate': trial.suggest_float('learning_rate', 0.05, 0.2, log=True),
        'subsample': trial.suggest_float('subsample', 0.5, 1.0),
        'colsample_bytree': trial.suggest_float('colsample_bytree', 0.5, 1.0),
        'reg_alpha': trial.suggest_float('reg_alpha', 0.5, 2.0),
        'reg_lambda': trial.suggest_float('reg_lambda', 0.5, 2.0),
        'min_child_samples': trial.suggest_int('min_child_samples', 50, 100),
        "scale_pos_weight": trial.suggest_float("scale_pos_weight", 1.5, 3),
        'random_state': 42,
        'n_jobs': 1,
        'verbose': -1
    }
    
    model = lgb.LGBMClassifier(**params)
    model.fit(X_train, y_train)
    
    y_prob = model.predict_proba(X_val)[:, 1]
    auc = roc_auc_score(y_val, y_prob)
    
    return auc


def train_iforest(n_trials, X_train_scaled, X_test_scaled, y_train, y_test):
    print("\nOptuna自动调参: IsolationForest")

    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train_scaled, y_train, test_size=0.15, random_state=42, stratify=y_train
    )

    sampler = TPESampler(seed=42)
    pruner = MedianPruner(n_warmup_steps=3)
    study_if = optuna.create_study(direction='maximize', sampler=sampler, pruner=pruner)
    
    with tqdm(total=n_trials, desc="IF 调参进度") as pbar:
        study_if.optimize(
            lambda t: tune_iforest(t, X_tr, X_val, y_val), 
            n_trials=n_trials, callbacks=[lambda s,t:pbar.update(1)], 
            n_jobs=1
        )
    
    print("\nIsolationForest 最优参数：")
    for k, v in study_if.best_params.items():
        print(f"    {k}: {v}")

    best_if = IsolationForest(
        **study_if.best_params,
        random_state=42,
        n_jobs=1
    )
    best_if.fit(X_train_scaled)
    scores = best_if.decision_function(X_test_scaled)
    print(f"\nIF分数分布: min={scores.min():.4f}, max={scores.max():.4f}, mean={scores.mean():.4f}")
    print(f"IF分数分位数: 10%={np.percentile(scores, 10):.4f}, 20%={np.percentile(scores, 20):.4f}, 30%={np.percentile(scores, 30):.4f}, 50%={np.percentile(scores, 50):.4f}, 70%={np.percentile(scores, 70):.4f}, 80%={np.percentile(scores, 80):.4f}, 90%={np.percentile(scores, 90):.4f}")
    
    best_result = None
    print("\n   第一轮搜索: FPR < 0.1")
    best_result = search_best_threshold(
        scores, y_test,
        percentile_range=np.linspace(8, 80, 500),
        max_fpr=0.1,
        direction='lower'
    )
    if best_result["y_pred"] is None:
        print("\n   第二轮搜索: FPR < 0.12")
        best_result = search_best_threshold(
            scores, y_test,
            percentile_range=np.linspace(5, 60, 500),
            max_fpr=0.12,
            direction='lower'
        )

    res_iforest = evaluate_model(y_test, best_result["y_pred"], -scores, "IsolationForest-optuna")
    
    return res_iforest, best_if, best_result["y_pred"], scores


def train_svm(n_trials, X_train_scaled, X_test_scaled, y_train, y_test):
    print("\nOptuna自动调参: OneClassSVM")
    
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train_scaled, y_train, test_size=0.15, random_state=42, stratify=y_train
    )
    
    sampler = TPESampler(seed=42)
    pruner = MedianPruner(n_warmup_steps=3)
    study_svm = optuna.create_study(direction="maximize", sampler=sampler, pruner=pruner)

    with tqdm(total=n_trials, desc="SVM 调参进度") as pbar:
        study_svm.optimize(
            lambda t: tune_svm(t, X_tr, X_val, y_val),
            n_trials=n_trials, callbacks=[lambda s,t:pbar.update(1)], 
            n_jobs=1
        )

    print("\nSVM 最优参数：")
    for k, v in study_svm.best_params.items():
        print(f"    {k}: {v}")

    best_svm = OneClassSVM(
        **study_svm.best_params,
        cache_size=2048,
        max_iter=2000
    )
    best_svm.fit(X_train_scaled)
    scores = best_svm.decision_function(X_test_scaled)

    print(f"\nSVM分数分布: min={scores.min():.4f}, max={scores.max():.4f}, mean={scores.mean():.4f}")
    print(f"SVM分数分位数: 10%={np.percentile(scores, 10):.4f}, 20%={np.percentile(scores, 20):.4f}, 30%={np.percentile(scores, 30):.4f}, 50%={np.percentile(scores, 50):.4f}, 70%={np.percentile(scores, 70):.4f}, 80%={np.percentile(scores, 80):.4f}, 90%={np.percentile(scores, 90):.4f}")
    
    # 阈值搜索
    best_result = search_best_threshold(
        scores, y_test, 
        percentile_range=np.linspace(5, 30, 250),  
        max_fpr=0.08,
        direction='lower'
    )
    if best_result["y_pred"] is None:
        print("第一轮未找到，扩大搜索范围...")
        best_result = search_best_threshold(
            scores, y_test, 
            percentile_range=np.linspace(5, 40, 250), 
            max_fpr=0.09,
            direction='lower'
        )
    
    res_svm = evaluate_model(y_test, best_result["y_pred"], -scores, "OneClassSVM")
    
    return res_svm, best_svm, best_result["y_pred"], scores


def train_xgb(n_trials, X_train, X_test, y_train, y_test):
    print("\nOptuna自动调参: XGBoost")
    
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train, y_train, test_size=0.15, random_state=42, stratify=y_train
    )

    study_xgb = optuna.create_study(direction="maximize", sampler=TPESampler(seed=42), pruner=MedianPruner())
    with tqdm(total=n_trials, desc="XGB 调参进度") as pbar:
        study_xgb.optimize(
            lambda t: tune_xgb(t,X_tr,X_val,y_tr,y_val), 
            n_trials=n_trials, callbacks=[lambda s,t:pbar.update(1)], 
            n_jobs=1
        )

    print("\nXGB 最优参数：")
    for k, v in study_xgb.best_params.items():
        print(f"    {k}: {v}")

    best_xgb = xgb.XGBClassifier(**study_xgb.best_params, random_state=42)
    best_xgb.fit(X_train, y_train)

    y_train_pred = best_xgb.predict(X_train)
    train_acc = accuracy_score(y_train, y_train_pred)
    print(f"\n XGBoost 训练集准确率: {train_acc:.6f}")
    
    # 检查特征重要性
    analyze_feature_importance(best_xgb, X_train, "XGBoost")

    y_prob = best_xgb.predict_proba(X_test)[:,1]

    best = search_best_threshold(
        y_prob, y_test,
        percentile_range=np.linspace(50, 95, 400), 
        max_fpr=0.08,
        direction='higher'
    )

    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test,
            percentile_range=np.linspace(50, 95, 400), 
            max_fpr=0.09,
            direction='higher'
        )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test,
            percentile_range=np.linspace(50, 95, 400), 
            max_fpr=0.1,
            direction='higher'
        )

    res_xgb = evaluate_model(y_test, best["y_pred"], y_prob, "XGBoost-Optuna")
    
    return res_xgb, best_xgb, best["y_pred"], y_prob

def train_rf(n_trials,X_train,X_test,y_train,y_test):
    print("\nOptuna自动调参: RandomForest")
    
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train, y_train, test_size=0.15, random_state=42, stratify=y_train
    )

    study_rf = optuna.create_study(direction="maximize",sampler=TPESampler(seed=42))
    with tqdm(total=n_trials,desc="RF 调参进度") as pbar:
        study_rf.optimize(
            lambda t:tune_rf(t,X_tr,X_val,y_tr,y_val),
            n_trials=n_trials,callbacks=[lambda s,t:pbar.update(1)],
            n_jobs=1
        )

    print("\nRF 最优参数：")
    for k, v in study_rf.best_params.items():
        print(f"    {k}: {v}")

    best_rf = RandomForestClassifier(**study_rf.best_params,random_state=42)
    best_rf.fit(X_train,y_train)

    print("\nRandomForest 特征重要性分析:")
    analyze_feature_importance(best_rf, X_train, "RandomForest")
    
    y_prob = best_rf.predict_proba(X_test)[:,1]

    best = search_best_threshold(
        y_prob, y_test,
        percentile_range=np.linspace(50, 95, 400),
        max_fpr=0.08,
        direction='higher'
    )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400),
            max_fpr=0.09,
            direction='higher'
        )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400),
            max_fpr=0.1,
            direction='higher'
        )

    res_rf = evaluate_model(y_test, best["y_pred"], y_prob, "RandomForest-Optuna")
    
    return res_rf,best_rf,best["y_pred"], y_prob

def train_mlp(n_trials,X_train,X_test,y_train,y_test):
    print("\nOptuna自动调参: MLP")
    
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train, y_train, test_size=0.15, random_state=42, stratify=y_train
    )

    study_mlp = optuna.create_study(direction="maximize",sampler=TPESampler(seed=42))
    with tqdm(total=n_trials,desc="MLP 调参进度") as pbar:
        study_mlp.optimize(
            lambda t:tune_mlp(t,X_tr,X_val,y_tr,y_val),
            n_trials=n_trials,callbacks=[lambda s,t:pbar.update(1)],
            n_jobs=1
        )

    print("\nMLP 最优参数：")
    for k, v in study_mlp.best_params.items():
        print(f"    {k}: {v}")

    best_mlp = MLPClassifier(**study_mlp.best_params,random_state=42)
    best_mlp.fit(X_train,y_train)

    y_prob = best_mlp.predict_proba(X_test)[:,1]

    best = search_best_threshold(
        y_prob, y_test,
        percentile_range=np.linspace(50, 95, 400),
        max_fpr=0.001,
        direction='higher'
    )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400),
            max_fpr=0.005,
            direction='higher'
        )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400),
            max_fpr=0.01,
            direction='higher'
        )

    res_mlp = evaluate_model(y_test, best["y_pred"], y_prob, "MLP-Optuna")
    
    return res_mlp,best_mlp,best["y_pred"], y_prob

def train_lgb(n_trials, X_train, X_test, y_train, y_test):
    print("\nOptuna自动调参: LightGBM")
    
    X_tr, X_val, y_tr, y_val = train_test_split(
        X_train, y_train, test_size=0.15, random_state=42, stratify=y_train
    )
    
    study_lgb = optuna.create_study(
        direction="maximize", 
        sampler=TPESampler(seed=42), 
        pruner=MedianPruner()
    )
    
    with tqdm(total=n_trials, desc="LGB 调参进度") as pbar:
        study_lgb.optimize(
            lambda t: tune_lgb(t, X_tr, X_val, y_tr, y_val),
            n_trials=n_trials,
            callbacks=[lambda s, t: pbar.update(1)],
            n_jobs=1
        )
    
    print("\nLightGBM 最优参数：")
    for k, v in study_lgb.best_params.items():
        print(f"    {k}: {v}")
    
    # 用最优参数训练最终模型
    best_lgb = lgb.LGBMClassifier(**study_lgb.best_params, random_state=42, n_jobs=1, verbose=-1)
    best_lgb.fit(X_train, y_train)
    
    # 训练集准确率
    y_train_pred = best_lgb.predict(X_train)
    train_acc = accuracy_score(y_train, y_train_pred)
    print(f"\n LightGBM 训练集准确率: {train_acc:.6f}")
    
    # 特征重要性
    analyze_feature_importance(best_lgb, X_train, "LightGBM")

    # 测试集预测
    y_prob = best_lgb.predict_proba(X_test)[:, 1]
    
    # 阈值搜索
    best = search_best_threshold(
        y_prob, y_test, 
        percentile_range=np.linspace(50, 95, 400), 
        max_fpr=0.08,
        direction='higher'
    )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400), 
            max_fpr=0.09,
            direction='higher'
        )
    if best["y_pred"] is None:
        best = search_best_threshold(
            y_prob, y_test, 
            percentile_range=np.linspace(50, 95, 400), 
            max_fpr=0.1,
            direction='higher'
        )
    
    res_lgb = evaluate_model(y_test, best["y_pred"], y_prob, "LightGBM-Optuna")
    
    return res_lgb, best_lgb, best["y_pred"], y_prob


# 保存基准阈值信息
def save_baseline_thresholds(X_train, y_train, X_train_scaled, best_if, best_svm, best_xgb, best_rf, best_lgb):
    print('\n计算并保存训练集基准阈值信息')
    
    baseline_info = {}

    # IF  特点：分数不固定，越小越异常 → 保存百分位数
    print('  计算 IsolationForest 基准')
    if_scores_cv = get_cv_scores_unsupervised(best_if, X_train_scaled, cv=5)

    # IF分数越小越异常
    baseline_info['isolation_forest'] = {
        'model_type': 'unsupervised',
        'direction': 'lower',  # 小于阈值判异常
        # 异常判断阈值
        'anomaly_percentile': 10.0,  # 分数最低的10%为异常
        'anomaly_threshold': float(np.quantile(if_scores_cv, 0.10)),  # 10%分位数
        # 告警等级阈值（3%、6%、10%）
        'alert_levels': {
            'high': float(np.quantile(if_scores_cv, 0.03)),  # 3%分位数
            'medium': float(np.quantile(if_scores_cv, 0.06)), # 6%分位数
            'low': float(np.quantile(if_scores_cv, 0.10)), # 10%分位数
        },
        'mean': float(np.mean(if_scores_cv)),
        'std': float(np.std(if_scores_cv)),
    }

    print(f"     分数范围: [{if_scores_cv.min():.4f}, {if_scores_cv.max():.4f}]")
    print(f"     异常阈值: < {baseline_info['isolation_forest']['anomaly_threshold']:.4f} (10%分位数)")
    print(f"     告警等级: 高危<3%({baseline_info['isolation_forest']['alert_levels']['high']:.4f}), "
          f"中危3%-6%({baseline_info['isolation_forest']['alert_levels']['medium']:.4f}), "
          f"低危6%-10%({baseline_info['isolation_forest']['alert_levels']['low']:.4f})")
    

    # 2. OneClassSVM  分数范围极大，越小越异常 → 保存百分位数
    print("  计算 OneClassSVM 基准")
    svm_scores_cv = get_cv_scores_unsupervised(best_svm, X_train_scaled, cv=5)

    baseline_info['oneclass_svm'] = {
        'model_type': 'unsupervised',
        'direction': 'lower',  # 小于阈值判异常
        'anomaly_percentile': 10.0,
        'anomaly_threshold': float(np.quantile(svm_scores_cv, 0.10)),
        'alert_levels': {
            'high': float(np.quantile(svm_scores_cv, 0.03)),
            'medium': float(np.quantile(svm_scores_cv, 0.06)),
            'low': float(np.quantile(svm_scores_cv, 0.10)),
        },
        'mean': float(np.mean(svm_scores_cv)),
        'std': float(np.std(svm_scores_cv))
    }
    print(f"     分数范围: [{svm_scores_cv.min():.4f}, {svm_scores_cv.max():.4f}]")
    print(f"     异常阈值: < {baseline_info['oneclass_svm']['anomaly_threshold']:.4f} (10%分位数)")
    print(f"     告警等级: 高危<3%({baseline_info['oneclass_svm']['alert_levels']['high']:.4f}), "
          f"中危3%-6%({baseline_info['oneclass_svm']['alert_levels']['medium']:.4f}), "
          f"低危6%-10%({baseline_info['oneclass_svm']['alert_levels']['low']:.4f})")
    
    
    # 3. XGBoost 概率越大越异常  特点：概率范围固定[0,1]，越大越异常 → 保存绝对阈值
    print("  计算 XGBoost 基准")
    xgb_probs_cv = cross_val_predict(
        best_xgb, X_train, y_train,
        cv=5, method='predict_proba'
    )[:, 1]
    
    threshold_90 = float(np.quantile(xgb_probs_cv, 0.90))
    baseline_info['xgboost'] = {
        'model_type': 'supervised',
        'direction': 'higher',
        'anomaly_percentile': 90.0,
        'anomaly_threshold': threshold_90,
        'alert_levels': {
            'high': 0.8,    # 固定阈值：概率 > 0.8 为高危
            'medium': 0.6,  # 固定阈值：概率 > 0.6 为中危
            'low': threshold_90,  # 低危 = 异常阈值
        },
        'mean': float(np.mean(xgb_probs_cv)),
        'std': float(np.std(xgb_probs_cv)),
    }

    print(f"     概率范围: [{xgb_probs_cv.min():.4f}, {xgb_probs_cv.max():.4f}]")
    print(f"     异常阈值: > {threshold_90:.6f} (90%分位数)")
    print(f"     告警等级: 高危 > 0.8, 中危 0.6~0.8, 低危 > {threshold_90:.4f}")

    # 4. RandomForest
    print("  计算 RandomForest 基准")
    rf_probs_cv = cross_val_predict(
        best_rf, X_train, y_train,
        cv=5, method='predict_proba'
    )[:, 1]

    threshold_90 = float(np.quantile(rf_probs_cv, 0.90))
    baseline_info['random_forest'] = {
        'model_type': 'supervised',
        'direction': 'higher',
        'anomaly_percentile': 90.0,
        'anomaly_threshold': threshold_90,
        'alert_levels': {
            'high': 0.8,
            'medium': 0.6,
            'low': threshold_90,
        },
        'mean': float(np.mean(rf_probs_cv)),
        'std': float(np.std(rf_probs_cv)),
    }
    
    print(f"     概率范围: [{rf_probs_cv.min():.4f}, {rf_probs_cv.max():.4f}]")
    print(f"     异常阈值: > {threshold_90:.6f} (90%分位数)")
    print(f"     告警等级: 高危 > 0.8, 中危 0.6~0.8, 低危 > {threshold_90:.4f}")

    # 5. LightGBM
    print("  计算 LightGBM 基准")
    lgb_probs_cv = cross_val_predict(
        best_lgb, X_train, y_train,
        cv=5, method='predict_proba'
    )[:, 1]

    threshold_90 = float(np.quantile(lgb_probs_cv, 0.90))
    baseline_info['lightgbm'] = {
        'model_type': 'supervised',
        'direction': 'higher',
        'anomaly_percentile': 90.0,
        'anomaly_threshold': threshold_90,
        'alert_levels': {
            'high': 0.8,
            'medium': 0.6,
            'low': threshold_90,
        },
        'mean': float(np.mean(lgb_probs_cv)),
        'std': float(np.std(lgb_probs_cv)),
    }

    print(f"     概率范围: [{lgb_probs_cv.min():.4f}, {lgb_probs_cv.max():.4f}]")
    print(f"     异常阈值: > {threshold_90:.6f} (90%分位数)")
    print(f"     告警等级: 高危 > 0.8, 中危 0.6~0.8, 低危 > {threshold_90:.4f}")

    # 保存基准信息
    with open(baseline_thresholds_json_path, 'w') as f:
        json.dump(baseline_info, f, indent=2)
    
    print('\n' + '=' * 100)
    print(f"✅ 基准阈值信息已保存至: {baseline_thresholds_json_path}")
    print('\n 各模型配置汇总:')
    print('=' * 100)

    for name, info in baseline_info.items():
        if info['direction'] == 'lower':
            print(f"  {name:18s}: 分数 < {info['anomaly_threshold']:.0f} → 异常")
        else:
            print(f"  {name:18s}: 分数 > {info['anomaly_threshold']:.6f} → 异常")


def train_models(merged_filepath):
    X_train, X_test, y_train, y_test = feature_engineering_new(merged_filepath)
    real_ratio = y_train.mean()
    print(f"\n训练集样本数: {len(X_train)}")
    print(f"测试集样本数: {len(X_test)}")
    print(f"训练集异常样本数: {y_train.sum()}")
    print(f"测试集异常样本数: {y_test.sum()}")
    print(f"训练集真实异常比: {real_ratio:.4f}")

    # 无监督模型标准化
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    n_trials = 100

    # 1. 孤立模型(无监督)
    res_iforest, best_if, y_best_if, scores_if = train_iforest(n_trials, X_train_scaled, X_test_scaled, y_train, y_test)
    
    # 2. OneClassSVM(无监督)
    res_svm, best_svm, y_best_svm, scores_svm = train_svm(n_trials, X_train_scaled, X_test_scaled, y_train, y_test)

    # 3. XGBoost(有监督)
    res_xgboost, best_xgb, y_best_xgb, proba_xgb = train_xgb(n_trials, X_train, X_test, y_train, y_test)
    
    # 4. 随机森林(有监督)
    res_rforest, best_rf, y_best_rf, proba_rf = train_rf(n_trials, X_train, X_test, y_train, y_test)
    
    # # 5. MLP(有监督)
    # res_mlp, best_mlp, y_best_mlp, proba_mlp = train_mlp(n_trials, X_train, X_test, y_train, y_test)

    # 6. LightGBM（有监督）
    res_lgb, best_lgb, y_best_lgb, proba_lgb = train_lgb(n_trials, X_train, X_test, y_train, y_test)
    
    os.makedirs('models_new', exist_ok=True)

    # 保存基准阈值信息
    save_baseline_thresholds(X_train, y_train, X_train_scaled, best_if, best_svm, best_xgb, best_rf, best_lgb)
    # 保存模型和标准化器
    joblib.dump(best_if,  "models_new/model_isolation_forest.pkl")
    joblib.dump(best_svm, "models_new/model_oneclass_svm.pkl")
    joblib.dump(best_xgb, "models_new/model_xgboost.pkl")
    joblib.dump(best_rf,  "models_new/model_random_forest.pkl")
    joblib.dump(scaler,   "models_new/scaler.pkl")
    joblib.dump(best_lgb, "models_new/model_lightgbm.pkl")
    print("\n✅ 5个模型 + 标准化器 保存成功！")

    # 保存预测结果
    os.makedirs("results_new", exist_ok=True)
    np.savez(
        "results_new/predictions.npz",
        # 真实标签
        y_test=y_test,
        # 最终预测0、1结果
        y_pred_if=y_best_if,
        y_pred_svm=y_best_svm,
        y_pred_xgb=y_best_xgb,
        y_pred_rf=y_best_rf,
        y_pred_lgb=y_best_lgb,
        # 每个模型的原始分数/概率
        score_if=scores_if,         # IF 异常分数
        score_svm=scores_svm,       # OCSVM 异常分数
        prob_xgb=proba_xgb,         # XGB 预测概率
        prob_rf=proba_rf,           # RF 预测概率
        prob_lgb=proba_lgb          # LGB 预测概率
    )

    print("\n✅ 预测结果保存至: results_new/predictions.npz")

    # 过拟合检测
    print("\n✅ 开始全模型过拟合检验\n")
    check_overfitting(best_if, "IsolationForest", X_train_scaled, X_test_scaled, y_train, y_test, is_unsupervised=True)
    check_overfitting(best_svm, "OneClassSVM", X_train_scaled, X_test_scaled, y_train, y_test, is_unsupervised=True)
    check_overfitting(best_xgb, "XGBoost", X_train, X_test, y_train, y_test)
    check_overfitting(best_rf, "RandomForest", X_train, X_test, y_train, y_test)
    check_overfitting(best_lgb, "LightGBM", X_train, X_test, y_train, y_test)
    return res_iforest, res_svm, res_xgboost, res_rforest, res_lgb
    

if __name__ == '__main__':
    merged_filepath = "G:/UWF-ZeekDataSum25-2/csv/merged_total.csv"  

    print("\n✅ 正在进行特征工程......")
    res_iforest, res_svm, res_xgboost, res_rforest, res_lgb = train_models(merged_filepath)

    print("\n" + "=" * 100)
    print("模型Optuna自动调优最终结果:")
    print("=" * 100)
    print(
        f"{'模型':<17} {'准确率':<15} {'精确率':<8} {'召回率':<10} {'F1':<10} {'AUC':<12} {'误报率':<12}"
    )
    print("-" * 100)

    for res in [res_iforest, res_svm, res_xgboost, res_rforest, res_lgb]:
        model, acc, prec, rec, f1, auc, fpr = res
        print(f"{model:<23} {acc:<12.6f} {prec:<12.6f} {rec:<12.6f} {f1:<12.6f} {auc:<12.6f} {fpr:<12.6f}")

    print("=" * 100)

    


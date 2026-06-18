from django.urls import path
from . import views

urlpatterns = [
    path('train/results/', views.experiment_train_results, name='模型训练结果'),
    path('train/feature_importance/', views.experiment_feature_importance, name='有监督模型特征重要性'),
    path('generalization/results/', views.experiment_generalization_results, name='跨数据集泛化分析'),
]
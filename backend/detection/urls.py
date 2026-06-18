from django.urls import path
from . import views

urlpatterns = [
    # path('flow/', views.flow_list),   # 真实流量的历史流量列表
    path('flow/', views.simulated_flow_list, name='模拟流量的历史流量列表'),  
    # 模拟流量统计图表url
    path('flow/statistics/stats/', views.flow_statistics_stats, name='流量统计卡片数据'),
    path('flow/statistics/trend/', views.flow_statistics_trend, name='流量趋势数据'),
    path('flow/statistics/heatmap/', views.flow_statistics_heatmap, name='热力图数据 小时 x 星期'),
    path('flow/statistics/protocol/', views.flow_statistics_protocol, name='流量协议分布'),
    path('flow/statistics/service/', views.flow_statistics_service, name='流量服务分布'),
    path('flow/statistics/src_ip/', views.flow_statistics_src_ip, name='流量Top源IP'),
    path('flow/statistics/port/', views.flow_statistics_port, name='流量Top目的端口'),
    path('flow/statistics/behavior_radar/', views.flow_statistics_behavior_radar, name='流量行为雷达图'),
    path('flow/statistics/confidence/', views.flow_statistics_confidence, name='流量置信度分布'),
    path('flow/statistics/work_hour/', views.flow_statistics_work_hour, name='流量工作时间vs非工作时间'),
    path('flow/statistics/sankey/', views.flow_statistics_sankey, name='流量桑基图数据'),
    path('flow/statistics/anomaly_timeline/', views.flow_statistics_anomaly_timeline, name='流量异常事件时间线'),
]
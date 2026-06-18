from django.urls import path
from . import views

urlpatterns = [
    path('list/stats/', views.threat_alarm_stats, name='告警列表统计'),  
    path('list/list/', views.threat_alarm_list, name='告警列表展示'),
    path('list/export/', views.threat_alarm_export, name='告警列表导出'),
    path('statistics/stats/', views.threat_statistics_stats, name='威胁统计卡片数据'),
    path('statistics/trend/', views.threat_statistics_trend, name='威胁告警趋势数据'),
    path('statistics/heatmap/', views.threat_statistics_heatmap, name='威胁告警热力图数据'),
    path('statistics/risk_ip/', views.threat_statistics_risk_ip, name='威胁统计内网IP风险排行'),
    path('statistics/protocol/', views.threat_statistics_protocol, name='威胁统计协议分布'),
    path('statistics/service/', views.threat_statistics_service, name='威胁统计服务分布'),
    path('statistics/daily/', views.threat_statistics_daily, name='每日告警详细统计数据'),
    path('statistics/export/', views.threat_statistics_export, name='导出Excel详细统计数据'),
    path('statistics/generate_report/', views.threat_statistics_generate_report, name='生成威胁统计分析报告'),
]
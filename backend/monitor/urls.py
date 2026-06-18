from django.urls import path
from . import views

urlpatterns = [
    path('dashboard/', views.dashboard_stats, name='实时仪表盘统计'),   
    # path('realtime/flows/', views.realtime_flow_list), # 实时流量列表
    path('realtime/flows/', views.simulated_realtime_flow_list, name='模拟实时流量列表'), 
    path('realtime/alarms/', views.simulated_realtime_alarm_list, name='模拟实时告警列表') ,
    path('realtime/alarm_leval_distribution/', views.simulated_realtime_alarm_level_distribution, name='模拟流量实时告警等级饼图'),  
    path('realtime/alarm_chart_trend/', views.simulated_realtime_alarm_chart_trend, name='模拟流量实时告警趋势图')  
]
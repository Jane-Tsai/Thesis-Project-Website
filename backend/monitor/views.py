from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from utils.return_format import success_response, error_response
from django.conf import settings
from detection.models import NetworkFlow
from django.utils import timezone
from datetime import timedelta
from collections import defaultdict
import json
import os
from utils.calculation_level import calculation_level

BASE_DIR = settings.BASE_DIR
BASELINE_FILE = os.path.join(BASE_DIR, 'models_new', 'baseline_thresholds_new.json')

with open(BASELINE_FILE, 'r', encoding='utf-8') as f:
    BASELINE = json.load(f)

# 选择实时监控的模型
REALTIME_MODEL = settings.CONSTANTS.get('REALTIME_MODEL', 'rf')
model_file_map = settings.CONSTANTS.get('model_file_map', {})
model_features = settings.CONSTANTS.get('model_features')

MODEL_KEY_MAP = {
    'if': 'isolation_forest',
    'svm': 'oneclass_svm',
    'xgb': 'xgboost',
    'rf': 'random_forest',
    'lgb': 'lightgbm',
}

# monitor仪表盘
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    print("✅ 收到前端请求：仪表盘统计")
    model_name = request.GET.get('model', REALTIME_MODEL)
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    base_queryset = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    
    total = base_queryset.count()
    anomaly_field = f"{model_name}_is_anomaly"
    anomaly = base_queryset.filter(**{anomaly_field: True}).count()

    print(f"模拟流量总数: {total}")
    print(f"异常记录数: {anomaly}")
    print(f"正常记录数: {total - anomaly}")

    data = {
        'total': total,
        'anomaly': anomaly,
        'normal': total - anomaly,
        'using_model': model_name
    }

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def simulated_realtime_flow_list(request):
    print("✅ 收到前端请求：模拟实时流量列表")
    model_name = request.GET.get('model', REALTIME_MODEL)
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now()).order_by('-simulated_at')[:50]
    data = []

    for flow in flows:
        anomaly_field = f'{model_name}_is_anomaly'
        score_field = f'{model_name}_score'
        score = getattr(flow, score_field, 0)
        is_anomaly = getattr(flow, anomaly_field, False)

        local_time = timezone.localtime(flow.simulated_at)
        # 前端展示字段
        data.append({
            'time': local_time.strftime("%Y-%m-%d %H:%M:%S"),
            'src_ip': flow.src_ip,
            'dest_ip': flow.dest_ip,
            'dest_port': flow.dest_port,
            'duration': round(float(flow.duration), 2) if flow.duration else 0,
            "orig_bytes": flow.orig_bytes,
            "resp_bytes": flow.resp_bytes,
            "proto": flow.proto,
            "service": flow.service,
            'is_anomaly': is_anomaly,
            'real_label': flow.real_label,
            'score': round(score, 6),
            'model': model_name
        })

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def simulated_realtime_alarm_list(request):
    """模拟实时流量告警列表"""
    model_name = request.GET.get('model', REALTIME_MODEL)
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    # 获取告警等级阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    anomaly_field = f'{model_name}_is_anomaly'
    score_field = f'{model_name}_score'

    alarms = NetworkFlow.objects.filter(**{anomaly_field: True}, simulated_at__lte=timezone.now()).order_by('-simulated_at')[:50]
    alarm_list = []

    for alarm in alarms:
        score = getattr(alarm, score_field, 0)

        # 计算告警等级
        level = calculation_level(alarm, model_name, direction, alert_levels)

        local_time = timezone.localtime(alarm.simulated_at)

        alarm_list.append({
            'time': local_time.strftime("%Y-%m-%d %H:%M:%S"),
            'src_ip': alarm.src_ip,
            'dest_ip': alarm.dest_ip,
            'dest_port': alarm.dest_port,
            "proto": alarm.proto,
            "service": alarm.service,
            "conn_state": alarm.conn_state,
            'duration': round(float(alarm.duration), 2) if alarm.duration else 0,
            'orig_bytes': alarm.orig_bytes,
            'resp_bytes': alarm.resp_bytes,
            'score': round(score, 6),
            'level': level,
            'model': model_name
        })            
        
    return success_response(data=alarm_list)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def simulated_realtime_alarm_level_distribution(request):
    """模拟流量饼图告警等级数据"""
    model_name = request.GET.get('model', REALTIME_MODEL)
    time_range = request.GET.get('time_range', '24h')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    try:
        if time_range == '1h':
            start_time = timezone.now() - timedelta(hours=1)
        elif time_range == '6h':
            start_time = timezone.now() - timedelta(hours=6)
        elif time_range == '24h':
            start_time = timezone.now() - timedelta(days=1)
        elif time_range == '7d':
            start_time = timezone.now() - timedelta(days=7)
        else:
            start_time = timezone.now() - timedelta(days=1)
        
        anomaly_field = f'{model_name}_is_anomaly'
        score_field = f'{model_name}_score'

        alarms = NetworkFlow.objects.filter(
            **{anomaly_field: True},
            simulated_at__lte=timezone.now(),
            simulated_at__gte=start_time
        ).order_by('simulated_at')
        
        # 获取告警等级阈值
        json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
        alert_levels = BASELINE[json_key]['alert_levels']
        direction = BASELINE[json_key]['direction']

        high, medium, low = 0, 0, 0
        for alarm in alarms:
            score = getattr(alarm, score_field, 0)
            # 无监督模型
            if direction == 'lower':
                if score < alert_levels['high']:  # 分数越小越异常
                    high += 1
                elif score < alert_levels['medium']:
                    medium += 1
                elif score < alert_levels['low']:
                    low += 1
            else:  # 有监督模型
                if score > alert_levels['high']:  # 分数越大越异常
                    high += 1
                elif score > alert_levels['medium']:
                    medium += 1
                elif score > alert_levels['low']:
                    low += 1
        
        data = {
            'high': high,
            'medium': medium,
            'low': low,
            'total': high + medium + low,
            'time_range': time_range
        }

        return success_response(data=data)
    
    except Exception as e:
        print(f"告警级别分布查询失败: {e}")
        return error_response(message=str(e), code=500)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def simulated_realtime_alarm_chart_trend(request):
    """模拟流量告警趋势图数据"""
    model_name = request.GET.get('model', REALTIME_MODEL)
    chart_type = request.GET.get('chart_type', 'hour')

    try:
        anomaly_field = f'{model_name}_is_anomaly'
        score_field = f'{model_name}_score'

        time_labels = []
        high_data = []
        medium_data = []
        low_data = []

        # 获取告警阈值
        json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
        alert_levels = BASELINE[json_key]['alert_levels']
        direction = BASELINE[json_key]['direction']

        # 按小时统计
        if chart_type == 'hour':
            start_time = timezone.now() - timedelta(hours=24)
  
            alarms = NetworkFlow.objects.filter(
                **{anomaly_field: True}, 
                simulated_at__lte=timezone.now(),
                simulated_at__gte=start_time
            ).order_by('simulated_at')

            hourly_stats = defaultdict(lambda: {'high':0, 'medium':0, 'low':0})
            
            for alarm in alarms:
                score = getattr(alarm, score_field, 0)
                local_time = timezone.localtime(alarm.simulated_at)
                hour_key = local_time.strftime('%Y-%m-%d %H:00')
                
                if direction == 'lower':
                    # 无监督模型
                    if score < alert_levels['high']:  # 分数越小越异常
                        hourly_stats[hour_key]['high'] += 1
                    elif score < alert_levels['medium']:
                        hourly_stats[hour_key]['medium'] += 1
                    elif score < alert_levels['low']:
                        hourly_stats[hour_key]['low'] += 1
                else: 
                    # 有监督模型
                    if score > alert_levels['high']:  # 分数越大越异常
                        hourly_stats[hour_key]['high'] += 1
                    elif score > alert_levels['medium']:
                        hourly_stats[hour_key]['medium'] += 1
                    elif score > alert_levels['low']:
                        hourly_stats[hour_key]['low'] += 1

            now = timezone.now()
            for i in range(24):
                time_point = now - timedelta(hours=23-i)
                local_time_point = timezone.localtime(time_point)
                time_label = local_time_point.strftime('%m-%d %H:00')
                time_labels.append(time_label)
                
                stats_key = local_time_point.strftime('%Y-%m-%d %H:00')
                stats = hourly_stats[stats_key]
                high_data.append(stats['high'])
                medium_data.append(stats['medium'])
                low_data.append(stats['low'])

        # 按天统计
        elif chart_type == 'day':
            start_time = timezone.now() - timedelta(days=7)

            alarms = NetworkFlow.objects.filter(
                **{anomaly_field: True}, 
                simulated_at__lte=timezone.now(),
                simulated_at__gte=start_time
            ).order_by('simulated_at')
            
            daily_stats = defaultdict(lambda: {'high': 0, 'medium': 0, 'low': 0})
            
            for alarm in alarms:
                score = getattr(alarm, score_field, 0)
                local_time = timezone.localtime(alarm.simulated_at)
                day_key = local_time.strftime('%Y-%m-%d')
                
                if direction == 'lower':
                    # 无监督模型
                    if score < alert_levels['high']:  # 分数越小越异常
                        daily_stats[day_key]['high'] += 1
                    elif score < alert_levels['medium']:
                        daily_stats[day_key]['medium'] += 1
                    elif score < alert_levels['low']:
                        daily_stats[day_key]['low'] += 1
                else: 
                    # 有监督模型
                    if score > alert_levels['high']:  # 分数越大越异常
                        daily_stats[day_key]['high'] += 1
                    elif score > alert_levels['medium']:
                        daily_stats[day_key]['medium'] += 1
                    elif score > alert_levels['low']:
                        daily_stats[day_key]['low'] += 1
            
            for i in range(7):
                date = (timezone.now() - timedelta(days=6-i))
                local_date = timezone.localtime(date)
                date_label = local_date.strftime('%m-%d')
                time_labels.append(date_label)
                
                stats = daily_stats[local_date.strftime('%Y-%m-%d')]
                high_data.append(stats['high'])
                medium_data.append(stats['medium'])
                low_data.append(stats['low'])
        
        data = {
            'time_labels': time_labels,
            'high_data': high_data,
            'medium_data': medium_data,
            'low_data': low_data
        }
        return success_response(data=data)
        
    except Exception as e:
        print(f"图表数据查询失败: {e}")
        return error_response(message=str(e), code=500)


# # 实时流量监控  前端每2秒请求一次，返回最新50条流量记录
# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def realtime_flow_list(request):
#     print("✅ 收到前端请求：实时流量列表")
#     # 前端传使用模型，默认用1
#     model_name = request.GET.get('model', REALTIME_MODEL)
#     if model_name not in model_file_map:
#         model_name = REALTIME_MODEL
    
#     flows = NetworkFlow.objects.all().order_by('-id')[:50]
#     data = []

#     anomaly_field = f'{model_name}_is_anomaly'
#     score_field = f'{model_name}_score'

#     # 模型惰性预测，数据库没有异常结果则加载
#     for flow in flows:
#         # 未预测，则预测保存
#         if getattr(flow, anomaly_field) is None:
#             is_anomaly, score = predict_flow(flow, model_name)
#             setattr(flow, anomaly_field, is_anomaly)
#             setattr(flow, score_field, score)
#             flow.save()

#         # 编码器反向解析
#         proto = le_proto.inverse_transform([flow.proto_code])[0] if flow.proto_code is not None else "unknown"
#         service = le_service.inverse_transform([flow.service_code])[0] if flow.service_code is not None else "unknown"
#         conn_state = le_conn.inverse_transform([flow.conn_state_code])[0] if flow.conn_state_code is not None else "unknown"

#         local_time = timezone.localtime(flow.created_at)
#         # 前端展示字段
#         data.append({
#             'time': local_time.strftime("%Y-%m-%d %H:%M:%S"),
#             'src_ip': flow.src_ip,
#             'dest_ip': flow.dest_ip,
#             'dest_port': flow.dest_port,
#             'duration': round(float(flow.duration), 2),
#             "orig_bytes": flow.orig_bytes,
#             "resp_bytes": flow.resp_bytes,
#             "orig_pkts": flow.orig_pkts,
#             "resp_pkts": flow.resp_pkts,
#             "proto": proto,
#             "service": service,
#             "conn_state": conn_state,
#             'is_anomaly': getattr(flow, anomaly_field),
#             'score': round(getattr(flow, score_field) or 0, 6),
#             'model': model_name
#         })

#     return success_response(data=data)

# # 当存在异常时，实时告警
# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def realtime_alarm_list(request):
#     model_name = request.GET.get('model', REALTIME_MODEL)
#     if model_name not in model_file_map:
#         model_name = REALTIME_MODEL

#     anomaly_field = f'{model_name}_is_anomaly'
#     alarms = NetworkFlow.objects.filter(**{anomaly_field: True}).order_by('-id')[:30]
    
#     data = []
#     for a in alarms:
#         # 编码器反向解析
#         proto = le_proto.inverse_transform([a.proto_code])[0] if a.proto_code is not None else "unknown"
#         service = le_service.inverse_transform([a.service_code])[0] if a.service_code is not None else "unknown"

#         score = getattr(a, f'{model_name}_score', 0)
#         local_time = timezone.localtime(a.created_at)
#         data.append({
#             'time': local_time.strftime("%Y-%m-%d %H:%M:%S"),
#             'src_ip': a.src_ip,
#             'dest_ip': a.dest_ip,
#             'dest_port': a.dest_port,
#             "proto": proto,
#             "service": service,
#             'duration': round(float(a.duration), 2),
#             'is_anomaly': True,
#             'score': round(score or 0, 4),
#             'model': model_name
#         })            
    
#     return success_response(data=data)


# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def realtime_alarm_level_distribution(request):
#     """饼图告警等级数据"""
#     model_name = request.GET.get('model', REALTIME_MODEL)
#     time_range = request.GET.get('time_range', '24h')
    
#     if model_name not in model_file_map:
#         model_name = REALTIME_MODEL
    
#     try:
#         # 确定时间范围
#         if time_range == '1h':
#             start_time = timezone.now() - timedelta(hours=1)
#         elif time_range == '6h':
#             start_time = timezone.now() - timedelta(hours=6)
#         elif time_range == '24h':
#             start_time = timezone.now() - timedelta(days=1)
#         elif time_range == '7d':
#             start_time = timezone.now() - timedelta(days=7)
#         else:
#             start_time = timezone.now() - timedelta(days=1)
        
#         # 获取异常记录
#         anomaly_field = f'{model_name}_is_anomaly'
#         score_field = f'{model_name}_score'
        
#         alarms = NetworkFlow.objects.filter(
#             **{anomaly_field: True},
#             created_at__gte=start_time
#         ).order_by('created_at')
        
#         high, medium, low = 0, 0, 0
#         for alarm in alarms:
#             score = getattr(alarm, score_field, 0)
            
#             if score >= 0.8:
#                 high += 1
#             elif score >= 0.5:
#                 medium += 1
#             else:
#                 low += 1

#         data = {
#             'high': high,
#             'medium': medium,
#             'low': low,
#             'total': high + medium + low,
#             'time_range': time_range
#         }

#         return success_response(data=data)
    
#     except Exception as e:
#         print(f"告警级别分布查询失败: {e}")
#         return error_response(message=str(e), code=500)

# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def realtime_alarm_chart_trend(request):
#     """告警趋势图数据"""
#     model_name = request.GET.get('model', REALTIME_MODEL)
#     chart_type = request.GET.get('chart_type', 'hour')

#     try:
#         anomaly_field = f'{model_name}_is_anomaly'
#         score_field = f'{model_name}_score'

#         time_labels = []
#         high_data = []
#         medium_data = []
#         low_data = []

#         if chart_type == 'hour':
#             """按小时"""
#             start_time = timezone.now() - timedelta(hours=24)
#             alarms = NetworkFlow.objects.filter(
#                 **{anomaly_field: True}, created_at__gte=start_time
#             ).order_by('created_at')

#             hourly_stats = defaultdict(lambda: {'high':0, 'medium':0, 'low':0})
            
#             for alarm in alarms:
#                 score = getattr(alarm, score_field, 0)
#                 hour_key = alarm.created_at.strftime('%Y-%m-%d %H:00')
                
#                 if score >= 0.8:
#                     hourly_stats[hour_key]['high'] += 1
#                 elif score >= 0.5:
#                     hourly_stats[hour_key]['medium'] += 1
#                 else:
#                     hourly_stats[hour_key]['low'] += 1

#             # 生成最近24h的时间标签
#             now = timezone.now()
#             for i in range(24):
#                 time_point = now - timedelta(hours=23-i)
#                 time_label = time_point.strftime('%m-%d %H:00')
#                 time_labels.append(time_label)
                
#                 stats = hourly_stats[time_point.strftime('%Y-%m-%d %H:00')]
#                 high_data.append(stats['high'])
#                 medium_data.append(stats['medium'])
#                 low_data.append(stats['low'])

#         elif chart_type == 'day':
#             # 按最近7天 
#             start_time = timezone.now() - timedelta(days=7)
            
#             alarms = NetworkFlow.objects.filter(
#                 **{anomaly_field: True}, created_at__gte=start_time
#             ).order_by('created_at')
            
#             daily_stats = defaultdict(lambda: {'high': 0, 'medium': 0, 'low': 0})
            
#             for alarm in alarms:
#                 score = getattr(alarm, score_field, 0)
#                 day_key = alarm.created_at.strftime('%Y-%m-%d')
                
#                 if score >= 0.8:
#                     daily_stats[day_key]['high'] += 1
#                 elif score >= 0.5:
#                     daily_stats[day_key]['medium'] += 1
#                 else:
#                     daily_stats[day_key]['low'] += 1
            
#             # 生成最近7天的日期标签
#             for i in range(7):
#                 date = (timezone.now() - timedelta(days=6-i))
#                 date_label = date.strftime('%m-%d')
#                 time_labels.append(date_label)
                
#                 stats = daily_stats[date.strftime('%Y-%m-%d')]
#                 high_data.append(stats['high'])
#                 medium_data.append(stats['medium'])
#                 low_data.append(stats['low'])
        
#         data = {
#             'time_labels': time_labels,
#             'high_data': high_data,
#             'medium_data': medium_data,
#             'low_data': low_data
#         }
#         return success_response(data=data)
        
#     except Exception as e:
#         print(f"图表数据查询失败: {e}")
#         return error_response(message=str(e), code=500)


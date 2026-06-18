from detection.models import NetworkFlow
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from utils.return_format import success_response, error_response
from utils.decode_field import decode_field
from utils.get_time_delta import get_time_delta
from utils.calculation_level import calculation_level
from django.conf import settings
from django.utils import timezone
from django.db.models import Count, Sum
from datetime import timedelta
from collections import defaultdict
import numpy as np
import os
import json

BASE_DIR = settings.BASE_DIR
MODEL_DIR = os.path.join(BASE_DIR, 'models_new')
# MODEL_DIR = os.path.join(BASE_DIR, 'models')
# ENCODER_DIR = os.path.join(MODEL_DIR, 'labelEncoder')
REALTIME_MODEL = settings.CONSTANTS.get('REALTIME_MODEL', 'rf')
model_file_map = settings.CONSTANTS.get('model_file_map', {})
BASELINE_FILE = os.path.join(BASE_DIR, 'models_new', 'baseline_thresholds_new.json')

with open(BASELINE_FILE, 'r', encoding='utf-8') as f:
    BASELINE = json.load(f)

MODEL_KEY_MAP = {
    'if': 'isolation_forest',
    'svm': 'oneclass_svm',
    'xgb': 'xgboost',
    'rf': 'random_forest',
    'lgb': 'lightgbm',
}

MODEL_DISPLAY_NAMES = {
    'if': '孤立森林',
    'svm': 'One-Class SVM',
    'xgb': 'XGBoost',
    'rf': '随机森林',
    'lgb': 'LightGBM'
}

# 加载训练好的编码器
# le_proto = joblib.load(os.path.join(ENCODER_DIR, "le_proto.pkl"))
# le_service = joblib.load(os.path.join(ENCODER_DIR, "le_service.pkl"))
# le_conn = joblib.load(os.path.join(ENCODER_DIR, "le_conn_state.pkl"))



# 历史流量列表
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def simulated_flow_list(request):
    model_name = request.query_params.get('model', REALTIME_MODEL)
    page = int(request.query_params.get('page', 1))
    page_size = int(request.query_params.get('page_size', 10))
    ordering = request.query_params.get('ordering', '-simulated_at') 
    
    # 筛选条件
    start_time = request.query_params.get('start_time', None)
    end_time = request.query_params.get('end_time', None)
    src_ip = request.query_params.get('src_ip', None)
    dest_ip = request.query_params.get('dest_ip', None)
    is_anomaly = request.query_params.get('is_anomaly', None)
    
    print(f"=== 请求参数 ===")
    print(f"模型参数: {model_name}")
    print(f"请求页码: {page}")
    print(f"请求每页数量: {page_size}")
    print(f"排序字段: {ordering}")
    print(f"筛选条件: start_time={start_time}, end_time={end_time}, src_ip={src_ip}, dest_ip={dest_ip}, is_anomaly={is_anomaly}")

    allowed_order_fields = [
        'simulated_at', '-simulated_at', 
        'src_ip', '-src_ip', 'dest_ip', '-dest_ip',
        'orig_bytes', '-orig_bytes', 'resp_bytes', '-resp_bytes',
        'duration', '-duration', 'score', '-score'
    ]
    if ordering not in allowed_order_fields:
        ordering = '-simulated_at'

    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    try:
        flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
        
        # 时间范围筛选
        if start_time:
            try:
                start_dt = timezone.datetime.fromisoformat(start_time)
                flows = flows.filter(simulated_at__gte=start_dt)
            except ValueError:
                pass
        
        if end_time:
            try:
                end_dt = timezone.datetime.fromisoformat(end_time)
                flows = flows.filter(simulated_at__lte=end_dt)
            except ValueError:
                pass
        
        # IP 筛选
        if src_ip:
            flows = flows.filter(src_ip__icontains=src_ip)
        if dest_ip:
            flows = flows.filter(dest_ip__icontains=dest_ip)
        
        # 异常状态筛选
        if is_anomaly is not None:
            anomaly_field = f'{model_name}_is_anomaly'
            flows = flows.filter(**{anomaly_field: is_anomaly.lower() == 'true'})

        # 排序
        if ordering in ['score', '-score']:
            score_field = f'{model_name}_score'
            if ordering.startswith('-'):
                flows = flows.order_by(f'-{score_field}')
            else:
                flows = flows.order_by(score_field)
        else:    
            flows = flows.order_by(ordering)
        
        total_count = flows.count()

        # 分页
        start = (page - 1) * page_size
        end = start + page_size
        flows_page = flows[start:end]

        anomaly_field = f'{model_name}_is_anomaly'
        score_field = f'{model_name}_score'

        data = []
        for flow in flows_page:
            # 获取预测结果
            is_anomaly = getattr(flow, anomaly_field, False)
            score = getattr(flow, score_field, 0)
            
            local_time = timezone.localtime(flow.simulated_at) if flow.simulated_at else None
            time_str = local_time.strftime("%Y-%m-%d %H:%M:%S") if local_time else None

            data.append({
                'id': flow.id,
                'time': time_str,  
                'src_ip': flow.src_ip,
                'dest_ip': flow.dest_ip,
                'dest_port': flow.dest_port,
                'proto': flow.proto,
                'service': flow.service,
                'conn_state': flow.conn_state,
                'duration': round(float(flow.duration), 2) if flow.duration else 0,
                'orig_bytes': flow.orig_bytes or 0,
                'resp_bytes': flow.resp_bytes or 0,
                'orig_pkts': flow.orig_pkts or 0,
                'resp_pkts': flow.resp_pkts or 0,
                'is_anomaly': is_anomaly or False,
                'real_label': flow.real_label,  
                'score': round(score or 0, 6),
                'model': model_name,
            })
        
        result = {
            'data': data,
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_count + page_size - 1) // page_size
        }
        return success_response(data=result)
        
    except Exception as e:
        return error_response(message=str(e), code=500)


# 模拟流量统计图表API
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_stats(request):
    """流量统计卡片数据"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '1h')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))

    anomaly_field = f'{model_name}_is_anomaly'
    total = flows.count()
    anomaly = flows.filter(**{anomaly_field: True}).count()
    
    # 计算峰值时段
    hour_stats = defaultdict(int)
    for flow in flows:
        hour = flow.simulated_at.hour
        hour_stats[hour] += 1
    
    peak_hour = max(hour_stats.items(), key=lambda x: x[1])[0] if hour_stats else None
    peak_hour_str = f'{peak_hour}:00-{peak_hour+1}:00' if peak_hour is not None else None
    
    return success_response(data={
        'total': total,
        'normal': total - anomaly,
        'anomaly': anomaly,
        'peak_hour': peak_hour_str
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_trend(request):
    """流量趋势数据"""
    model_name = request.GET.get('model', 'rf')
    trend_type = request.GET.get('trend_type', 'hour')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    anomaly_field = f'{model_name}_is_anomaly'
    
    time_labels = []
    total_data = []
    normal_data = []
    anomaly_data = []
    
    if trend_type == 'hour':
        # 查询近24小时
        time_delta = timedelta(hours=24)
        flows = NetworkFlow.objects.filter(
            simulated_at__lte=timezone.now(),
            simulated_at__gte=timezone.now() - time_delta
        )

        stats = defaultdict(lambda: {'total': 0, 'anomaly': 0})
        for flow in flows:
            local_time = timezone.localtime(flow.simulated_at)
            hour_key = local_time.strftime('%Y-%m-%d %H:00')
            stats[hour_key]['total'] += 1
            if getattr(flow, anomaly_field):
                stats[hour_key]['anomaly'] += 1
        
        now = timezone.now()
        for i in range(24):
            time_point = now - timedelta(hours=23-i)
            local_time_point = timezone.localtime(time_point)
            key = local_time_point.strftime('%Y-%m-%d %H:00')
            time_labels.append(local_time_point.strftime('%m-%d %H:00'))
            s = stats.get(key, {'total': 0, 'anomaly': 0})
            total_data.append(s['total'])
            anomaly_data.append(s['anomaly'])
            normal_data.append(s['total'] - s['anomaly'])
    else:
        # 按15天
        days=15
        time_delta = timedelta(days=days)
        flows = NetworkFlow.objects.filter(
            simulated_at__lte=timezone.now(),
            simulated_at__gte=timezone.now() - time_delta
        )
        
        stats = defaultdict(lambda: {'total': 0, 'anomaly': 0})
        for flow in flows:
            local_time = timezone.localtime(flow.simulated_at)
            day_key = local_time.strftime('%Y-%m-%d')
            stats[day_key]['total'] += 1
            if getattr(flow, anomaly_field):
                stats[day_key]['anomaly'] += 1
        
        now = timezone.now()
        for i in range(days):
            date = now - timedelta(days=days-1-i)
            local_date = timezone.localtime(date)
            key = local_date.strftime('%Y-%m-%d')
            time_labels.append(local_date.strftime('%m-%d'))
            s = stats.get(key, {'total': 0, 'anomaly': 0})
            total_data.append(s['total'])
            anomaly_data.append(s['anomaly'])
            normal_data.append(s['total'] - s['anomaly'])
    
    return success_response(data={
        'time_labels': time_labels,
        'total_data': total_data,
        'normal_data': normal_data,
        'anomaly_data': anomaly_data
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_heatmap(request):
    """热力图数据 - 小时 x 星期"""
    time_range = request.GET.get('time_range', '1h')
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    # 统计每个 (星期几, 小时) 的流量
    heatmap_dict = defaultdict(int)
    max_value = 0
    
    for flow in flows:
        local_time = timezone.localtime(flow.simulated_at)
        py_weekday = local_time.weekday()  # 0=周日 6=周一
        weekday_map = {0: 6, 1: 5, 2: 4, 3: 3, 4: 2, 5: 1, 6: 0}
        weekday = weekday_map[py_weekday]

        hour = local_time.hour
        key = f"{weekday},{hour}"
        heatmap_dict[key] += 1
        if heatmap_dict[key] > max_value:
            max_value = heatmap_dict[key]
    
    heatmap_data = []
    for key, value in heatmap_dict.items():
        weekday, hour = key.split(',')
        heatmap_data.append([int(hour), int(weekday), value])
    
    return success_response(data={
        'heatmap_data': heatmap_data,
        'max_value': max_value
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_protocol(request):
    """流量协议分布"""
    time_range = request.GET.get('time_range', '1h')
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    proto_stats = defaultdict(int)
    for flow in flows:
        proto = flow.proto or 'unknown'
        proto = proto.lower()
        proto_stats[proto] += 1
    
    data = [{'name': k, 'value': v} for k, v in proto_stats.items()]
    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_service(request):
    """流量服务分布"""
    time_range = request.GET.get('time_range', '1h')
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    service_stats = defaultdict(int)
    for flow in flows:
        service = flow.service or 'unknown'
        service = service.lower()
        service_stats[service] += 1
    
    sorted_stats = sorted(service_stats.items(), key=lambda x: x[1], reverse=True)
    # 取前5
    top5 = sorted_stats[:5]
    data = [{'name': k, 'value': v} for k, v in top5]
    other_count = sum(v for _, v in sorted_stats[5:])
    if other_count > 0:
        data.append({'name': '其他', 'value': other_count})

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_src_ip(request):
    """流量Top源IP"""
    time_range = request.GET.get('time_range', '1h')
    limit = int(request.GET.get('limit', 10))
    anomaly_only = request.GET.get('anomaly_only', 'false').lower() == 'true'
    model_name = request.GET.get('model', 'rf')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    if anomaly_only:
        anomaly_field = f'{model_name}_is_anomaly'
        flows = flows.filter(**{anomaly_field: True})
    
    ip_stats = flows.values('src_ip').annotate(count=Count('id')).order_by('-count')[:limit]
    return success_response(data=list(ip_stats))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_port(request):
    """流量Top目的端口"""
    time_range = request.GET.get('time_range', '1h')
    limit = int(request.GET.get('limit', 10))
    anomaly_only = request.GET.get('anomaly_only', 'false').lower() == 'true'
    model_name = request.GET.get('model', 'rf')

    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    if anomaly_only:
        anomaly_field = f'{model_name}_is_anomaly'
        flows = flows.filter(**{anomaly_field: True})
    
    port_stats = flows.values('dest_port').annotate(count=Count('id')).order_by('-count')[:limit]
    return success_response(data=list(port_stats))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_behavior_radar(request):
    """流量行为雷达图 - 单个IP的多维度行为分析"""
    src_ip = request.GET.get('src_ip')
    time_range = request.GET.get('time_range', '1h')
    
    if not src_ip:
        return error_response(message='请提供源IP', code=400)
    
    time_delta = get_time_delta(time_range)
    hours = time_delta.total_seconds() / 3600

    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        src_ip=src_ip
    )

    current_flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)
    
    # 历史基线（过去30天）
    baseline_flows = flows.filter(
        simulated_at__gte=timezone.now() - timedelta(days=30),
        simulated_at__lt=timezone.now() - time_delta
    )
    
    def calculate_behavior_scores(queryset):
        count = queryset.count()
        if count == 0:
            return [0, 0, 0, 0, 0, 0]
        
        # 连接频率 (归一化到100)
        conn_freq = min(100, count * 100 / max(hours * 100, 1))
        
        # 数据上传量 MB
        upload_total = queryset.aggregate(total=Sum('orig_bytes'))['total'] or 0
        upload_score = min(100, upload_total / 1000000 * 100)  # 以1MB为基准
        
        # 数据下载量
        download_total = queryset.aggregate(total=Sum('resp_bytes'))['total'] or 0
        download_score = min(100, download_total / 1000000 * 100)
        
        # 访问目标数（去重目的IP）
        target_count = queryset.values('dest_ip').distinct().count()
        target_score = min(100, target_count * 10)
        
        # 非工作时间活动
        non_work = queryset.filter(is_work_hour=0).count()
        non_work_score = min(100, non_work * 100 / max(queryset.count(), 1))
        
        # 敏感端口访问
        sensitive_ports = [
            21, 22, 23, 25, 53,  # FTP, SSH, Telnet, SMTP, DNS
            135, 139, 445,        # RPC, NetBIOS, SMB
            1433, 1434, 3306,     # SQL Server, MySQL
            3389, 5432, 6379,     # RDP, PostgreSQL, Redis
            27017, 27018          # MongoDB
        ]
        sensitive_count = queryset.filter(dest_port__in=sensitive_ports).count()
        sensitive_score = min(100, sensitive_count * 20)
        
        return [round(v, 1) for v in [conn_freq, upload_score, download_score, target_score, non_work_score, sensitive_score]]
    
    current_scores = calculate_behavior_scores(current_flows)
    baseline_scores = calculate_behavior_scores(baseline_flows)
    
    data = {
        'current': current_scores,
        'baseline': baseline_scores
    }

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_confidence(request):
    """流量置信度分布"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '1h')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    score_field = f'{model_name}_score'
    
    # 搜集所有分数
    scores = []
    for flow in flows:
        score = getattr(flow, score_field)
        if score is not None:
            scores.append(float(score))
    
    if not scores:
        return success_response(data={'bins': [0]*10, 'model_type': 'empty'})
    
    # [0, 1]分10个区间
    bins = [0] * 10

    if model_name in ['if', 'svm']:
        # 无监督模型：使用分位数分箱
        percentiles = [i * 10 for i in range(11)]
        boundaries = [np.percentile(scores, p) for p in percentiles]
        
        for score in scores:
            binned = False
            for i in range(10):
                if boundaries[i] <= score <= boundaries[i+1]:
                    bins[i] += 1
                    binned = True
                    break
            if not binned:
                bins[9] += 1
        
        model_type = 'unsupervised'
    else:
        # 有监督模型：直接按概率分箱
        for score in scores:
            idx = min(9, int(score * 10))
            bins[idx] += 1
        
        model_type = 'supervised'
    
    data = {
        'bins': bins,
        'model_type': model_type,
        'total': len(scores)
    }
    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_work_hour(request):
    """流量工作时间vs非工作时间"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '1h')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    
    anomaly_field = f'{model_name}_is_anomaly'
    
    work_total = 0
    work_anomaly = 0
    non_work_total = 0
    non_work_anomaly = 0
    
    for flow in flows:
        is_anomaly = getattr(flow, anomaly_field) or False
        if flow.is_work_hour == 1:
            work_total += 1
            if is_anomaly:
                work_anomaly += 1
        else:
            non_work_total += 1
            if is_anomaly:
                non_work_anomaly += 1
    
    data={
        'work_hours': {
            'total': work_total,
            'normal': work_total - work_anomaly,
            'anomaly': work_anomaly
        },
        'non_work_hours': {
            'total': non_work_total,
            'normal': non_work_total - non_work_anomaly,
            'anomaly': non_work_anomaly
        }
    }

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_sankey(request):
    """流量桑基图数据"""
    time_range = request.GET.get('time_range', '1h')
    limit = int(request.GET.get('limit', 10))
    
    try:
        flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now())
        flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
        
        total_count = flows.count()
        if total_count == 0:
            return success_response(data={'nodes': [], 'links': [], 'total': 0})
        
        # 获取 Top 源IP
        top_ips_query = flows.values('src_ip').annotate(count=Count('id')).order_by('-count')[:limit]
        top_ips = [item['src_ip'] for item in top_ips_query]
        
        if not top_ips:
            return success_response(data={'nodes': [], 'links': [], 'total': total_count})
        
        nodes_set = set()
        links = []
        
        for src_ip in top_ips:
            src_node = src_ip
            nodes_set.add(src_node)
            
            # 只获取top5的协议
            proto_stats = flows.filter(src_ip=src_ip).values('proto').annotate(count=Count('id')).order_by('-count')[:5]
            
            for stat in proto_stats:
                proto = stat['proto'] or 'unknown'
                count = stat['count']
                proto_node = proto.upper()
                nodes_set.add(proto_node)
                links.append({
                    'source': src_node,
                    'target': proto_node,
                    'value': count
                })
        
        nodes = [{'name': n} for n in nodes_set]
        
        data = {
            'nodes': nodes,
            'links': links,
            'total': total_count
        }
        return success_response(data=data)
        
    except Exception as e:
        return success_response(data={'nodes': [], 'links': [], 'total': 0})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def flow_statistics_anomaly_timeline(request):
    """流量异常事件时间线"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '1h')
    limit = int(request.GET.get('limit', 20))
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    # 获取告警等级阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    anomaly_field = f'{model_name}_is_anomaly'
    score_field = f'{model_name}_score'
    
    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now(), **{anomaly_field: True})
    flows = flows.filter(simulated_at__gte=timezone.now() - get_time_delta(time_range))
    flows = flows.order_by('-simulated_at')[:limit]
    
    events = []
    for flow in flows:
        score = getattr(flow, score_field) or 0
        severity = calculation_level(flow, model_name, direction, alert_levels)
        severity_text = '高危' if severity == 'high' else '中危' if severity == 'medium' else '低危'
        
        local_time = timezone.localtime(flow.simulated_at)

        events.append({
            'id': flow.id,
            'title': f"{flow.src_ip} → {flow.dest_ip}:{flow.dest_port}",
            'time': local_time.strftime('%m-%d %H:%M'),
            'content': f"{flow.proto}/{flow.service} | 分数:{score:.4f}",
            'severity': severity,
            'severity_text': severity_text,
            'src_ip': flow.src_ip,
            'dest_ip': flow.dest_ip
        })
    
    return success_response(data=events)


# # 针对真实流量的历史流量列表，分页
# @api_view(['GET'])
# @permission_classes([IsAuthenticated])
# def flow_list(request):
#     model_name = request.query_params.get('model', None)
#     page = int(request.query_params.get('page', 1))
#     page_size = int(request.query_params.get('page_size', 10))
#     ordering = request.query_params.get('ordering', '-created_at')

#     print(f"=== 请求参数 ===")
#     print(f"模型参数: {model_name}")
#     print(f"请求页码: {page}")
#     print(f"请求每页数量: {page_size}")
#     print(f"排序字段: {ordering}")

#     if model_name not in model_file_map:
#         model_name = REALTIME_MODEL

#     try:
#         flows = NetworkFlow.objects.all().order_by(ordering)
#         print(f"查询所有数据: {flows.count()} 条") 

#         # 分页
#         start = (page - 1) * page_size
#         end = start + page_size
#         flows_page = flows[start:end]

#         anomaly_field = f'{model_name}_is_anomaly'
#         score_field = f'{model_name}_score'

#         data = []
#         for flow in flows_page:
#             # 如果还没有预测，进行预测
#             if getattr(flow, anomaly_field) is None:
#                 is_anomaly, score = predict_flow(flow, model_name)
#                 setattr(flow, anomaly_field, is_anomaly)
#                 setattr(flow, score_field, score)
#                 flow.save()

#             # 编码器反向解析
#             proto = le_proto.inverse_transform([flow.proto_code])[0] if flow.proto_code is not None else "unknown"
#             service = le_service.inverse_transform([flow.service_code])[0] if flow.service_code is not None else "unknown"
#             conn_state = le_conn.inverse_transform([flow.conn_state_code])[0] if flow.conn_state_code is not None else "unknown"

#             data.append({
#                 'id': flow.id,
#                 'created_at': flow.created_at.strftime("%Y-%m-%d %H:%M:%S"),
#                 'src_ip': flow.src_ip,
#                 'dest_ip': flow.dest_ip,
#                 'dest_port': flow.dest_port,
#                 'proto': proto,
#                 'service': service,
#                 "conn_state": conn_state,
#                 'duration': round(float(flow.duration), 2),
#                 'orig_bytes': flow.orig_bytes,
#                 'resp_bytes': flow.resp_bytes,
#                 'orig_pkts': flow.orig_pkts,
#                 'resp_pkts': flow.resp_pkts,
#                 'is_anomaly': getattr(flow, anomaly_field),
#                 'score': round(getattr(flow, score_field) or 0, 6),
#                 'model': model_name,
#             })
#         data = {
#             'data': data,
#             'count': flows.count(),
#             'page': page,
#             'page_size': page_size,
#             'total_pages': (flows.count() + page_size - 1) // page_size
#         }
#         return success_response(data=data)
#     except Exception as e:
#         print(f"流量列表查询失败: {e}")
#         return error_response(message=str(e), code=500)
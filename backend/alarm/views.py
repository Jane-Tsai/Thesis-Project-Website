from detection.models import NetworkFlow
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from utils.return_format import success_response, error_response
from utils.decode_field import decode_field
from utils.get_time_delta import get_time_delta
from utils.calculation_level_sum import calculation_level_sum
from utils.calculation_level import calculation_level
from django.conf import settings
from django.utils import timezone
from django.db.models import Count
from django.utils.dateparse import parse_datetime
from datetime import timedelta
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from collections import defaultdict
import os
import json
from urllib.parse import quote
from datetime import datetime


BASE_DIR = settings.BASE_DIR
MODEL_DIR = os.path.join(BASE_DIR, 'models_new')
REALTIME_MODEL = settings.CONSTANTS.get('REALTIME_MODEL', 'rf')
model_file_map = settings.CONSTANTS.get('model_file_map', {})
model_name_map = settings.CONSTANTS.get('model_name_map', {})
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


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_alarm_stats(request):
    """告警统计"""
    model_name = request.GET.get('model', 'rf')

    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    flows = NetworkFlow.objects.filter(simulated_at__lte=timezone.now(), **{f"{model_name}_is_anomaly": True})

    # 日历选择器
    flows = apply_time_filter(flows, request)
    # 其他筛选
    flows = apply_alarm_filters(flows, request, model_name, alert_levels, direction)

    total = flows.count()

    high, medium, low = calculation_level_sum(model_name, flows) 

    data={
        'total': total,
        'high': high,
        'medium': medium,
        'low': low
    }

    return success_response(data=data)

def apply_time_filter(queryset, request):
    """支持日历应用时间筛选"""
    start_time = request.GET.get('start_time')
    end_time = request.GET.get('end_time')

    if start_time and end_time:
        try:
            start_ts = int(start_time) / 1000
            end_ts = int(end_time) / 1000
            
            start_dt = datetime.fromtimestamp(start_ts)
            end_dt = datetime.fromtimestamp(end_ts)
            # 转换为带时区的时间
            start_dt = timezone.make_aware(start_dt)
            end_dt = timezone.make_aware(end_dt)

            filtered = queryset.filter(simulated_at__gte=start_dt, simulated_at__lte=end_dt)
           
            return filtered
        except Exception as e:
            pass
    
    return queryset


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_alarm_list(request):
    """告警列表"""
    model_name = request.GET.get('model', 'rf')
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    level_direction  = BASELINE[json_key]['direction']

    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )

    # 日历时间范围筛选
    flows = apply_time_filter(flows, request)
    # 其他筛选条件
    flows = apply_alarm_filters(flows, request, model_name, alert_levels, level_direction )
    
    ordering = request.GET.get('ordering', '-simulated_at')

    if 'score' in ordering:
        sort_dir = '-' if ordering.startswith('-') else ''
        ordering = f'{sort_dir}{model_name}_score'
    flows = flows.order_by(ordering)

    # 分页
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size
    
    total = flows.count()
    flows_page = flows[start:end]
    
    data = []
    for flow in flows_page:
        score = getattr(flow, f'{model_name}_score', 0) or 0
        severity = calculation_level(flow, model_name, level_direction , alert_levels)

        data.append({
            'id': flow.id,
            'time': timezone.localtime(flow.simulated_at).strftime('%Y-%m-%d %H:%M:%S'),
            'src_ip': flow.src_ip,
            'dest_ip': flow.dest_ip,
            'dest_port': flow.dest_port,
            'proto': flow.proto,
            'service': flow.service,
            'duration': round(float(flow.duration), 2) if flow.duration else 0,
            'orig_bytes': flow.orig_bytes,
            'resp_bytes': flow.resp_bytes,
            'orig_pkts': flow.orig_pkts,
            'resp_pkts': flow.resp_pkts,
            'score': round(score, 6),
            'severity': severity,
            'is_anomaly': getattr(flow, f'{model_name}_is_anomaly', False),
            'real_label': flow.real_label,
            'model': model_name
        })
    
    data = {
        'data': data,
        'count': total,
        'page': page,
        'page_size': page_size
    }

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_alarm_export(request):
    """导出告警数据 - 保存到服务器，返回下载 URL"""
    model_name = request.GET.get('model', 'rf')
    
    # 获取告警数据
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    flows = apply_alarm_filters(flows, request, model_name, alert_levels, direction)
    flows = flows.order_by('-simulated_at')
    
    count = flows.count()
    
    if count == 0:
        return success_response(data={
            'filename': '',
            'count': 0,
            'url': '',
            'file_size_mb': 0
        })
    
    # 创建工作簿
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = '告警数据'
    
    # 表头
    headers = [
        '告警ID', '告警时间', '源IP', '目的IP', '目的端口', 
        '协议', '服务', '连接状态', '时长(秒)',
        '上传字节', '下载字节', '上传包数', '下载包数',
        '异常分数', '危险等级', '检测模型', '真实标签', '预测结果'
    ]
    
    # 表头样式
    header_font = Font(bold=True, color='FFFFFF', size=11)
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center')
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border
    
    for row, flow in enumerate(flows, 2):
        score = getattr(flow, f'{model_name}_score', 0) or 0
        is_anomaly = getattr(flow, f'{model_name}_is_anomaly', False)
        
        severity = '高危' if score >= 0.8 else '中危' if score >= 0.5 else '低危'
        real_label_text = '攻击' if flow.real_label == 1 else '正常' if flow.real_label == 0 else '未知'
        
        if flow.real_label is None:
            result = '无标签'
        elif is_anomaly == flow.real_label:
            result = '正确'
        else:
            result = '误报' if is_anomaly else '漏报'
        
        local_time = timezone.localtime(flow.simulated_at) if flow.simulated_at else None
        time_str = local_time.strftime('%Y-%m-%d %H:%M:%S') if local_time else ''
        
        row_data = [
            flow.id, time_str, flow.src_ip, flow.dest_ip, flow.dest_port,
            flow.proto,
            flow.service,
            flow.conn_state,
            round(float(flow.duration), 2) if flow.duration else 0,
            int(flow.orig_bytes) if flow.orig_bytes else 0,
            int(flow.resp_bytes) if flow.resp_bytes else 0,
            int(flow.orig_pkts) if flow.orig_pkts else 0,
            int(flow.resp_pkts) if flow.resp_pkts else 0,
            round(score, 6), severity,
            model_name_map.get(model_name, model_name),
            real_label_text, result
        ]
        
        for col, value in enumerate(row_data, 1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border
    
    # 调整列宽
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 15
    
    # 保存到服务器
    export_dir = os.path.join(settings.MEDIA_ROOT, 'exports', 'alarm')
    os.makedirs(export_dir, exist_ok=True)
    
    # 生成文件名
    local_now = timezone.localtime(timezone.now())
    timestamp = local_now.strftime('%Y%m%d_%H%M%S')
    filename = f'告警列表数据_{timestamp}.xlsx'
    filepath = os.path.join(export_dir, filename)
    # 保存文件
    wb.save(filepath)
    
    # 计算文件大小
    file_size = os.path.getsize(filepath)
    file_size_mb = round(file_size / (1024 * 1024), 2)
    
    # 生成下载 URL
    base_url = request.build_absolute_uri(f'{settings.MEDIA_URL}exports/alarm/')
    url = base_url + quote(filename)

    data = {
        'filename': filename,
        'count': count,
        'url': url,
        'file_size_mb': file_size_mb
    }

    return success_response(data=data)


def apply_alarm_filters(queryset, request, model_name, alert_levels, direction):
    """应用告警筛选条件"""
    severity = request.GET.get('severity')
    src_ip = request.GET.get('src_ip')
    dest_ip = request.GET.get('dest_ip')
    
    score_field = f'{model_name}_score'
    
    # 危险等级筛选
    if severity == 'high':
        if direction == 'lower':
            queryset = queryset.filter(**{f"{score_field}__lt": alert_levels['high']})
        else:
            queryset = queryset.filter(**{f"{score_field}__gt": alert_levels['high']})
    elif severity == 'medium':
        if direction == 'lower':
            queryset = queryset.filter(
                **{f"{score_field}__gte": alert_levels['high'],
                   f"{score_field}__lt": alert_levels['medium']}
            )
        else:
            queryset = queryset.filter(
                **{f"{score_field}__gt": alert_levels['medium'],
                   f"{score_field}__lte": alert_levels['high']}
            )
    elif severity == 'low':
        if direction == 'lower':
            queryset = queryset.filter(
                **{f"{score_field}__gte": alert_levels['medium'],
                   f"{score_field}__lt": alert_levels['low']}
            )
        else:
            queryset = queryset.filter(
                **{f"{score_field}__gt": alert_levels['low'],
                   f"{score_field}__lte": alert_levels['medium']}
            )
    
    if src_ip:
        queryset = queryset.filter(src_ip__icontains=src_ip)
    if dest_ip:
        queryset = queryset.filter(dest_ip__icontains=dest_ip)
    
    return queryset


"""威胁统计分析API"""
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_stats(request):
    """威胁统计卡片数据"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')

    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    time_delta = get_time_delta(time_range)
    flows = flows.filter(
        simulated_at__gte=timezone.now() - time_delta,
        simulated_at__lte=timezone.now()
    )

    total = flows.count()
    high, medium, low = calculation_level_sum(model_name, flows)
    
    data={
        'total': total,
        'high': high,
        'medium': medium,
        'low': low
    }
    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_trend(request):
    """威胁告警趋势数据"""
    model_name = request.GET.get('model', 'rf')
    trend_type = request.GET.get('trend_type', 'hour')
    time_range = request.GET.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)
  
    score_field = f'{model_name}_score'
    
    time_labels = []
    high_data = []
    medium_data = []
    low_data = []
    
    if trend_type == 'hour':
        stats = defaultdict(lambda: {'high': 0, 'medium': 0, 'low': 0})
        for flow in flows:
            local_time = timezone.localtime(flow.simulated_at)
            hour_key = local_time.strftime('%Y-%m-%d %H:00')
            score = getattr(flow, score_field) or 0

            level = calculation_level(flow, model_name, direction, alert_levels)
            if level == 'high':
                stats[hour_key]['high'] += 1
            elif level == 'medium':
                stats[hour_key]['medium'] += 1
            else:
                stats[hour_key]['low'] += 1
        
        now = timezone.now()
        hours = 24
        for i in range(hours):
            time_point = now - timedelta(hours=hours-1-i)
            local_time_point = timezone.localtime(time_point)
            key = local_time_point.strftime('%Y-%m-%d %H:00')
            time_labels.append(local_time_point.strftime('%m-%d %H:00'))
            s = stats.get(key, {'high': 0, 'medium': 0, 'low': 0})
            high_data.append(s['high'])
            medium_data.append(s['medium'])
            low_data.append(s['low'])
    else:
        if time_range in ['30m', '1h', '3h', '6h', '24h']: days = 7
        elif time_range == '7d': days = 7
        elif time_range == '30d': days = 30
        elif time_range == '90d': days = 90
        elif time_range == '180d': days = 180
        elif time_range == '365d': days = 365
        else:  days = 7

        stats = defaultdict(lambda: {'high': 0, 'medium': 0, 'low': 0})
        for flow in flows:
            local_time = timezone.localtime(flow.simulated_at)
            day_key = local_time.strftime('%Y-%m-%d')
            level = calculation_level(flow, model_name, direction, alert_levels)
            if level == 'high':
                stats[day_key]['high'] += 1
            elif level == 'medium':
                stats[day_key]['medium'] += 1
            else:
                stats[day_key]['low'] += 1
        
        now = timezone.now()
        for i in range(days):
            date = now - timedelta(days=days-1-i)
            local_date = timezone.localtime(date)
            key = local_date.strftime('%Y-%m-%d')
            time_labels.append(local_date.strftime('%m-%d'))
            s = stats.get(key, {'high': 0, 'medium': 0, 'low': 0})
            high_data.append(s['high'])
            medium_data.append(s['medium'])
            low_data.append(s['low'])
    
    data = {
        'time_labels': time_labels,
        'high_data': high_data,
        'medium_data': medium_data,
        'low_data': low_data
    }
    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_heatmap(request):
    """威胁告警热力图数据"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)
    
    heatmap_dict = defaultdict(int)
    max_value = 0
    
    for flow in flows:
        local_time = timezone.localtime(flow.simulated_at)
        py_weekday = local_time.weekday()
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
def threat_statistics_risk_ip(request):
    """威胁告警内网IP风险排行"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    limit = int(request.GET.get('limit', 10))
    high_only = request.GET.get('high_only', 'false').lower() == 'true'
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL

     # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    
    time_delta = get_time_delta(time_range)
    flows = flows.filter(
        simulated_at__gte=timezone.now() - time_delta,
        simulated_at__lte=timezone.now()
    )
    
    # 筛选高危告警
    if high_only:
        score_field = f'{model_name}_score'
        if direction == 'lower':
            flows = flows.filter(**{f"{score_field}__lt": alert_levels['high']})
        else:
            flows = flows.filter(**{f"{score_field}__gt": alert_levels['high']})
    
    ip_stats = flows.values('src_ip').annotate(count=Count('id')).order_by('-count')[:limit]
    
    return success_response(data=list(ip_stats))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_protocol(request):
    """威胁统计协议分布"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)

    proto_stats = defaultdict(int)
    for flow in flows:
        proto = flow.proto or 'unknown'
        proto_stats[proto] += 1
    
    data = [{'name': k.upper(), 'value': v} for k, v in proto_stats.items()]
    return success_response(data=data)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_service(request):
    """威胁统计服务分布"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )

    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)

    service_stats = defaultdict(int)
    for flow in flows:
        service = flow.service or 'unknown'
        service_stats[service] += 1
    
    # 取前5个
    sorted_stats = sorted(service_stats.items(), key=lambda x: x[1], reverse=True)
    top5 = sorted_stats[:5]
    data = [{'name': k, 'value': v} for k, v in top5]

    other_count = sum(v for _, v in sorted_stats[5:])
    if other_count > 0:
        data.append({'name': '其他', 'value': other_count})

    return success_response(data=data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_daily(request):
    """每日告警详细统计数据"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 10))
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)

    score_field = f'{model_name}_score'
    
    daily_stats = defaultdict(lambda: {'total': 0, 'high': 0, 'medium': 0, 'low': 0})
    
    for flow in flows:
        local_time = timezone.localtime(flow.simulated_at)
        date_key = local_time.strftime('%Y-%m-%d')
        daily_stats[date_key]['total'] += 1
        score = getattr(flow, score_field) or 0
        
        level = calculation_level(flow, model_name, direction, alert_levels)
        if level == 'high':
            daily_stats[date_key]['high'] += 1
        elif level == 'medium':
            daily_stats[date_key]['medium'] += 1
        else:
            daily_stats[date_key]['low'] += 1
    
    all_data = []
    for date_key, stats in sorted(daily_stats.items(), reverse=True):
        all_data.append({
            'date': date_key,
            'total': stats['total'],
            'high': stats['high'],
            'medium': stats['medium'],
            'low': stats['low']
        })
    
    total = len(all_data)
    start = (page - 1) * page_size
    end = start + page_size
    paginated_data = all_data[start:end]
    
    return success_response(data={
        'data': paginated_data,
        'count': total,
        'page': page,
        'page_size': page_size
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def threat_statistics_export(request):
    """导出每日详细统计数据为 Excel"""
    model_name = request.data.get('model', 'rf')
    time_range = request.data.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        **{f"{model_name}_is_anomaly": True}
    )
    # 获取阈值
    json_key = MODEL_KEY_MAP.get(model_name, 'random_forest')
    alert_levels = BASELINE[json_key]['alert_levels']
    direction = BASELINE[json_key]['direction']

    time_delta = get_time_delta(time_range)
    flows = flows.filter(simulated_at__gte=timezone.now() - time_delta)

    score_field = f'{model_name}_score'
    
    daily_stats = defaultdict(lambda: {'total': 0, 'high': 0, 'medium': 0, 'low': 0})
    
    for flow in flows:
        local_time = timezone.localtime(flow.simulated_at)
        date_key = local_time.strftime('%Y-%m-%d')
        daily_stats[date_key]['total'] += 1
        score = getattr(flow, score_field) or 0
        
        level = calculation_level(flow, model_name, direction, alert_levels)
        if level == 'high':
            daily_stats[date_key]['high'] += 1
        elif level == 'medium':
            daily_stats[date_key]['medium'] += 1
        else:
            daily_stats[date_key]['low'] += 1
    
    if not daily_stats:
        return error_response(message='没有数据可导出', code=400)
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = '威胁统计数据'
    
    headers = ['日期', '总告警数', '高危告警', '中危告警', '低危告警', '高危占比', '中危占比', '低危占比']
    
    header_font = Font(bold=True, color='FFFFFF', size=11)
    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center')
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border
    
    row = 2
    for date_key, stats in sorted(daily_stats.items(), reverse=True):
        total = stats['total']
        high = stats['high']
        medium = stats['medium']
        low = stats['low']
        
        high_percent = f"{(high / total * 100):.1f}%" if total > 0 else '-'
        medium_percent = f"{(medium / total * 100):.1f}%" if total > 0 else '-'
        low_percent = f"{(low / total * 100):.1f}%" if total > 0 else '-'
        
        row_data = [date_key, total, high, medium, low, high_percent, medium_percent, low_percent]
        
        for col, value in enumerate(row_data, 1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border
        row += 1
    
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 14
    
    export_dir = os.path.join(settings.MEDIA_ROOT, 'exports', 'threat')
    os.makedirs(export_dir, exist_ok=True)
    
    local_now = timezone.localtime(timezone.now())
    timestamp = local_now.strftime('%Y%m%d_%H%M%S')
    filename = f'威胁统计数据_{timestamp}.xlsx'
    filepath = os.path.join(export_dir, filename)
    
    wb.save(filepath)
    
    base_url = request.build_absolute_uri(f'{settings.MEDIA_URL}exports/threat/')
    url = base_url + quote(filename)
    
    return success_response(data={
        'filename': filename,
        'url': url,
        'count': len(daily_stats)
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def threat_statistics_generate_report(request):
    """生成威胁统计分析报告"""
    model_name = request.GET.get('model', 'rf')
    time_range = request.GET.get('time_range', '7d')
    
    if model_name not in model_file_map:
        model_name = REALTIME_MODEL
    
    time_delta = get_time_delta(time_range)
    flows = NetworkFlow.objects.filter(
        simulated_at__lte=timezone.now(),
        simulated_at__gte=timezone.now() - time_delta,
        **{f"{model_name}_is_anomaly": True}
    )
    
    total = flows.count()
    high, medium, low = calculation_level_sum(model_name, flows)
    
    top_ips = list(flows.values('src_ip').annotate(count=Count('id')).order_by('-count')[:10])
    
    return success_response(data={
        'model': model_name,
        'time_range': time_range,
        'stats': {'total': total, 'high': high, 'medium': medium, 'low': low},
        'top_ips': top_ips,
        'generated_at': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
    })
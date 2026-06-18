from datetime import timedelta

# 前端时间范围选择
TIME_DELTA_MAP = {
    '30m': timedelta(minutes=30),
    '1h': timedelta(hours=1),
    '3h': timedelta(hours=3),
    '6h': timedelta(hours=6),
    '24h': timedelta(days=1),
    '7d': timedelta(days=7),
    '30d': timedelta(days=30),
    '90d': timedelta(days=90),
    '180d': timedelta(days=180),
    '365d': timedelta(days=365),
}

# 获取时间增量用于前端流量统计图表展示
def get_time_delta(time_range, default='1h'):
    return TIME_DELTA_MAP.get(time_range, TIME_DELTA_MAP[default])

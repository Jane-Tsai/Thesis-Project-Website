from django.db import models


# 流量分析表
class NetworkFlow(models.Model):
    # 唯一标识，防止流量记录重复添加
    uid = models.CharField(max_length=100, unique=True, db_index=True, verbose_name='Zeek唯一标识')

    # 流量基础信息
    src_ip = models.CharField(max_length=50, db_index=True, verbose_name='源IP')
    dest_ip = models.CharField(max_length=50, db_index=True, verbose_name='目的IP')
    dest_port = models.IntegerField(default=0, verbose_name='目的端口')
    proto = models.CharField(max_length=20, default='', verbose_name='传输协议') 
    service = models.CharField(max_length=50, default='', verbose_name='应用服务') 
    conn_state = models.CharField(max_length=20, default='', verbose_name='连接状态') 

    # 时间特征
    hour = models.IntegerField(default=0, verbose_name='连接小时')
    is_work_hour = models.IntegerField(default=0, verbose_name='是否为工作时间')
    
    # 基础数值特征
    duration = models.FloatField(default=0.0, verbose_name='连接时长')
    orig_bytes = models.BigIntegerField(default=0, verbose_name='源方向字节数')
    resp_bytes = models.BigIntegerField(default=0, verbose_name='目的方向字节数')
    orig_pkts = models.IntegerField(default=0, verbose_name='源方向包数')
    resp_pkts = models.IntegerField(default=0, verbose_name='目的方向包数')
    resp_ip_bytes = models.BigIntegerField(default=0, verbose_name='目的IP层字节数')
    
    # 衍生特征
    bytes_ratio = models.FloatField(default=0.0, verbose_name='请求响应字节比')
    pkts_ratio = models.FloatField(default=0.0, verbose_name='请求响应包数比')
    bytes_per_pkt = models.FloatField(default=0.0, verbose_name='平均每包字节数')
    is_empty_response = models.IntegerField(default=0, verbose_name='空响应标识')

    # 编码特征
    proto_code = models.IntegerField(default=0, verbose_name='协议编码')
    service_code = models.IntegerField(default=0, verbose_name='服务编码')
    conn_state_code = models.IntegerField(default=0, verbose_name='连接状态')
    
    # 保留字段
    orig_ip_bytes = models.BigIntegerField(default=0, verbose_name='源IP层字节数(为泄露特征)')
    local_orig = models.IntegerField(default=0, verbose_name='源是否本地(恒定特征)')
    local_resp = models.IntegerField(default=0, verbose_name='目的是否本地(恒定特征)')

    # 每个模型的检测结果
    if_is_anomaly = models.BooleanField(default=None, null=True, blank=True, db_index=True, verbose_name='IsolationForest检测结果')
    if_score = models.FloatField(null=True, blank=True, db_index=True, verbose_name='IsolationForest分数')
    
    svm_is_anomaly = models.BooleanField(default=None, null=True, blank=True, db_index=True, verbose_name='OneClassSVM检测结果')
    svm_score = models.FloatField(null=True, blank=True, db_index=True, verbose_name='OneClassSVM分数')
    
    xgb_is_anomaly = models.BooleanField(default=None, null=True, blank=True, db_index=True, verbose_name='Xgboost检测结果')
    xgb_score = models.FloatField(null=True, blank=True, db_index=True, verbose_name='Xgboost分数')
    
    rf_is_anomaly = models.BooleanField(default=None, null=True, blank=True, db_index=True, verbose_name='RandomForest检测结果')
    rf_score = models.FloatField(null=True, blank=True, db_index=True, verbose_name='RandomForest分数')
    
    lgb_is_anomaly = models.BooleanField(default=None, null=True, blank=True, db_index=True, verbose_name='LightGBM检测结果')
    lgb_score = models.FloatField(null=True, blank=True, db_index=True, verbose_name='LightGBM分数')
    
    # 真实标签
    real_label = models.IntegerField(null=True, blank=True, db_index=True, verbose_name='真实标签(0=正常,1=异常)')
    # 模拟时间
    simulated_at = models.DateTimeField(db_index=True, verbose_name='模拟入库时间')

    def __str__(self):  # Django 后台管理页面显示这条流量是什么
        return f"{self.src_ip} -> {self.dest_ip}"

    def get_anomaly_by_model(self, model_name):
        """根据模型名称获取检测结果"""
        mapping = {
            'if': ('if_is_anomaly', 'if_score'),
            'svm': ('svm_is_anomaly', 'svm_score'),
            'xgb': ('xgb_is_anomaly', 'xgb_score'),
            'rf': ('rf_is_anomaly', 'rf_score'),
            'lgb': ('lgb_is_anomaly', 'lgb_score'),
        }
        if model_name in mapping:
            anomaly_field, score_field = mapping[model_name]
            return {
                'is_anomaly': getattr(self, anomaly_field),
                'score': getattr(self, score_field)
            }
        return None

    class Meta:
        db_table = 'network_flow'
        ordering = ['-simulated_at']


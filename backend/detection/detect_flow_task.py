
# from detection.models import NetworkFlow
# # from alarm.models import Alarm
# from machineLearning.model_predict import model_predict
# from machineLearning.feature_extract import get_features


# # 异常检测任务 django-q异步执行
# def detect_flow_task(flow_id):
#     try:
#         # 获取流量
#         flow = NetworkFlow.objects.get(id=flow_id)
#         # 提取15个模型特征
#         feature = get_features(flow)

#         # 模型预测  切换模型 if/svm/xgb/rf/mlp
#         is_anomaly, score = model_predict(feature, model_name='if')

#         # 结果写回流量表
#         flow.is_anomaly = is_anomaly
#         flow.score = score
#         flow.save()

#         # 若是异常，则生成告警
#         if is_anomaly:
#             Alarm.objects.create(
#                 flow=flow,
#                 level='danger',
#                 message=f"异常流量：{flow.src_ip} → {flow.dest_ip}"
#             )
#         print(f"检测完成: flow_id={flow_id}, 异常={is_anomaly}")

#     except Exception as e:
#         print(f"检测任务失败: {e}")





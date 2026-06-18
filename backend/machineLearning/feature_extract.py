# 获取15个模型特征
def get_features(flow):
    return [
        flow.hour,
        flow.is_work_hour,
        flow.duration,
        flow.orig_bytes,
        flow.resp_bytes,
        flow.orig_ip_bytes,
        flow.resp_ip_bytes,
        flow.orig_pkts,
        flow.resp_pkts,
        flow.dest_port,
        flow.local_orig,
        flow.local_resp,
        flow.proto_code,
        flow.service_code,
        flow.conn_state_code
    ]
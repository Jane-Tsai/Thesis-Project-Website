def calculation_level(flow, model_name, direction, alert_levels):
    score_field = f'{model_name}_score'
    score = getattr(flow, score_field, 0)

    # 无监督模型
    if direction == 'lower':
        if score < alert_levels['high']:  # 分数越小越异常
            level = 'high'
        elif score < alert_levels['medium']:
            level = 'medium' 
        elif score < alert_levels['low']:
            level = 'low'
        else:
            level = 'normal'
    else:  # 有监督模型
        if score > alert_levels['high']:  # 分数越大越异常
            level = 'high'
        elif score > alert_levels['medium']:
            level = 'medium' 
        elif score > alert_levels['low']:
            level = 'low'
        else:
            level = 'normal'
    
    return level
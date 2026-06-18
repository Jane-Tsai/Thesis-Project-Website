def decode_field(encoder, code, default: str="unknown")->str:
    """安全解码"""
    if default is None:
        # 获取编码器的第一个类别作为默认值
        default = encoder.classes_[0] if len(encoder.classes_) > 0 else "unknown"
    
    try:
        if code is not None:
            return encoder.inverse_transform([code])[0]
        return default
    except:
        return default
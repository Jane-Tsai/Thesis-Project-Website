from rest_framework.response import Response

# 统一响应函数
def success_response(data=None, message='success', code=200):
    return Response({
        'code': code, 
        'message': message,
        'data': data
    })

def error_response(message='error', code=400, data=None):
    return Response({
        'code': code, 
        'message': message,
        'data': data
    }, status=code)
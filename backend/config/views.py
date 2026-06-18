from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from utils.return_format import success_response, error_response


# 登录界面，获取当前登录用户信息，JWT验证通过之后，可访问
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_user_info(request):
    user = request.user

    data = {
        'username': user.username,
        'email': user.email,
        'avatar': '',
        'permission': ['dashboard', 'analysis', 'settings'],
    }

    return success_response(data=data)

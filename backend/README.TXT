后端可选用conda环境

安装依赖：
cd backend
pip install -r requirements.txt  

必备库：
pip install djangorestframework
pip install djangorestframework-simplejwt
pip install django-cors-headers
pip install lightgbm

配置 PostgreSQL: 
1. 下载安装postgresql-18.3-2-windows-x64.exe
2. 新建superuser的密码, windows菜单中打开pgAdmin, 创建用户/密码, 创建一个数据库，并指定用户
3. django连接postgresql：将.env.example修改为.env，然后修改DATABASES连接信息
    测试是否成功(不报错):python manage.py makemigrations

修改时区：settings.py   然后使用timezone.localtime()
    # 设置时区为中国标准时间
    TIME_ZONE = 'Asia/Shanghai'
    # 启用时区支持
    USE_TZ = True

    python manage.py shell
    >>> from django.utils import timezone
    >>> print(timezone.now())  # UTC 时间
    >>> print(timezone.get_current_timezone())  # 应该显示 Asia/Shanghai
    >>> print(timezone.localtime())  # 本地时间（中国时间）

数据库迁移：
    python manage.py makemigrations
    python manage.py migrate
创建超级管理员：
    python manage.py createsuperuser

后端运行顺序：
1. machineLearning/make_dataset.py                  # 特征提取+保存
2. machineLearning/train_models.py                  # 模型训练+保存模型和预测结果
3. scripts/draw_plots.py                            # 绘图
4. scripts/merge_deduplicate.py                     # 合并去重24数据集
5. scripts/run_uwfZeekData24_to_db.py               # 入库

开启后端服务：python manage.py runserver
开启前端vue环境：cnpm run dev
# 基于网络流量分析的内部威胁感知系统

## 项目介绍
本项目为本人[@Jane-Tsai](https://github.com/Jane-Tsai)的毕业设计，实现了一个基于网络流量分析的内部威胁感知系统。

## 主要功能
- 网络流量数据预处理与特征提取
- 多模型（Isolation Forest、One-Class SVM、随机森林、XGBoost、LightGBM）预测
- 实时流量监控
- 告警管理与数据可视化
- 实验管理

## 系统截图
- [实时流量面板界面](./frontend1.png)
- [流量统计图表界面](./frontend2.png)
- [威胁统计分析界面](./frontend3.png)
- [实验管理界面](./frontend4.png)

## 技术栈
- **后端**: Django + Django REST Framework + Simple JWT
- **前端**: Vue 3 + Vite + Naive UI（基于Naive Ui Admin开源Vue模板开发）
- **数据库**: PostgreSQL
- **机器学习**: scikit-learn、LightGBM、XGBoost

## 项目结构
internal_threat_dectection/
- backend/  # Django 后端，提供 API 接口
- frontend/ # Vue 3 前端，管理后台界面

## 部署说明

### 环境要求
- python 3.9+
- Node.js 16+
- PostgreSQL 

### 后端
```bash
cd backend
pip install -r requirements.txt  
# 先创建一个PostgreSQL数据库，修改.env文件内容，再执行下面代码
python manage.py migrate
python manage.py createsuperuser

# 若想运行已训练模型，可忽略以下四条命令
# 若从零开始训练模型，请按顺序执行以下四条命令
## 注意：请先检查项目各文件中的绝对路径是否正确，再执行命令
python machineLearning/make_dataset.py 
python machineLearning/train_models.py
python scripts/draw_plots.py 
python scripts/merge_deduplicate.py 

# 入库
python scripts/run_uwfZeekData24_to_db.py
# 运行后端项目
python manage.py runserver

# 打印结果
python scripts/check_evaluation_indicator_results.py
python scripts/check_feature_importance.py
python scripts/check_overfitting.py
```

注意：
- 部署环境因设备而异，若运行时缺少依赖，恳请您自行添加
- 项目源码下载后，请把文件名.env.example改成.env，然后修改成自己的密钥及数据库信息
- 密钥生成（后端项目文件夹backend终端执行，然后把密钥添加到.env）：python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"


### 前端
```bash
cd frontend
npm install   
npm run dev  # 如果 npm 运行慢或失败，可使用 cnpm run dev（国内推荐）
```


## 👤 作者
- **Jane-Tsai**
- Github：[https://github.com/Jane-Tsai](https://github.com/Jane-Tsai)

## 🙏 致谢
- 感谢**华漫教授**在论文撰写过程中的指导
- 感谢所有为本项目提供支持的开源项目
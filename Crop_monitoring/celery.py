import os

from celery import Celery

# 设置 Django 环境
# 'my_project' 替换为您的 Django 项目名称 (即包含 settings.py 的目录名)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Crop_monitoring.settings')

# broker（消息中间件）：Celery 用来接收和发送任务消息的地方。
BROKER_URL = 'redis://localhost:6379/0'
# backend（结果存储）：Celery 用来存储任务执行结果的地方。
RESULT_BACKEND = 'redis://localhost:6379/0'

# 实例化 Celery 应用
# 'my_project' 作为 Celery 实例的名称
app = Celery('Crop_monitoring',
    broker=BROKER_URL,
    backend=RESULT_BACKEND,)
    # 自动在当前模块中查找任务



# 从 Django settings 文件中加载配置
# 配置项必须以 'CELERY_' 开头 (如 CELERY_BROKER_URL)
app.config_from_object('django.conf:settings', namespace='CELERY')

# 可选配置: 时区设置 (推荐设置为 UTC)
app.conf.timezone = 'Asia/Shanghai'
# 可选配置: 任务序列化方式
app.conf.accept_content = ['json']
app.conf.task_serializer = 'json'
app.conf.result_serializer = 'json'
# 自动发现应用中的任务
# Celery 会查找所有 INSTALLED_APPS 目录下的 tasks.py 文件
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    """一个简单的调试任务，用于检查 Celery 是否正常工作"""
    print(f'Request: {self.request!r}')
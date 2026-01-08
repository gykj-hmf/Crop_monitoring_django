import json
import subprocess
import os
import re
from celery import shared_task
from django.conf import settings
from .models import ScriptTask


# 假设您的 Django settings.py 中已经配置了 Celery

@shared_task
def run_script_async(task_id, python_executable, run_script, json_data_str):
    task_record = ScriptTask.objects.get(id=task_id)
    try:
        # 执行脚本
        result = subprocess.run(
            [python_executable, run_script],
            input=json_data_str,
            capture_output=True,
            text=True,
            check=True,
            encoding='utf-8'
        )
        task_record.status = 'success'
    except subprocess.CalledProcessError as e:
        task_record.status = 'error'
        task_record.result_message = e.stderr
    except Exception as e:
        task_record.status = 'error'
        task_record.result_message = str(e)

    task_record.save()
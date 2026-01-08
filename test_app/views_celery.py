import json
import os
import re
import uuid
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django import forms

# 导入 Celery 任务和 AsyncResult
from celery.result import AsyncResult
from .tasks import run_monitoring_script

# 注意: 您需要确保 tasks.py 位于正确的应用目录或被正确导入

# 假设 SCRIPT_MAP 和所有 MyForm 定义已存在且正确导入
# ... (SCRIPT_MAP 和所有 MyForm 定义 MyForm, MyForm2, ... 保持不变)

# ----------------------------------------------------------------------
# 模块级配置 (Celery 集成后，不再需要全局 task_results 和 threading)
# ----------------------------------------------------------------------

# 替换 SCRIPT_MAP 中的硬编码路径为实际配置
SCRIPT_MAP = {
    '获取影像缩略图': {"form": "MyForm", "script": "/path/to/getThumbnail.py"},
    '下载指数影像': {"form": "MyForm2", "script": "/path/to/Download_NDVI.py"},
    # ... 其他映射保持不变 ...
    '长势监测1': {"form": "MyForm6", "script": "/path/to/Crop_monitoring_daemon.py"},
}


def get_form_class(form_name):
    """根据表单名称字符串获取对应的表单类"""
    # 假设这里能够正确获取到您的表单类
    form_classes = {
        "MyForm": forms.Form, "MyForm2": forms.Form, "MyForm3": forms.Form,
        "MyForm4": forms.Form, "MyForm5": forms.Form, "MyForm6": forms.Form,
        "MyForm7": forms.Form, "MyForm8": forms.Form,
    }
    return form_classes.get(form_name)


def test(request):
    show_button = False
    button_list = list(SCRIPT_MAP.keys())

    if request.method == 'POST':
        submitted_button = request.POST.get('last_clicked_button')

        if not submitted_button or submitted_button not in SCRIPT_MAP:
            return JsonResponse({'status': 'error', 'message': '未知的提交按钮。'}, status=400)

        config = SCRIPT_MAP[submitted_button]
        FormClass = get_form_class(config["form"])
        run_script = config["script"]

        form = FormClass(request.POST)

        if form.is_valid():
            logfile = form.cleaned_data['log_file']
            if not logfile.endswith('.log'):
                logfile = logfile + '.log'

            json_data_str = json.dumps(form.cleaned_data)

            # -----------------------------------------------
            # 关键修改：用 Celery 替换 threading
            # -----------------------------------------------
            # 1. 调用 Celery 任务，并将参数传递给它
            task = run_monitoring_script.delay(run_script, json_data_str, logfile)
            task_id = task.id

            # 2. 成功提交任务，返回任务 ID
            return JsonResponse({
                'task_id': task_id,
                'submitted_button': submitted_button,
                'log_file': logfile
            })

        else:
            # 表单验证失败，返回 JSON 错误信息
            errors = dict(form.errors)
            return JsonResponse({'status': 'invalid_form', 'errors': errors, 'submitted_button': submitted_button},
                                status=400)

    else:
        # GET 请求，初始化默认表单
        DefaultFormClass = get_form_class(SCRIPT_MAP.get('长势监测1', {}).get('form'))
        form = DefaultFormClass() if DefaultFormClass else forms.Form()

    return render(request, 'test_app/Crop_monitoring.html', {'form': form, 'button_list': button_list})


def check_script_status(request):
    """
    检查任务状态并读取日志文件内容。
    """
    task_id = request.GET.get('task_id')
    log_file = request.GET.get('log_file')
    log_content = None

    if not task_id:
        return JsonResponse({'status': 'error', 'message': '缺少任务ID'})

    # 1. 通过 Celery 的 AsyncResult 获取任务状态
    try:
        task_result = AsyncResult(task_id)
        celery_status = task_result.status

        # 任务完成、失败、被中止
        is_finished = celery_status in ('SUCCESS', 'FAILURE', 'REVOKED')

        # 获取任务结果
        output_data = None
        if celery_status == 'SUCCESS':
            # 任务返回的是 run_monitoring_script 字典
            output_data = task_result.result
        elif celery_status == 'FAILURE':
            # 任务失败，Celery 存储了异常信息
            output_data = {'status': 'error', 'error': str(task_result.result)}

        # 准备返回数据
        response_data = {
            'status': celery_status.lower(),
            'finished': is_finished,
            'output': output_data.get('output') if output_data else None,
            'error': output_data.get('error') if output_data else None,
        }

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': f"查询 Celery 任务状态时发生错误: {str(e)}"})

    # 2. 读取日志文件 (与 Celery 状态并行)
    if log_file and os.path.exists(log_file):
        try:
            with open(log_file, 'r', encoding='utf-8', errors='replace') as f:
                log_content = f.read()
                log_content = re.sub(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]', '', log_content)
        except Exception as e:
            log_content = f"ERROR: 无法读取日志文件 {log_file}。 {str(e)}"

    response_data['log_content'] = log_content

    return JsonResponse(response_data)
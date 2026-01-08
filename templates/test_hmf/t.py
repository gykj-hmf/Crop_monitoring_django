import subprocess
import threading
import os
import signal
import time
import uuid
import json

# 创建一个字典来保存每个任务的进程和取消事件
from django.http import JsonResponse

process_threads = {}

task_results = {}
json_data = json.dumps(1)
run_script = "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/Crop_monitoring_daemon.py"
def run_script_in_thread(task_id):
    # 获取与任务ID对应的事件和进程
    cancel_event = threading.Event()
    process = None
    process_threads[task_id] = (cancel_event, None)

    try:
        # 创建一个新的进程
        process = subprocess.Popen(
            [r"/data/fengyy/houmengfei_env/GEE/gee_env_env/bin/python3.9", run_script],
            input=json_data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,  # 新的会话，以便于终止所有子进程
        )

        # 将进程保存到字典中
        process_threads[task_id] = (cancel_event, process)

        # 等待进程完成或被取消
        while True:
            # 检查取消事件是否被设置
            if cancel_event.is_set():
                # 终止进程
                cancel_process(task_id)
                task_results[task_id] = {'status': 'cancelled', 'output': None}
                break

            # 获取进程状态
            process.poll()
            if process.returncode is not None:
                if process.returncode == 0:
                    task_results[task_id] = {'status': 'completed', 'output': process.stdout}
                else:
                    task_results[task_id] = {'status': 'error', 'error': process.stderr}
                break

            # Prevent busy waiting
            time.sleep(0.1)

    except Exception as e:
        # 如果发生异常，记录错误
        task_results[task_id] = {'status': 'error', 'error': str(e)}
    finally:
        # 确保任务标记为完成
        task_results[task_id]['finished'] = True


def cancel_process(task_id):
    # 检查任务是否存在
    if task_id in process_threads:
        cancel_event, process = process_threads[task_id]

        # 设置取消事件
        cancel_event.set()

        # 如果进程存在，尝试终止它
        if process is not None and process.pid is not None:
            # 使用os.killpg来杀死整个进程组（包括子进程）
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=5)  # 等待5秒钟确保进程终止
                if process.poll() is None:
                    # 如果进程未终止，强制杀死
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
            except Exception as e:
                print(f"Error while killing process: {str(e)}")

        # 从字典中移除任务
        del process_threads[task_id]

    # 向UI发送取消确认
    return JsonResponse({'status': 'cancelled', 'task_id': task_id})

    task_id_temp = None
    if task_id_temp is None:
        task_id = str(uuid.uuid4())
    else:
        task_id = task_id_temp

    task_results['id'] = task_id

    print('task_idtask_idtask_idtask_id', task_id)

    thread = threading.Thread(target=run_script_in_thread, args=(task_id,))
    thread.start()

    return JsonResponse({
        'task_id': task_id,
        'submitted_button': submitted_button,
        'log_file': logfile
    })

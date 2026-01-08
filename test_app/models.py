from django.db import models


class ScriptTask(models.Model):
    """
    ScriptTask Model
    Used to store the execution history and parameters of different scripts.
    """
    # Task type/name (e.g., "IMyForm4", "Crop Classification")
    task_type = models.CharField(max_length=100, verbose_name="任务类型")

    # Store form cleaned_data as JSON
    # Requires Django 3.0+ for built-in JSONField support in SQLite
    params = models.JSONField(default=dict, verbose_name="任务参数")

    # Execution status: running, success, error, pending
    status = models.CharField(
        max_length=20,
        default='pending',
        choices=[
            ('pending', '等待中'),
            ('running', '运行中'),
            ('success', '执行成功'),
            ('error', '执行失败'),
            ('stopped', '已停止'),
        ],
        verbose_name="执行状态"
    )

    pid = models.IntegerField(blank=True, null=True, verbose_name="进程ID")
    # Path to the log file
    log_path = models.CharField(max_length=500, blank=True, null=True, verbose_name="日志路径")

    # Execution result message (optional)
    result_message = models.TextField(blank=True, null=True, verbose_name="执行结果摘要")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = 'script_tasks'
        verbose_name = '脚本任务记录'
        verbose_name_plural = '脚本任务记录'
        # Order by newest first
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.task_type} - {self.id} ({self.status})"

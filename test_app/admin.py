from django.contrib import admin
from .models import ScriptTask

@admin.register(ScriptTask)
class ScriptTaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'task_type', 'pid', 'status', 'created_at', 'log_path', 'result_message') # 想看到的列
from django.contrib import admin
from django.urls import path

from test_app import views

urlpatterns = [
    path("1/", views.index),
    path("Crop_monitoring/", views.test, name='test_hmf'),
    path("check_script_status/", views.check_script_status, name='check_script_status'),
    path("stop_script_in_thread/", views.stop_script_in_thread, name='stop_script_in_thread'),
    path("test/", views.test_new, name='test_h'),
    path('get_recent_tasks/', views.get_recent_tasks, name='get_recent_tasks'),
    path('get_task_status/', views.get_task_status, name='get_task_status'),
    path('get_task_log/', views.get_task_log, name='get_task_log'),
]

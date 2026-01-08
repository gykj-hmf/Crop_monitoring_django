import json
import os
import re
import signal
import subprocess
import threading
import time
import uuid

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect
from django import forms
from pathlib import Path

from django.template.loader import render_to_string
from django.utils.timezone import localtime

from test_app.models import ScriptTask
from .tasks import run_script_async
BASE_DIR = Path(__file__).resolve().parent


# Create your views here.
def index(request):
    return HttpResponse('你好！  ')


class BaseStyledForm(forms.Form):
    """为所有表单提供统一的 Tailwind 样式"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            widget = field.widget

            # 1. 处理日期字段 (DateInput)
            if 'date' in field_name.lower():
                widget.attrs.update({
                    'type': 'date',
                    'class': 'form-input-styled'
                })

            # 2. 处理磁贴式单选/多选框 (用于触发磁贴按钮样式)
            elif isinstance(widget, forms.RadioSelect):
                widget.attrs.update({'class': 'radio-group-styled'})

            elif isinstance(widget, forms.CheckboxSelectMultiple):
                widget.attrs.update({'class': 'checkbox-group-styled'})

            # 3. 处理普通输入控件 (Text, Number, Select, Textarea)
            elif isinstance(widget, (forms.TextInput, forms.NumberInput, forms.Select, forms.Textarea)):
                widget.attrs.update({'class': 'checkbox-group-styled'})
                # # 获取已有 class 并追加，确保不覆盖开发者手动定义的类
                existing_classes = widget.attrs.get('class', '')
                new_classes = f"{existing_classes} form-input-styled".strip()
                widget.attrs.update({'class': new_classes})

                # 针对多行文本框优化初始高度
                if isinstance(widget, forms.Textarea):
                    widget.attrs['rows'] = '1'

            # 4. 自动生成占位符 (Placeholder)
            if not widget.attrs.get('placeholder') and getattr(field, 'label', None):
                prefix = "请选择" if isinstance(widget, (forms.Select, forms.RadioSelect)) else "请输入"
                widget.attrs['placeholder'] = f"{prefix}{field.label}..."

class IMyForm(BaseStyledForm):
    Data_source = forms.ChoiceField(label="影像类型", choices=(('S2_2A', "S2_2A"), ('S2_1C', 'S2_1C'), ('Landsat89', "Landsat89")), initial='S2_2A', widget=forms.RadioSelect)
    bands = forms.ChoiceField(label="显示波段", choices=(('RGB', "RGB"), ('NDVI', "NDVI"), ('S2_854', 'S2_854')), initial='NDVI', widget=forms.RadioSelect)
    start_date = forms.CharField(label="开始时间")
    end_date = forms.CharField(label="截止时间")
    mosaic_type = forms.ChoiceField(label="镶嵌方式", choices=(('mean', "mean"), ('MaxNDVI', "MaxNDVI"), ('MinNDVI', "MinNDVI"), ('mosaic', "mosaic")), initial='MaxNDVI', widget=forms.RadioSelect)
    years = forms.MultipleChoiceField(label="补全年份", choices=(('1', "1"), ('0', "0"), ('-1', "-1"), ('-2', "-2"), ('-3', "-3")), initial=['0'], widget=forms.CheckboxSelectMultiple)
    qh_shp = forms.CharField(label="统计区划shp", widget=forms.Textarea)
    imgsDir = forms.CharField(label="文件存放路径", widget=forms.Textarea)
    filename = forms.CharField(label="缩略图名称", initial="thumb.png")
    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


class IMyForm2(BaseStyledForm):


    Data_source = forms.ChoiceField(label="影像类型",
                                    choices=(('S2_2A', "S2_2A"), ('S2_1C', 'S2_1C'), ('Landsat89', "Landsat89")),
                                    initial='S2_2A', widget=forms.RadioSelect)
    mosaic_type = forms.ChoiceField(label="镶嵌方式", choices=(('mean', "mean"), ('MaxNDVI', "MaxNDVI"), ('MinNDVI', "MinNDVI"), ('mosaic', "mosaic")), initial='MaxNDVI', widget=forms.RadioSelect)
    start_date = forms.CharField(label='影像开始时间')
    end_date = forms.CharField(label='影像截止时间')
    years = forms.MultipleChoiceField(label="补全年份",
                                      choices=(('1', "1"), ('0', "0"), ('-1', "-1"), ('-2', "-2"), ('-3', "-3")),
                                      initial=['0'], widget=forms.CheckboxSelectMultiple)
    Monitoring_type = forms.MultipleChoiceField(choices=(('zs', "zs"),('zszd', "zszd"),('gcsf', "gcsf"),('gcyf', 'gcyf'),('cloud', 'cloud')),
        label="监测类型",
        initial='1',
        widget=forms.CheckboxSelectMultiple()
    )
    qh_shp = forms.CharField(label="统计区划shp", widget=forms.Textarea)
    images_dir = forms.CharField(label="影像分块下载路径",widget=forms.Textarea())
    mosaic_file = forms.CharField(label="影像镶嵌结果路径", widget=forms.Textarea())
    zzjg = forms.CharField(label="zzjg栅格", widget=forms.Textarea())
    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


class IMyForm3(BaseStyledForm):
    Data_source = forms.ChoiceField(
        choices=(('S2_3A', "S2_3A"),
                 ('S2_2A', "S2_2A"),
                 ('S2_1C', "S2_1C"),
                 ('Sentinel-1', "Sentinel-1"),
                 ('S1_GRD', "S1_GRD"),
                 ('Landsat89', "Landsat89"),
                 ),
        label="影像类型",
        initial='S2_3A',
        widget=forms.RadioSelect())

    bands = forms.ChoiceField(
        choices=(('S2_RGB', "S2_RGB"),
                 ('S2_854', "S2_854"),
                 ('S2_12_854', "S2_12_854"),
                 ('S2_RGB_NIR', "S2_RGB_NIR"),
                 ('S2_6', "S2_6"),
                 ('S2_6_NDVI', 'S2_6_NDVI'),
                 ('S2_8', 'S2_8'),
                 ('S2_8_NDVI', 'S2_8_NDVI'),
                 ('S2_10', 'S2_10'),
                 ('S2_10_NDVI', 'S2_10_NDVI'),
                 ('VV_VH', 'VV_VH'),
                 ('LD_RGB', 'LD_RGB'),
                 ('LD_4', 'LD_4'),
                 ('LD_6', 'LD_6'),
                 ('LD_all', 'LD_all')),
        widget=forms.RadioSelect())
    cloud_filter = forms.CharField(label='影像云量', widget=forms.Textarea)
    start_date = forms.CharField(label='请输入影像开始时间')
    end_date = forms.CharField(label='请输入影像截止时间')
    qh_shp = forms.CharField(label='请输入统计区划shp', widget=forms.Textarea)
    mosaic_type = forms.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MinNDVI', "MinNDVI"),
                 ('mosaic', "mosaic")),
        label="镶嵌方式",
        initial='MaxNDVI',
        widget=forms.RadioSelect())

    years = forms.MultipleChoiceField(
        choices=(('1', "1"),
                 ('0', "0"),
                 ('-1', "-1"),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),
        label="补全年份",
        # initial=[0],
        widget=forms.CheckboxSelectMultiple())
    images_dir = forms.CharField(label="影像分块下载路径",widget=forms.Textarea())
    mosaic_file = forms.CharField(label="影像镶嵌结果路径", widget=forms.Textarea())

    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


class IMyForm4(BaseStyledForm):
    # image = forms.ImageField()
    nf = forms.CharField(max_length=20, error_messages={'required': '请输入监测年份'})
    # jcsj = forms.CharField(max_length=20, error_messages={'required': '请输入监测时间'})
    # end_date = forms.CharField(max_length=20, error_messages={'required': '请输入影像截止时间'})
    # qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划'})
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


class IMyForm5(BaseStyledForm):
    # image = forms.ImageField()
    nf = forms.CharField(max_length=20, error_messages={'required': '请输入监测年份'})
    jcsj = forms.CharField(max_length=20, error_messages={'required': '请输入监测时间'})
    zwdm = forms.CharField(max_length=20, error_messages={'required': '请输入作物代码'})
    zwmc = forms.CharField(max_length=20, error_messages={'required': '请输入作物名称'})
    reclass_tif = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入分类影像'})
    # class_num = forms.CharField(max_length=20, error_messages={'required': '请输入分类数量'})
    class_num = forms.ChoiceField(
        choices=(('1', "1"),
                 ('2', "2"),
                 ('3', "3"),
                 ('4', "4"),
                 ('5', '5'),
                 ('10', '10'),
                 ('zzjg', 'zzjg'),
                 ),

        label='分类数量', widget=forms.RadioSelect())
    xyRes = forms.CharField(label='影像分辨率')
    qh_shp = forms.CharField(label='统计区划shp')
    result_Dir = forms.CharField(label='统计结果路径')
    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


class IMyForm6(BaseStyledForm):

    nf = forms.CharField(label='监测年份', widget=forms.Textarea)
    jcsj = forms.CharField(label='监测日期：YYYYMMDD', widget=forms.Textarea)
    zwdm_zwmc = forms.CharField(label='作物信息，格式： zwdm:zwmc;zwdm:zwmc...', widget=forms.Textarea)
    qhdm = forms.CharField(label='区划代码')
    start_date = forms.CharField(label='影像开始时间')
    end_date = forms.CharField(label='影像截止时间')
    mosaic_type = forms.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MixNDVI', "MixNDVI"),
                 ('mosaic', "mosaic")
                 ),
        label="镶嵌方式",
        initial='MaxNDVI',
        widget=forms.RadioSelect())
    years = forms.MultipleChoiceField(
        choices=(('1', '1'),
                 ('0', '0'),
                 ('-1', '-1'),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),
        label="补全年数",
        initial=[0],
        widget=forms.CheckboxSelectMultiple())
    Monitoring_type = forms.MultipleChoiceField(
        choices=(('zs:3', "zs:3"),
                 ('zszd:10', "zszd:10"),
                 ('gcsf:5', "gcsf:5"),
                 ('gcyf:5', 'gcyf:5'),
                 ('cloud:1', 'cloud:1'),
                 ('bchjc:3', "bchjc:3")),
        label="监测类型",
        widget=forms.CheckboxSelectMultiple()
    )

    IF_Statistical = forms.ChoiceField(
        choices=(('Statistical_area', "Statistical_area"),
                 ('NO_Statistical', "NO_Statistical")
                 ),
        label="是否统计面积",
        widget=forms.RadioSelect())
    qh_shp = forms.CharField(label='统计区划shp')
    zzjg = forms.CharField(label='种植结构栅格： zzjg1;zzjg2....')
    images_dir = forms.CharField(label="影像分块下载路径",widget=forms.Textarea())
    result_Dir = forms.CharField(label="监测结果路径",widget=forms.Textarea())

    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


class IMyForm7(BaseStyledForm):
    nf = forms.CharField(label='监测年份')
    jcsj = forms.CharField(label='监测日期：YYYYMMDD')
    zwdm_zwmc = forms.CharField(label='作物信息，格式： zwdm:zwmc;zwdm:zwmc...')
    qhdm = forms.CharField(label='区划代码')
    start_date = forms.CharField(label='影像开始时间')
    end_date = forms.CharField(label='影像截止时间')
    mosaic_type = forms.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MixNDVI', "MixNDVI"),
                 ('mosaic', "mosaic")
                 ),
        label="镶嵌方式",
        initial='MaxNDVI',
        widget=forms.RadioSelect())
    years = forms.MultipleChoiceField(
        choices=(('1', '1'),
                 ('0', '0'),
                 ('-1', '-1'),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),
        label="补全年数",
        initial=[0],
        widget=forms.CheckboxSelectMultiple())


    IF_Statistical = forms.ChoiceField(
        choices=(('Statistical_area', "Statistical_area"),
                 ('NO_Statistical', "NO_Statistical")
                 ),
        label="是否统计面积",
        widget=forms.RadioSelect())
    qh_shp = forms.CharField(label='统计区划shp')
    zzjg = forms.CharField(label='种植结构栅格： zzjg1;zzjg2....')
    images_dir = forms.CharField(label="影像下载路径",widget=forms.Textarea())
    result_Dir = forms.CharField(label="监测结果路径",widget=forms.Textarea())

    zzjg2 = forms.CharField(label='全区域栅格,复制路径跟上面作物种植结构栅格数量保持一致')

    Monitoring_type = forms.MultipleChoiceField(
        choices=(('zs:3', "zs:3"),
                 ('zszd:10', "zszd:10"),
                 ('gcsf:5', "gcsf:5"),
                 ('gcyf:5', 'gcyf:5'),),
        label="监测类型",
        widget=forms.CheckboxSelectMultiple()
    )
    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)

class IMyForm8(BaseStyledForm):
    bands = forms.MultipleChoiceField(
        choices=(('B01', "B01"), ('B02', "B02"), ('B03', "B03"), ('B04', "B04"), ('B05', "B05"),
                 ('B06', "B06"),('B07', "B07"),('B08', "B08"),('B8A', "B8A"),('B09', "B09"),('B11', "B11"),('B12', "B12"),),
        widget=forms.CheckboxSelectMultiple())
    zip_path = forms.CharField(label='ZIP文件路径')
    combine_file_path = forms.CharField(label='波段合成输出路径')

    log_file = forms.CharField(label="日志文件", widget=forms.Textarea)


# 脚本与表单的映射表，提高 test() 函数的可读性和可维护性
SCRIPT_MAP = {
    '获取影像缩略图': {"form": "MyForm", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/getThumbnail.py"},
    '下载指数影像': {"form": "MyForm2", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/Download_NDVI.py"},
    '下载多光谱影像': {"form": "MyForm3", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/Download_IMGs.py"},
    '脚本测试': {"form": "MyForm4", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/ceshi.py"},
    '面积统计': {"form": "MyForm5", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/TabulateArea.py"},
    '长势监测（zzjg）': {"form": "MyForm6", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/Crop_monitoring_daemon.py"},
    '长势监测（全域）': {"form": "MyForm7", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/Crop_monitoring_daemon2.py"},
    '波段合成': {"form": "MyForm8", "script": "/data/fengyy/houmengfei_env/GEE/gee_project/Crop_monitoring/web/process_sentinel2_zip.py"},
}


class MyForm(forms.Form):
    # Data_source = forms.CharField(max_length=50, error_messages={'required': '请输入影像类型（S2_2A、 Landsat89）'})
    Data_source = forms.fields.ChoiceField(
        choices=(#('S2_3A', 'S2_3A'),
                 ('S2_2A', "S2_2A"),
                 ('S2_1C', 'S2_1C'),
                 ('Landsat89', "Landsat89"),
                 ),

        label="影像类型",
        initial=['S2_2A'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请输入影像类型（S2_3A, S2_2A、 Landsat89）'})
    # bands = forms.CharField(max_length=50, error_messages={'required': '请输入显示波段（RGB、NDVI）'})
    bands = forms.fields.ChoiceField(
        choices=(('RGB', "RGB"),
                 ('NDVI', "NDVI"),
                 ('S2_854', 'S2_854')),

        label="显示波段",
        initial=['NDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请输入显示波段（RGB、NDVI）'})
    start_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像开始时间  格式：yyyy-mm-dd'})
    # start_date = forms.DateField(label='日期', widget=forms.DateInput(attrs={'type':'date'}))
    end_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像截止时间  格式：yyyy-mm-dd'})
    mosaic_type = forms.fields.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MinNDVI', "MinNDVI"),
                 ('mosaic', "mosaic")),
        label="镶嵌方式",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择镶嵌方式'})
    years = forms.fields.MultipleChoiceField(
        choices=(('1', "1"),
                 ('0', "0"),
                 ('-1', "-1"),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),

        label="补全年份",
        # initial=[0],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请输入影像补全历史年, 不需要就只选 0'})
    qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划shp'})
    imgsDir = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入文件存放路径'})
    filename = forms.CharField(max_length=100, error_messages={'required': '缩略图名称（.png、 .jpg）'})
    # years = forms.CharField(max_length=50, error_messages={'required': '请输入影像补全历史年数 （0：不补全，1-5: 历史年数）'}

    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                  error_messages={'required': '请输入日志保存文件'})


class MyForm2(forms.Form):
    # Data_source = forms.CharField(max_length=50, error_messages={'required': '请输入影像类型（S2_2A、 Landsat89）'})
    Data_source = forms.fields.ChoiceField(
        choices=(('S2_2A', "S2_2A"),
                 ('S2_1C', "S2_1C"),
                 ('Landsat89', "Landsat89"),
                 ),

        label="影像类型",
        initial=['S2_2A'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请输入影像类型'})
    # nf = forms.CharField(max_length=50, error_messages={'required': '请输入监测年份'})
    # jcsj = forms.CharField(max_length=50, error_messages={'required': '请输入监测时间'})
    # qhdm = forms.CharField(max_length=50, error_messages={'required': '请输入区划代码'})
    start_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像开始时间  格式：yyyy-mm-dd'})
    end_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像截止时间  格式：yyyy-mm-dd'})
    mosaic_type = forms.fields.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MinNDVI', "MinNDVI"),
                 ('mosaic', "mosaic")),
        label="镶嵌方式",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择镶嵌方式'})
    qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划shp'})
    images_dir = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入影像分块下载路径'})
    mosaic_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入镶嵌影像路径'})
    zzjg = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入种植结构栅格, 文件存在就掩膜，不需要掩膜就输入 0 '})
    # years = forms.CharField(max_length=50, error_messages={'required': '请输入影像补全历史年数 （0：不补全，1-5: 历史年数）'})
    years = forms.fields.MultipleChoiceField(
        choices=(('1', "1"),
                 ('0', "0"),
                 ('-1', "-1"),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),

        label="补全年份",
        # initial=[0],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请输入影像补全历史年'})
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})
    Monitoring_type = forms.fields.MultipleChoiceField(
        choices=(('zs', "zs"),
                 ('zszd', "zszd"),
                 ('gcsf', "gcsf"),
                 ('gcyf', 'gcyf'),
                 ('cloud', 'cloud')),
        label="监测类型",
        # initial=[1],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请选择监测类型'}
    )


class MyForm3(forms.Form):
    # Data_source = forms.CharField(max_length=50, error_messages={'required': '请输入影像类型（L2A、L3A）'})
    Data_source = forms.fields.ChoiceField(
        choices=(('S2_3A', "S2_3A"),
                 ('S2_2A', "S2_2A"),
                 ('S2_1C', "S2_1C"),
                 ('Sentinel-1', "Sentinel-1"),
                 ('S1_GRD', "S1_GRD"),
                 ('Landsat89', "Landsat89"),
                 ),

        label="影像类型",
        initial=['S2_3A'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请输入影像类型'})
    # bands = forms.CharField(max_length=50, error_messages={'required': '请输入影像波段'})
    bands = forms.fields.ChoiceField(
        choices=(('S2_RGB', "S2_RGB"),
                 ('S2_854', "S2_854"),
                 ('S2_12_854', "S2_12_854"),
                 ('S2_RGB_NIR', "S2_RGB_NIR"),
                 ('S2_6', "S2_6"),
                 ('S2_6_NDVI', 'S2_6_NDVI'),
                 ('S2_8', 'S2_8'),
                 ('S2_8_NDVI', 'S2_8_NDVI'),
                 ('S2_10', 'S2_10'),
                 ('S2_10_NDVI', 'S2_10_NDVI'),
                 ('VV_VH', 'VV_VH'),
                 ('LD_RGB', 'LD_RGB'),
                 ('LD_4', 'LD_4'),
                 ('LD_6', 'LD_6'),
                 ('LD_all', 'LD_all')),

        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择影像波段'})
    cloud_filter = forms.CharField(max_length=50, error_messages={'required': '请输入影像云量'})
    start_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像开始时间  格式：yyyy-mm-dd'})
    end_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像截止时间  格式：yyyy-mm-dd'})
    mosaic_type = forms.fields.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MinNDVI', "MinNDVI"),
                 ('mosaic', "mosaic")),
        label="镶嵌方式",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择镶嵌方式'})
    qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                             error_messages={'required': '请输入统计区划shp'})
    years = forms.fields.MultipleChoiceField(
        choices=(('1', "1"),
                 ('0', "0"),
                 ('-1', "-1"),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),

        label="补全年份",
        # initial=[0],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请输入影像补全历史年, 不需要就只选 0'})
    images_dir = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                 error_messages={'required': '请输入影像分块下载路径'})
    mosaic_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                  error_messages={'required': '请输入镶嵌影像， 若不镶嵌 输入 0， 市级以上尽量不要镶嵌'})
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


class MyForm4(forms.Form):
    # image = forms.ImageField()
    nf = forms.CharField(max_length=20, error_messages={'required': '请输入监测年份'})
    # jcsj = forms.CharField(max_length=20, error_messages={'required': '请输入监测时间'})
    # end_date = forms.CharField(max_length=20, error_messages={'required': '请输入影像截止时间'})
    # qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划'})
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


class MyForm5(forms.Form):
    # image = forms.ImageField()
    nf = forms.CharField(max_length=20, error_messages={'required': '请输入监测年份'})
    jcsj = forms.CharField(max_length=20, error_messages={'required': '请输入监测时间'})
    zwdm = forms.CharField(max_length=20, error_messages={'required': '请输入作物代码'})
    zwmc = forms.CharField(max_length=20, error_messages={'required': '请输入作物名称'})
    reclass_tif = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入分类影像'})
    # class_num = forms.CharField(max_length=20, error_messages={'required': '请输入分类数量'})
    class_num = forms.fields.ChoiceField(
        choices=(('1', "1"),
                 ('2', "2"),
                 ('3', "3"),
                 ('4', "4"),
                 ('5', '5'),
                 ('10', '10'),
                 ('zzjg', 'zzjg'),
                 ),

        label="分类数量",
        # initial=[0],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请输入分类数量'})
    xyRes = forms.CharField(max_length=20, error_messages={'required': '请输入影像分辨率'})
    qh_shp = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划shp'})
    result_Dir = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                 error_messages={'required': '请输入统计结果路径'})
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


class MyForm6(forms.Form):
    # Data_source = forms.fields.ChoiceField(
    #     choices=(('S2_2A', "S2_2A"),
    #              ('Landsat89', "Landsat89"),
    #              ),
    #
    #     label="影像类型",
    #     initial=['S2_2A'],
    #     widget=forms.widgets.RadioSelect()
    #     , error_messages={'required': '请输入影像类型（S2_2A、 Landsat89）（Landsat89仅支持长势zs监测）'})
    nf = forms.CharField(max_length=50, error_messages={'required': '请输入监测年份  YYYY'})
    jcsj = forms.CharField(max_length=50, error_messages={'required': '请输入监测日期： YYYYMMDD  8位数字'})
    zwdm_zwmc = forms.CharField(max_length=50, error_messages={'required': '请输入作物信息，格式： zwdm:zwmc, 例：16:玉米, 如有多种作物分号相隔：zwdm:zwmc;zwdm1:zwmc1;zwdm2:zwmc2... 例：16:玉米;03水稻， 所有标点符号都是英文符号'})
    # zwmc = forms.CharField(max_length=20, error_messages={'required': '请输入作物名称'})
    qhdm = forms.CharField(max_length=50, error_messages={'required': '请输入区划代码'})

    start_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像开始时间  格式：yyyy-mm-dd'})
    end_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像截止时间  格式：yyyy-mm-dd'})

    mosaic_type = forms.fields.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MixNDVI', "MixNDVI"),
                 ('mosaic', "mosaic")
                 ),
        label="镶嵌方式",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择镶嵌方式'})
    # years = forms.CharField(max_length=50, error_messages={'required': '请输入影像补全历史年数 （0：不补全，1-5: 历史年数）'})
    years = forms.fields.MultipleChoiceField(
        choices=(('1', '1'),
                 ('0', '0'),
                 ('-1', '-1'),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),

        label="补全年数",
        initial=[0],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请输入影像补全历史年份, 不需要就只选 0'})

    qh_shp = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划shp'})
    IF_Statistical = forms.fields.ChoiceField(
        choices=(('Statistical_area', "Statistical_area"),
                 ('NO_Statistical', "NO_Statistical")
                 ),
        label="是否统计面积",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择是否统计面积'})
    zzjg = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入种植结构栅格, 多个种植结构栅格用分号隔开： zzjg1;zzjg2;zzjg3....'})
    images_dir = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入影像分块下载路径'})
    result_Dir = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                 error_messages={'required': '请输入监测结果路径'})

    Monitoring_type = forms.fields.MultipleChoiceField(
        choices=(('zs:3', "zs:3"),
                 ('zszd:10', "zszd:10"),
                 ('gcsf:5', "gcsf:5"),
                 ('gcyf:5', 'gcyf:5'),
                 ('cloud:1', 'cloud:1'),
                 ('bchjc:3', "bchjc:3")),
        label="监测类型",
        # initial=[1],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请选择监测类型'}
    )
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


class MyForm7(forms.Form):

    nf = forms.CharField(max_length=50, error_messages={'required': '请输入监测年份  YYYY'})
    jcsj = forms.CharField(max_length=50, error_messages={'required': '请输入监测日期： YYYYMMDD  8位数字'})
    zwdm_zwmc = forms.CharField(max_length=50, error_messages={'required': '请输入作物信息，格式： zwdm:zwmc, 例：16:玉米, 如有多种作物分号相隔：zwdm:zwmc;zwdm1:zwmc1;zwdm2:zwmc2... 例：16:玉米;03水稻， 所有标点符号都是英文符号'})
    # zwmc = forms.CharField(max_length=20, error_messages={'required': '请输入作物名称'})
    qhdm = forms.CharField(max_length=50, error_messages={'required': '请输入区划代码'})

    start_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像开始时间  格式：yyyy-mm-dd'})
    end_date = forms.CharField(max_length=50, error_messages={'required': '请输入影像截止时间  格式：yyyy-mm-dd'})

    mosaic_type = forms.fields.ChoiceField(
        choices=(('mean', "mean"),
                 ('MaxNDVI', "MaxNDVI"),
                 ('MixNDVI', "MixNDVI"),
                 ('mosaic', "mosaic")
                 ),
        label="镶嵌方式",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择镶嵌方式'})
    # years = forms.CharField(max_length=50, error_messages={'required': '请输入影像补全历史年数 （0：不补全，1-5: 历史年数）'})
    years = forms.fields.MultipleChoiceField(
        choices=(('1', '1'),
                 ('0', '0'),
                 ('-1', '-1'),
                 ('-2', '-2'),
                 ('-3', '-3'),
                 ),

        label="补全年数",
        initial=[0],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请输入影像补全历史年份, 不需要就只选 0'})

    qh_shp = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入统计区划shp'})

    IF_Statistical = forms.fields.ChoiceField(
        choices=(('Statistical_area', "Statistical_area"),
                 ('NO_Statistical', "NO_Statistical")
                 ),
        label="是否统计面积",
        # initial=['MaxNDVI'],
        widget=forms.widgets.RadioSelect()
        , error_messages={'required': '请选择是否统计面积'})

    zzjg = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入种植结构栅格, 多个种植结构栅格用分号隔开： zzjg1;zzjg2;zzjg3....'})
    images_dir = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}), error_messages={'required': '请输入影像分块下载路径'})
    result_Dir = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                 error_messages={'required': '请输入监测结果路径'})

    zzjg2 = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                           error_messages={'required': '请输入全区域栅格, 若不用区域栅格, 输入 0, 若全区域栅格只有一个，复制路径跟上面作物种植结构栅格数量保持一致'})


    Monitoring_type = forms.fields.MultipleChoiceField(
        choices=(('zs:3', "zs:3"),
                 ('zszd:10', "zszd:10"),
                 ('gcsf:5', "gcsf:5"),
                 ('gcyf:5', 'gcyf:5'),),
        label="监测类型",
        # initial=[1],
        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请选择监测类型'}
    )
    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})

class MyForm8(forms.Form):
    bands = forms.fields.MultipleChoiceField(
        choices=(('B01', "B01"), ('B02', "B02"), ('B03', "B03"), ('B04', "B04"), ('B05', "B05"),
                 ('B06', "B06"),('B07', "B07"),('B08', "B08"),('B8A', "B8A"),('B09', "B09"),('B11', "B11"),('B12', "B12"),),

        widget=forms.widgets.CheckboxSelectMultiple()
        , error_messages={'required': '请选择合成波段'})
    zip_path = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                 error_messages={'required': '请输入ZIP文件路径'})
    combine_file_path = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                                  error_messages={'required': '请输入波段合成影像输出路径'})

    log_file = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 2, 'cols': 80}),
                               error_messages={'required': '请输入日志保存文件'})


def get_form_class(form_name):
    """根据表单名称字符串获取对应的表单类"""
    form_classes = {
        "MyForm": MyForm, "MyForm2": MyForm2, "MyForm3": MyForm3,
        "MyForm4": MyForm4, "MyForm5": MyForm5, "MyForm6": MyForm6,
        "MyForm7": MyForm7, "MyForm8": MyForm8,
    }
    return form_classes.get(form_name)
def Iget_form_class(form_name):
    """根据表单名称字符串获取对应的表单类"""
    Iform_classes = {
        "MyForm": IMyForm, "MyForm2": IMyForm2, "MyForm3": IMyForm3,
        "MyForm4": IMyForm4, "MyForm5": IMyForm5, "MyForm6": IMyForm6,
        "MyForm7": IMyForm7, "MyForm8": IMyForm8,
    }
    return Iform_classes.get(form_name)

task_results = {'id': None, 'last_clicked_button': None}
cancel_events = {}


def test(request):
    show_button = False
    button_list = list(SCRIPT_MAP.keys())
    button_list = ['button1', 'button2', 'button3', 'button4', 'button5']
    if request.method == 'POST':
        show_button = True
        last_clicked_button = task_results['last_clicked_button']
        # print(request.POST)
        # print(request.POST.get('submitted_button'))

        if request.POST.get('last_clicked_button'):
            submitted_button = request.POST.get('last_clicked_button')
        else:
            submitted_button = last_clicked_button
        # print('1233', submitted_button)
        task_results['last_clicked_button'] = submitted_button

        # 根据映射表获取配置
        config = SCRIPT_MAP[submitted_button]
        FormClass = get_form_class(config["form"])
        run_script = config["script"]

        if not FormClass:
            return JsonResponse({'status': 'error', 'message': f'未找到表单类: {config["form"]}'}, status=500)
        form = FormClass(request.POST)

        print('last_clicked_button', task_results['last_clicked_button'])
        task_id_temp = task_results['id']
        # form = MyForm(request.POST)
        # print(form)
        # print(form.is_valid())

        if form.is_valid():
            # print(request.POST)
            print(form.cleaned_data)
            # selected_interests = form.cleaned_data['Monitoring_type']
            # print(selected_interests)
            logfile = form.cleaned_data['log_file']
            if not logfile.endswith('.log'):
                logfile = logfile + '.log'
            # print(form.cleaned_data)
            json_data = json.dumps(form.cleaned_data)
            # print(json_data)
            if task_id_temp is None:
                task_id = str(uuid.uuid4())
            else:
                task_id = task_id_temp
            task_results['id'] = task_id


            def run_script_in_thread(task_id):
                try:
                    if cancel_events.get(task_id, threading.Event()).is_set():
                        task_results[task_id] = {'status': 'cancelled', 'output': None}
                        return

                    # time.sleep(5)
                    print(run_script)
                    # process = subprocess.Popen([r"/data/fengyy/houmengfei_env/GEE/gee_env_env/bin/python3.9", run_script] + [json_data],
                    #                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    result = subprocess.run([r"/data/fengyy/houmengfei_env/GEE/gee_env_env/bin/python3.9", run_script],
                                            input=json_data, capture_output=True, text=True, check=True, encoding='utf-8')
                    # process_id = process.pid
                    task_results[task_id] = {'status': 'completed', 'output': result.stdout}

                    task_results['id'] = None
                except subprocess.CalledProcessError as e:
                    task_results[task_id] = {'status': 'error', 'error': e.stderr}
                    task_results['id'] = None
                except Exception as e:
                    task_results[task_id] = {'status': 'error', 'error': str(e)}
                    task_results['id'] = None
                finally:
                    # Mark the task as completed regardless of success or failure
                    task_results[task_id]['finished'] = True
                    # cancel_events.pop(task_id, None)
            # print(task_results)
            # print(task_id)

            # cancel_events[task_id] = threading.Event()
            print('task_idtask_idtask_idtask_id', task_id)
            thread = threading.Thread(target=run_script_in_thread, args=(task_id,))
            thread.start()

            return JsonResponse({'task_id': task_id, 'submitted_button': submitted_button, 'log_file': logfile})
            # return JsonResponse({'status': 'completed', 'output': task_results[task_id]['output']})
        else:
            task_results['id'] = None
            print('14231')
            # return JsonResponse({'form': form,'show_button': show_button})
            return render(request, 'test_app/Crop_monitoring.html', {'form': form, 'show_button': show_button, 'submitted_button': submitted_button})
    else:
        form = forms.Form()
        print(form)
    return render(request, 'test_app/Crop_monitoring.html', {'form': form})


def test_new(request):

    if request.method == 'POST':
        # print(request.POST)
        submitted_button = request.POST.get('last_clicked_button') or \
                           request.session.get('last_clicked_button', '脚本测试')
        print(request.POST.get('last_clicked_button'))
        show_button = True
        action_type = request.POST.get('action_type')  # 默认是运行
        request.session['last_clicked_button'] = submitted_button

        # 获取对应配置
        config = SCRIPT_MAP.get(submitted_button)
        FormClass = Iget_form_class(config["form"])
        form = FormClass(request.POST)
        run_script = config["script"]
        # if not config:
        #     return JsonResponse({'status': 'error', 'message': '未找到任务配置'}, status=404)
        python_executable = r"/data/fengyy/houmengfei_env/GEE/gee_env_env/bin/python3.9"
        if action_type == 'switch':
            # 根据映射表获取配置
            # config = SCRIPT_MAP[submitted_button]
            # FormClass = Iget_form_class(config["form"])
            # run_script = config["script"]

            if not FormClass:
                return JsonResponse({'status': 'error', 'message': f'未找到表单类: {config["form"]}'}, status=500)
            form = FormClass(request.POST)

            # 检查是否是 AJAX 请求 (通过自定义 Header 或 Query Param)
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                # 只渲染表单部分的 HTML 片段
                html = render_to_string('test_app/form_fragment.html', {
                    'form': form,
                    'submitted_button': submitted_button
                }, request=request)
                return JsonResponse({'html': html, 'task_name': submitted_button})

        if action_type == 'run':
            submitted_button = request.POST.get('last_clicked_button') or \
                               request.session.get('last_clicked_button', '脚本测试')
            print(request.POST)
            print(FormClass)
            print(form.is_valid())
            if form.is_valid():
                print(form.cleaned_data)
                task_id_temp = task_results['id']
                if task_id_temp is None:
                    task_id = str(uuid.uuid4())
                else:
                    task_id = task_id_temp
                # 1. 获取校验后的参数
                task_params = form.cleaned_data
                print(task_params)
                json_data_str = json.dumps(form.cleaned_data)
                # 2. 将任务信息保存至数据库 (db.sqlite3)
                try:
                    task_record = ScriptTask.objects.create(
                        task_type=submitted_button,  # 脚本名称
                        params=task_params,  # 详细参数 (JSONField)
                        log_path=task_params.get('log_file', ''),  # 日志路径
                        status='running'  # 初始状态设定为运行中
                    )
                    task_id = str(task_record.id)
                    # 使用 subprocess.run 执行脚本
                    # result = subprocess.run(
                    #     [python_executable, run_script],
                    #     input=json_data_str,
                    #     capture_output=True,
                    #     text=True,
                    #     check=True,
                    #     encoding='utf-8'
                    # )
                    proc = subprocess.Popen(
                        [python_executable, run_script],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL,  # 脚本内部已写日志，这里丢弃 stdout 防止阻塞
                        stderr=subprocess.DEVNULL,

                        text=True,
                        encoding='utf-8',
                        start_new_session=True  # 使子进程脱离父进程独立运行
                    )

                    # 写入参数后立即“撒手”，不再等待
                    if proc.stdin:
                        proc.stdin.write(json_data_str)
                        proc.stdin.flush()
                        proc.stdin.close()
                    print('task_idtask_idtask_idtask_idtask_id', task_id)

                    task_record.pid = proc.pid
                    task_record.status = 'running'
                    task_record.save()
                    return JsonResponse({
                        'status': 'running',
                        'task_id': task_record.id,
                        'pid': task_record.pid,
                        'message': '任务已提交至后台处理'
                    })

                except Exception as e:
                    # 其他系统级错误
                    task_record.status = 'error'
                    task_record.result_message = str(e)
                    task_record.save()
                    return JsonResponse({
                        'status': 'error',
                        'message': f'系统异常: {str(e)}'
                    }, status=500)
            else:
                # 关键修复：当表单校验失败时，也必须返回 JsonResponse 供前端 .then() 解析
                print("校验失败！错误详情：", form.errors.as_json())  # 重点：查看报错
                errors = {field: error_list[0] for field, error_list in form.errors.items()}
                return JsonResponse({
                    'status': 'error',
                    'message': '参数校验失败，请检查输入',
                    'errors': errors
                }, status=400)

    else:
        form = forms.Form()
    return render(request, 'test_app/task_manager.html', {'form': form})


def check_script_status(request):

    task_id = request.GET.get('task_id')
    log_file = request.GET.get('log_file')

    try:
        if os.path.exists(log_file):

            with open(log_file, 'r', encoding='utf-8', errors='replace') as f:
                log_content = f.read()
                log_content = re.sub(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]', '', log_content)
        else:
            log_content = None
        if task_id in task_results:
            task_results[task_id]['log_content'] = log_content
            print(task_results[task_id])
            return JsonResponse(task_results[task_id])
        else:
            return JsonResponse({'status': 'pending', 'log_content': log_content})
    except Exception as e:  # 捕获所有异常

        return JsonResponse({'status': 'error', 'message': str(e)})


def stop_script_in_thread(request):
    """
    停止正在运行的脚本任务
    """
    task_id = request.GET.get('task_id')

    if not task_id:
        return JsonResponse({
            'status': 'error',
            'message': '缺少任务 ID'
        }, status=400)

    try:
        # 1. 查找数据库记录
        try:
            task = ScriptTask.objects.get(id=task_id)
        except ScriptTask.DoesNotExist:
            return JsonResponse({
                'status': 'error',
                'message': f'找不到 ID 为 {task_id} 的任务记录'
            }, status=404)

        # 2. 检查任务状态
        if task.status != 'running':
            return JsonResponse({
                'status': 'error',
                'message': f'任务当前状态为 {task.get_status_display()}，无需停止'
            })
        os.killpg(task.pid, signal.SIGTERM)
        # 更新数据库状态
        task.status = 'stopped'
        task.result_message = "用户手动停止了任务及其所有子进程。"
        task.save()

        return JsonResponse({'status': task.status, 'message': task.result_message})

    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'服务器内部错误: {str(e)}'
        }, status=500)


def get_task_status(request):
    """
    获取指定任务的实时状态和日志内容
    对应前端轮询请求: /get_task_status/?task_id=xxx
    """
    print(request)
    task_id = request.GET.get('task_id')
    print('task_id', task_id)
    if not task_id:
        return JsonResponse({'status': 'error', 'message': '缺少 task_id 参数'}, status=400)

    try:
        # 从数据库查询任务记录
        task = ScriptTask.objects.get(id=task_id)

        log_content = ""
        # 如果任务记录了日志路径，尝试读取文件内容
        if task.log_path and os.path.exists(task.log_path):
            try:
                with open(task.log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    # 读取最后 2000 个字符，防止日志过大导致前端卡顿
                    # f.seek(0, os.SEEK_END)
                    # file_size = f.tell()
                    # max_read = 10000  # 最大读取字节数
                    # f.seek(max(0, file_size - max_read))
                    log_content = f.read()
            except Exception as e:
                log_content = f"读取日志文件失败: {str(e)}"
        else:
            log_content = "暂无日志输出或日志文件不存在..."

        # 返回状态和内容
        return JsonResponse({
            'status': task.status,  # running, success, error
            'log_content': log_content,  # 实时日志文本
            'task_type': task.task_type
        })

    except ScriptTask.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': '找不到该任务记录'}, status=404)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


def get_task_log(request):
    """
    根据任务 ID 获取对应的日志文件内容
    """
    print(request)
    task_id = request.GET.get('task_id')
    print(task_id)
    try:
        # 1. 获取数据库记录
        try:
            task = ScriptTask.objects.get(id=task_id)
        except ScriptTask.DoesNotExist:
            return JsonResponse({
                'status': 'error',
                'message': f'未找到 ID 为 {task_id} 的任务记录'
            }, status=404)

        log_path = task.log_path

        # 2. 检查日志路径是否存在
        if not log_path:
            return JsonResponse({
                'status': 'success',
                'log_content': '[系统提示] 该任务未关联任何日志路径。',
                'task_status': task.status
            })

        if not os.path.exists(log_path):
            return JsonResponse({
                'status': 'success',
                'log_content': f'[系统提示] 日志文件不存在或已被物理删除: \n路径: {log_path}',
                'task_status': task.status
            })

        # 3. 读取日志内容 (添加异常处理防止编码错误)
        try:
            # 建议仅读取最后一部分内容以防日志过大导致浏览器崩溃 (例如读取最后 1000 行)
            # 这里演示简单读取全部，若日志极大请考虑使用 tail 逻辑
            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                # 如果文件非常大，可以考虑只读取最后 50KB
                # f.seek(0, os.SEEK_END)
                # size = f.tell()
                # f.seek(max(0, size - 51200))
                log_content = f.read()

        except Exception as read_err:
            return JsonResponse({
                'status': 'error',
                'message': f'读取文件时出错: {str(read_err)}'
            }, status=500)

        # 4. 返回 JSON 数据
        return JsonResponse({
            'status': 'success',
            'task_id': task.id,
            'task_type': task.task_type,
            'task_status': task.status,
            'log_content': log_content or '[系统提示] 日志文件目前为空。',
            'last_modified': os.path.getmtime(log_path)
        })

    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'服务器内部错误: {str(e)}'
        }, status=500)


def get_recent_tasks(request):
    """
    获取最近的任务执行记录
    对应前端 fetch('/get_recent_tasks/')
    """
    try:
        # 1. 获取最近的 15 条记录
        # order_by('-created_at') 确保最新生成的任务排在最前面
        tasks_queryset = ScriptTask.objects.all().order_by('-created_at')[:15]

        task_list = []
        for task in tasks_queryset:
            # 2. 格式化数据以符合前端 index.html 的渲染要求
            task_list.append({
                'id': task.id,
                'task_type': task.task_type,  # 前端显示的任务标题
                'status': task.status,  # 状态：running, success, error
                'time': localtime(task.created_at).strftime('%Y-%m-%d %H:%M:%S'),  # 本地化时间
                'params': task.params,  # 关键：用于“回填参数”的字典数据
                'log_path': task.log_path,  # 日志路径
                'created_at': task.created_at.isoformat()  # 备用时间格式
            })

        # 3. 返回 JSON 数组
        # safe=False 是因为我们返回的是一个 List 而不是 Dict
        return JsonResponse(task_list, safe=False)

    except Exception as e:
        # 4. 异常处理：如果数据库查询报错，返回 500
        print(f"获取任务历史失败: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': '获取任务历史失败，请检查数据库连接'
        }, status=500)
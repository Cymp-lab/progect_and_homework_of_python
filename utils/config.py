# -*- coding: utf-8 -*-
"""配置读取：业务参数来自 config.json，密钥来自环境变量或 .env。

密钥永远不进代码、不进数据库。提交作业时只提交 .env.example。
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, 'config.json')

DEFAULTS = {
    'face_threshold': 90,      # 相似度 >= 此值，直接放行
    'mid_threshold': 85,       # 介于 mid 与 face 之间，需补验手机尾号
    'overtime_hours': 24,      # 入库多久算超时
    'expire_hours': 72,        # 入库多久算过期
    'proxy_ttl_minutes': 10,   # 代取授权码有效期
    'max_fail_times': 3,       # 连续失败次数上限
    'lock_minutes': 5,         # 超限后锁定分钟数
    'station_name': '智递驿站·阳光社区站',
}

# 加载 .env（没装 python-dotenv 也不影响运行）
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, '.env'))
except Exception:
    pass


def load():
    """读取 config.json，缺失的键用默认值补齐。"""
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                cfg.update(json.load(f))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save(patch):
    """合并写入 config.json。"""
    cfg = load()
    cfg.update(patch)
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


def get(key, default=None):
    return load().get(key, default)


SERVICES = ('face', 'ocr', 'speech')


def credentials(kind=None):
    """读取百度三要素，缺任何一个都视为未配置。

    kind 指定服务时（face / ocr / speech），优先读该服务专属变量
    （如 FACE_APP_ID），没有则回退到通用的 BAIDU_* 变量。
    """
    if kind:
        prefix = f'{str(kind).upper()}_'
        app_id = (os.getenv(prefix + 'APP_ID', '').strip()
                  or os.getenv('BAIDU_APP_ID', '').strip())
        api_key = (os.getenv(prefix + 'API_KEY', '').strip()
                   or os.getenv('BAIDU_API_KEY', '').strip())
        secret_key = (os.getenv(prefix + 'SECRET_KEY', '').strip()
                      or os.getenv('BAIDU_SECRET_KEY', '').strip())
    else:
        app_id = os.getenv('BAIDU_APP_ID', '').strip()
        api_key = os.getenv('BAIDU_API_KEY', '').strip()
        secret_key = os.getenv('BAIDU_SECRET_KEY', '').strip()
    return {'app_id': app_id, 'api_key': api_key, 'secret_key': secret_key}


def has_credentials(kind=None):
    return all(credentials(kind).values())

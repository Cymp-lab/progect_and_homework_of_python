# -*- coding: utf-8 -*-
"""百度 AI 客户端管理。

人脸 / OCR / 语音可以使用各自独立的应用密钥（FACE_*、OCR_*、SPEECH_*），
进程内按服务缓存客户端。某个服务没有配置密钥时，该服务单独降级为演示模式。
"""

import threading

from utils import config
from utils.logger import log

_lock = threading.Lock()
_cache = {}


def mock_mode(kind=None):
    """某个服务未配置密钥 = 该服务走演示模式；不传 kind 时全部未配置才算演示。"""
    if kind:
        return not config.has_credentials(kind)
    return not any(config.has_credentials(k) for k in config.SERVICES)


def credential_status():
    """返回每个服务是否已配置密钥，供界面展示。"""
    return {k: config.has_credentials(k) for k in config.SERVICES}


def _build(kind):
    from aip import AipFace, AipOcr, AipSpeech
    c = config.credentials(kind)
    cls = {'face': AipFace, 'ocr': AipOcr, 'speech': AipSpeech}[kind]
    return cls(c['app_id'], c['api_key'], c['secret_key'])


def get(kind):
    """取客户端实例；失败返回 None，调用方负责降级。"""
    if mock_mode(kind):
        return None
    with _lock:
        if kind not in _cache:
            try:
                _cache[kind] = _build(kind)
                log.info('百度 AI 客户端已创建：%s', kind)
            except ImportError:
                log.error('未安装 baidu-aip，请执行 pip install baidu-aip')
                return None
            except Exception as exc:
                log.error('创建 %s 客户端失败：%s', kind, exc)
                return None
        return _cache[kind]


ERROR_HINTS = {
    17: '每日请求量已达上限',
    18: 'QPS 超限，请降低调用频率',
    19: '请求总量超限',
    110: 'Access Token 失效，请检查密钥',
    111: 'Access Token 过期，请检查密钥',
    216015: '人脸库为空或参数有误',
    222202: '图片中未检测到人脸',
    222207: '没有匹配到已登记的人脸；刚登记的人脸约需 30 秒同步，请稍后再试',
    223111: '人脸库中未找到匹配用户',
}


def explain(error_code, error_msg=''):
    """把百度错误码翻译成人能看懂的话。"""
    try:
        code = int(error_code)
    except (TypeError, ValueError):
        return error_msg or '识别服务返回未知错误'
    return f"{ERROR_HINTS.get(code, error_msg or '识别服务异常')}（错误码 {code}）"

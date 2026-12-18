# -*- coding: utf-8 -*-
"""文字识别封装：运单照片 -> 运单号 + 手机尾号 + 快递公司。"""

import random

from services import baidu_client
from services.face_service import to_jpeg
from utils import validators
from utils.logger import log

COMPANY_BY_PREFIX = {
    'SF': '顺丰速运', 'YT': '圆通速递', 'ZTO': '中通快递', 'JD': '京东物流',
    'EMS': '中国邮政', 'YD': '韵达快递', 'STO': '申通快递', 'JT': '极兔速递',
    'DBL': '德邦快递',
}


def guess_company(tracking_no):
    up = str(tracking_no or '').upper()
    for prefix in sorted(COMPANY_BY_PREFIX, key=len, reverse=True):
        if up.startswith(prefix):
            return COMPANY_BY_PREFIX[prefix]
    return ''


def _pick_word(items):
    """从 [{'word': 'x'}] 或 {'word': 'x'} 里取第一个非空字符串。"""
    if isinstance(items, dict):
        items = [items]
    for item in items or []:
        if isinstance(item, dict):
            word = str(item.get('word', '')).strip()
            if word:
                return word
    return ''


def _parse_waybill_result(res):
    """解析快递面单专用接口的结构化结果。"""
    rows = res.get('words_result') or []
    if isinstance(rows, dict):
        rows = [rows]
    tracking = phone = ''
    parts = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        tracking = tracking or _pick_word(row.get('waybill_number'))
        phone = phone or _pick_word(row.get('recipient_phone'))
        for key in ('waybill_number', 'recipient_name', 'recipient_phone',
                    'recipient_addr', 'sender_name', 'sender_addr', 'sender_phone'):
            word = _pick_word(row.get(key))
            if word:
                parts.append(word)
    digits = ''.join(ch for ch in phone if ch.isdigit())
    tail = digits[-4:] if len(digits) >= 4 else ''
    return tracking.upper(), tail, '\n'.join(parts)


def _parse_words_result(res):
    words = res.get('words_result') or []
    if isinstance(words, dict):
        words = [words]
    return '\n'.join(str(w.get('words', '')) for w in words if isinstance(w, dict))


def extract_waybill(img):
    """识别运单。返回 ok / tracking_no / phone_tail / company / raw_text。"""
    if img is None:
        return {'ok': False, 'message': '没有拿到运单照片'}

    if baidu_client.mock_mode('ocr'):
        fake = ''.join(random.choices('0123456789', k=10))
        tracking = f'DEMO{fake}'
        return {
            'ok': True, 'tracking_no': tracking, 'phone_tail': '',
            'company': '演示快递', 'raw_text': '（演示模式：未调用百度 OCR，运单号为模拟生成）',
            'mock': True, 'message': '演示模式：已生成模拟运单号，请按实际修改',
        }

    client = baidu_client.get('ocr')
    if client is None:
        return {'ok': False, 'message': 'OCR 客户端不可用，请检查依赖与密钥'}

    try:
        data = to_jpeg(img)
    except Exception as exc:
        return {'ok': False, 'message': f'图片无法解析：{exc}'}

    errors = []

    # 1) 快递面单专用接口：返回结构化字段，最准
    waybill = getattr(client, 'waybill', None)
    if callable(waybill):
        try:
            res = waybill(data)
        except Exception as exc:
            log.warning('OCR waybill 调用异常：%s', exc)
            res = None
        if res:
            if res.get('error_code') not in (0, None):
                errors.append('面单识别：' + baidu_client.explain(
                    res.get('error_code'), res.get('error_msg')))
            else:
                tracking, tail, raw = _parse_waybill_result(res)
                if tracking:
                    return {
                        'ok': True,
                        'tracking_no': tracking,
                        'phone_tail': tail,
                        'company': guess_company(tracking),
                        'raw_text': raw,
                        'message': '识别完成，请核对后确认入库',
                    }
                # 没认到运单号，继续用通用识别兜底

    # 2) 通用文字识别：把整段文本交给正则解析
    basic = getattr(client, 'basicGeneral', None)
    if callable(basic):
        try:
            res = basic(data)
        except Exception as exc:
            log.warning('OCR basicGeneral 调用异常：%s', exc)
            res = None
        if res:
            if res.get('error_code') not in (0, None):
                errors.append('通用识别：' + baidu_client.explain(
                    res.get('error_code'), res.get('error_msg')))
            else:
                raw = _parse_words_result(res)
                fields = validators.extract_waybill_fields(raw)
                if fields['tracking_no']:
                    return {
                        'ok': True,
                        'tracking_no': fields['tracking_no'],
                        'phone_tail': fields['phone_tail'],
                        'company': guess_company(fields['tracking_no']),
                        'raw_text': raw,
                        'message': '识别完成，请核对后确认入库',
                    }
                return {'ok': False, 'raw_text': raw,
                        'message': '没认出运单号，请手动填写后再入库'}

    if errors:
        return {'ok': False, 'message': '；'.join(errors)}
    return {'ok': False, 'message': '识别服务没有响应，请手动填写'}

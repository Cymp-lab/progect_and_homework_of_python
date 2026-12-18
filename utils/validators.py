# -*- coding: utf-8 -*-
"""字段校验与编码生成。"""

import random
import re

PHONE_RE = re.compile(r'^1[3-9]\d{9}$')
TRACKING_RE = re.compile(r'^[A-Za-z0-9]{8,25}$')
SHELF_ROWS = ['A', 'B', 'C', 'D', 'E', 'F']
SHELF_LEVELS = 6


def is_phone(s):
    return bool(PHONE_RE.match(str(s or '').strip()))


def is_tracking(s):
    return bool(TRACKING_RE.match(str(s or '').strip()))


def phone_tail(phone, n=4):
    s = str(phone or '').strip()
    return s[-n:] if len(s) >= n else s


def mask_phone(phone):
    s = str(phone or '')
    return s[:3] + '****' + s[-4:] if len(s) >= 7 else s


def gen_pickup_code(exists):
    """生成 6 位数字取件码，exists 是判断重复的回调。"""
    for _ in range(50):
        code = ''.join(random.choices('0123456789', k=6))
        if not exists(code):
            return code
    # 极端情况下退化为时间戳后 6 位
    import time
    return str(int(time.time() * 1000))[-6:]


def gen_auth_code():
    return ''.join(random.choices('0123456789', k=6))


def shelf_for(tracking_no):
    """按运单号把包裹分散到 A1—F6 货架，同一个运单号总落同一格。"""
    h = 0
    for ch in str(tracking_no):
        h = (h * 131 + ord(ch)) % 100003
    row = SHELF_ROWS[h % len(SHELF_ROWS)]
    level = h // len(SHELF_ROWS) % SHELF_LEVELS + 1
    return f'{row}{level}'


def extract_waybill_fields(text):
    """从 OCR 文本里提取运单号与手机号后四位。

    先用通用文字识别的整段文本兜底，比纯正则更鲁棒：
    找连续 8 位以上的字母数字串作为运单号候选，找 11 位手机号取其尾四位。
    """
    text = str(text or '')
    phone_tail_val = ''
    m = re.search(r'1[3-9]\d{9}', text)
    if m:
        phone_tail_val = m.group(0)[-4:]

    tracking = ''
    candidates = re.findall(r'[A-Za-z0-9]{8,25}', text)
    # 优先选含字母且长度在 10—20 之间的，其次选纯数字长串
    lettered = [c for c in candidates if re.search(r'[A-Za-z]', c) and 10 <= len(c) <= 20]
    digits = [c for c in candidates if c.isdigit() and 10 <= len(c) <= 20]
    if lettered:
        tracking = lettered[0]
    elif digits:
        tracking = digits[0]
    elif candidates:
        tracking = candidates[0]

    return {'tracking_no': tracking.upper(), 'phone_tail': phone_tail_val}

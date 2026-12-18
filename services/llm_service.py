# -*- coding: utf-8 -*-
"""大模型助手：DeepSeek / OpenAI 兼容接口 + 只读工具调用。

设计原则：
- 没有配置 LLM_API_KEY 时返回 None，由调用方回退到关键词规则，保证演示不中断
- 只提供查询类工具，不允许大模型修改取件状态等业务数据
- 不把人脸图片、密钥、完整手机号发给模型
"""

import json
import os

import httpx

from services import parcel_service
from utils import config
from utils.logger import log
from utils.timeutil import hours_since, humanize_hours

DEFAULT_BASE_URL = 'https://api.deepseek.com/v1'
DEFAULT_MODEL = 'deepseek-chat'


def _cfg():
    return {
        'api_key': os.getenv('LLM_API_KEY', '').strip(),
        'base_url': (os.getenv('LLM_BASE_URL', '').strip() or DEFAULT_BASE_URL).rstrip('/'),
        'model': (os.getenv('LLM_MODEL', '').strip() or DEFAULT_MODEL),
        'timeout': float(os.getenv('LLM_TIMEOUT', '30') or 30),
    }


def available():
    return bool(_cfg()['api_key'])


def status_text():
    cfg = _cfg()
    if cfg['api_key']:
        return f'已接入大模型：`{cfg["model"]}`（只读查询）'
    return ('未配置大模型密钥，当前使用规则问答。'
            '在项目根目录 `.env` 里填写 `LLM_API_KEY` 后重启即可启用。')


# ------------------------------------------------------------------ 工具定义
TOOLS = [
    {
        'type': 'function',
        'function': {
            'name': 'query_parcels',
            'description': '按居民姓名查询他/她当前的待取包裹，返回件数、货架和已存放时长。',
            'parameters': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string', 'description': '居民姓名，例如 张伟'},
                },
                'required': ['name'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'station_overview',
            'description': '查询驿站整体数据：今日取件数、待取数、超时数、今日代取数、在册居民数。',
            'parameters': {'type': 'object', 'properties': {}},
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'overtime_parcels',
            'description': '查询当前已超时的包裹清单（入库超过 24 小时未取）。',
            'parameters': {'type': 'object', 'properties': {}},
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'lookup_pickup',
            'description': '用取件码和手机号后四位查询包裹的位置与状态。只查询，不会执行取件。',
            'parameters': {
                'type': 'object',
                'properties': {
                    'code': {'type': 'string', 'description': '6 位取件码'},
                    'phone_tail': {'type': 'string', 'description': '手机号后四位'},
                },
                'required': ['code', 'phone_tail'],
            },
        },
    },
    {
        'type': 'function',
        'function': {
            'name': 'station_rules',
            'description': '查询驿站业务规则：超时/过期时间、代取授权、刷脸阈值、取件方式、隐私说明。',
            'parameters': {'type': 'object', 'properties': {}},
        },
    },
]


# ------------------------------------------------------------------ 工具执行
def _query_parcels(args):
    name = str(args.get('name') or '').strip()
    if not name:
        return {'found': False, 'message': '请提供居民姓名'}

    persons = parcel_service.list_persons()
    matches = [p for p in persons if name in p['name'] or p['name'] in name]
    # 精确同名优先
    exact = [p for p in matches if p['name'] == name]
    if exact:
        matches = exact
    if not matches:
        return {'found': False, 'message': f'没有找到叫「{name}」的居民'}

    out = []
    for p in matches[:3]:
        parcels = parcel_service.parcels_of(p['id'])
        out.append({
            'name': p['name'],
            'building': p['building'] or '未填楼栋',
            'count': len(parcels),
            'parcels': [
                {
                    'tracking_no': x['tracking_no'],
                    'shelf_no': x['shelf_no'],
                    'status': x['status'],
                    'stored_for': humanize_hours(hours_since(x['in_time'])),
                }
                for x in parcels
            ],
        })
    return {'found': True, 'persons': out}


def _station_overview(_args):
    s = parcel_service.stats()
    return {
        'today_pickups': s.get('total_today', 0),
        'pending': s.get('pending', 0),
        'overtime': s.get('overtime', 0),
        'proxy_today': s.get('proxy_today', 0),
        'proxy_ratio': s.get('proxy_ratio', 0),
        'persons': s.get('persons', 0),
    }


def _overtime_parcels(_args):
    rows = parcel_service.overtime_list()
    return {
        'count': len(rows),
        'items': [
            {
                'tracking_no': r['tracking_no'],
                'name': r['name'],
                'shelf_no': r['shelf_no'],
                'stored_for': humanize_hours(r['age_hours']),
            }
            for r in rows[:10]
        ],
    }


def _lookup_pickup(args):
    code = str(args.get('code') or '').strip()
    tail = str(args.get('phone_tail') or '').strip()
    if not code or not tail:
        return {'found': False, 'message': '需要取件码和手机号后四位'}
    parcel, err = parcel_service.find_by_code(code, tail)
    if not parcel:
        return {'found': False, 'message': err}
    return {
        'found': True,
        'tracking_no': parcel['tracking_no'],
        'shelf_no': parcel['shelf_no'],
        'status': parcel['status'],
        'receiver': parcel.get('receiver_name', ''),
    }


def _station_rules(_args):
    cfg = config.load()
    return {
        'overtime': f"入库超过 {cfg.get('overtime_hours', 24)} 小时标记为超时",
        'expire': f"超过 {cfg.get('expire_hours', 72)} 小时标记为过期，不能取件",
        'proxy': f"代取授权码 {cfg.get('proxy_ttl_minutes', 10)} 分钟内有效，只能使用一次",
        'face': (f"刷脸相似度 ≥{cfg.get('face_threshold', 90)} 直接放行；"
                 f"{cfg.get('mid_threshold', 85)}—{cfg.get('face_threshold', 90)} "
                 '之间需要补验手机号后四位'),
        'pickup': '也可以使用取件码 + 手机号后四位，在「取件码」页取件',
        'privacy': '系统只保存百度返回的 face_token，不保存人脸原图',
    }


_EXECUTORS = {
    'query_parcels': _query_parcels,
    'station_overview': _station_overview,
    'overtime_parcels': _overtime_parcels,
    'lookup_pickup': _lookup_pickup,
    'station_rules': _station_rules,
}


def execute_tool(name, args=None):
    """执行只读工具；任何异常都转成可读错误，不抛给模型。"""
    fn = _EXECUTORS.get(name)
    if not fn:
        return {'error': f'未知工具：{name}'}
    try:
        return fn(args or {})
    except Exception as exc:
        log.exception('大模型工具执行失败：%s', name)
        return {'error': f'查询失败：{exc}'}


# ------------------------------------------------------------------ 对话
def _system_prompt():
    cfg = config.load()
    return (
        f'你是「{cfg.get("station_name", "智递驿站")}」的社区快递助手，为居民和驿站工作人员服务。\n'
        '要求：\n'
        '1. 回答简短、口语化，适合语音播报，通常 2—4 句话；不要使用表格。\n'
        '2. 涉及包裹、超时、货架、取件码、业务规则时，必须先调用工具查询真实数据，'
        '绝对不能编造运单号、货架号或数量。\n'
        '3. 你只能查询，不能替用户取件或修改任何数据；需要取件时，引导用户去'
        '「刷脸取件」或「取件码」页面。\n'
        '4. 不要输出完整手机号，最多显示后四位；不要提及密钥、face_token 等技术细节。\n'
        '5. 用户没说姓名时，先礼貌询问姓名。与快递取件无关的问题，礼貌说明你只负责驿站业务。\n'
    )


def _request(messages):
    cfg = _cfg()
    resp = httpx.post(
        cfg['base_url'] + '/chat/completions',
        headers={
            'Authorization': f'Bearer {cfg["api_key"]}',
            'Content-Type': 'application/json',
        },
        json={
            'model': cfg['model'],
            'messages': messages,
            'tools': TOOLS,
            'tool_choice': 'auto',
            'temperature': 0.3,
            'max_tokens': 600,
        },
        timeout=cfg['timeout'],
    )
    resp.raise_for_status()
    return resp.json()


def ask(text, history=None):
    """问大模型。返回回答字符串；未配置或调用失败返回 None（调用方回退规则）。"""
    text = str(text or '').strip()
    if not text or not available():
        return None

    messages = [{'role': 'system', 'content': _system_prompt()}]
    for item in history or []:
        role = item.get('role') if isinstance(item, dict) else None
        content = item.get('content') if isinstance(item, dict) else None
        if role in ('user', 'assistant') and content:
            messages.append({'role': role, 'content': str(content)})
    messages.append({'role': 'user', 'content': text})

    try:
        for _ in range(4):  # 最多 4 轮工具调用
            data = _request(messages)
            choices = data.get('choices') or []
            msg = (choices[0].get('message') if choices else {}) or {}
            tool_calls = msg.get('tool_calls') or []

            if not tool_calls:
                answer = str(msg.get('content') or '').strip()
                return answer or None

            messages.append({
                'role': 'assistant',
                'content': msg.get('content') or '',
                'tool_calls': tool_calls,
            })
            for tc in tool_calls:
                fn = tc.get('function') or {}
                name = fn.get('name', '')
                try:
                    args = json.loads(fn.get('arguments') or '{}')
                except (json.JSONDecodeError, TypeError):
                    args = {}
                result = execute_tool(name, args)
                messages.append({
                    'role': 'tool',
                    'tool_call_id': tc.get('id', ''),
                    'content': json.dumps(result, ensure_ascii=False),
                })

        return '这个问题我需要再想想，您可以换个问法，或者直接到「取件码」页面查询。'
    except Exception as exc:
        log.warning('大模型调用失败：%s', exc)
        return None

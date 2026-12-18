# -*- coding: utf-8 -*-
"""时间工具：统一使用 'YYYY-MM-DD HH:MM:SS' 字符串存库，便于比较与导出。"""

from datetime import datetime, timedelta

FMT = '%Y-%m-%d %H:%M:%S'


def now():
    return datetime.now()


def now_str():
    return datetime.now().strftime(FMT)


def to_str(dt):
    return dt.strftime(FMT)


def parse(s):
    """把库里的字符串还原成 datetime，解析失败返回 None。"""
    if not s:
        return None
    for fmt in (FMT, '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(s)[:19], fmt)
        except ValueError:
            continue
    return None


def hours_since(s):
    """距某时间点已经过去多少小时，解析失败返回 0。"""
    dt = parse(s)
    if not dt:
        return 0.0
    return (datetime.now() - dt).total_seconds() / 3600.0


def add_minutes(minutes):
    return to_str(datetime.now() + timedelta(minutes=minutes))


def humanize_hours(h):
    """把小时数说成人话：'3 小时' / '2 天 5 小时'。"""
    if h < 1:
        return '不到 1 小时'
    total = int(h)
    days, hours = divmod(total, 24)
    if days:
        return f'{days} 天 {hours} 小时' if hours else f'{days} 天'
    return f'{hours} 小时'

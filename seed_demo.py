# -*- coding: utf-8 -*-
"""生成演示数据：居民、包裹、历史取件记录。

用法：
    python seed_demo.py           # 追加演示数据
    python seed_demo.py --reset   # 清空后重建
"""

import random
import sys
from datetime import datetime, timedelta

from utils import db
from utils.timeutil import to_str

PERSONS = [
    ('张伟', '13800001111', '3 栋 2 单元 501'),
    ('李娜', '13800002222', '5 栋 1 单元 302'),
    ('王芳', '13800003333', '1 栋 3 单元 601'),
    ('刘洋', '13800004444', '7 栋 2 单元 204'),
    ('陈静', '13800005555', '2 栋 1 单元 1103'),
    ('赵磊', '13800006666', '6 栋 3 单元 801'),
]

PARCELS = [
    # 运单号, 快递公司, 收货人下标, 入库于多少小时前
    ('SF1234567890123', '顺丰速运', 0, 2),
    ('YT7654321098765', '圆通速递', 0, 30),
    ('ZTO8899001122334', '中通快递', 1, 6),
    ('JD0001234567890', '京东物流', 1, 80),
    ('YD5566778899001', '韵达快递', 2, 1),
    ('STO3344556677889', '申通快递', 3, 26),
    ('JT9988776655443', '极兔速递', 4, 4),
    ('EMS1122334455667', '中国邮政', 5, 52),
    ('SF2233445566778', '顺丰速运', 2, 12),
    ('ZTO7788990011223', '中通快递', 3, 3),
]

METHODS = ['face', 'face', 'face', 'code', 'proxy']


def reset():
    db.init_db()
    with db.transaction() as conn:
        for table in ('pickup_record', 'proxy_auth', 'notice_log', 'parcel',
                      'person', 'account', 'operation_log'):
            conn.execute(f'DELETE FROM {table}')
        conn.execute("DELETE FROM sqlite_sequence")


def seed():
    db.init_db()
    now = datetime.now()

    person_ids = []
    for i, (name, phone, building) in enumerate(PERSONS, start=1):
        pid = db.execute(
            'INSERT INTO person(name, phone, building, face_token, group_id, status, created_at) '
            'VALUES (?,?,?,?,?,?,?)',
            (name, phone, building, f'mock_{i}', 'station_community', 'active',
             to_str(now - timedelta(days=30))))
        person_ids.append(pid)

    for idx, (tracking, company, pi, hours_ago) in enumerate(PARCELS):
        code = f'{100000 + idx * 137}'
        shelf = f'{chr(65 + idx % 6)}{idx % 6 + 1}'
        in_time = now - timedelta(hours=hours_ago)
        status = '待取'
        if hours_ago >= 72:
            status = '待取'  # 交给超时扫描去标记，演示扫描效果
        db.execute(
            'INSERT INTO parcel(tracking_no, company, receiver_id, pickup_code, shelf_no, '
            'status, in_time) VALUES (?,?,?,?,?,?,?)',
            (tracking, company, person_ids[pi], code, shelf, status, to_str(in_time)))

    # 历史取件记录：过去 6 天，每天 2—6 条
    for day in range(1, 7):
        for _ in range(random.randint(2, 6)):
            ts = now - timedelta(days=day, hours=random.randint(0, 12))
            pid = random.choice(person_ids)
            method = random.choice(METHODS)
            score = round(random.uniform(88, 98), 1) if method == 'face' else None
            db.execute(
                'INSERT INTO pickup_record(parcel_id, person_id, method, score, operator, ts) '
                'VALUES (?,?,?,?,?,?)',
                (1, pid, method, score, '自助终端', to_str(ts)))

    print(f'已生成 {len(person_ids)} 位居民、{len(PARCELS)} 件包裹、若干历史记录')


if __name__ == '__main__':
    if '--reset' in sys.argv:
        reset()
        print('已清空原有数据')
    seed()

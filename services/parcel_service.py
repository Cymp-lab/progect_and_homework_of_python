# -*- coding: utf-8 -*-
"""业务核心：居民档案、包裹入库、取件、代取、超时扫描。

这一层只关心规则对不对，不关心界面长什么样。
"""

import csv
import os

from services import face_service
from utils import config, validators
from utils import db
from utils.logger import log
from utils.timeutil import add_minutes, hours_since, now_str

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORT_DIR = os.path.join(BASE_DIR, 'data', 'export')

ACTIVE_STATUS = ('待取', '超时')


# ------------------------------------------------------------------ 居民
def list_persons():
    return db.query(
        "SELECT * FROM person WHERE status = 'active' ORDER BY id")


def get_person(person_id):
    return db.query_one('SELECT * FROM person WHERE id = ?', (person_id,))


def add_person(name, phone, building, img):
    """登记居民并注册人脸。人脸注册失败则整条档案不落库。"""
    name = str(name or '').strip()
    phone = str(phone or '').strip()
    building = str(building or '').strip()

    if not name:
        return {'ok': False, 'message': '请填写姓名'}
    if not validators.is_phone(phone):
        return {'ok': False, 'message': '手机号格式不对，应为 11 位以 1 开头'}
    if img is None:
        return {'ok': False, 'message': '请采集一张人脸照片'}

    if db.query_one('SELECT id FROM person WHERE phone = ?', (phone,)):
        return {'ok': False, 'message': '这个手机号已经登记过了'}

    person_id = db.execute(
        'INSERT INTO person(name, phone, building, group_id, status, created_at) '
        'VALUES (?,?,?,?,?,?)',
        (name, phone, building, face_service.GROUP_ID, 'active', now_str()))

    reg = face_service.register(person_id, name, img)
    if not reg['ok']:
        # 回滚档案，保证"有档案必有人脸"
        db.execute('DELETE FROM person WHERE id = ?', (person_id,))
        return {'ok': False, 'message': '人脸登记失败：' + reg['message']}

    db.execute('UPDATE person SET face_token = ? WHERE id = ?',
               (reg.get('face_token', ''), person_id))
    db.log(person_id, 'register', f'person:{person_id}', f'{name} {validators.mask_phone(phone)}')
    return {'ok': True, 'person_id': person_id, 'message': f'{name} 登记成功'}


def delete_person(person_id):
    """注销：清人脸、置为 disabled，历史记录保留。"""
    person = get_person(person_id)
    if not person:
        return {'ok': False, 'message': '找不到这个人'}
    if db.query_one("SELECT COUNT(*) AS n FROM parcel WHERE receiver_id = ? AND status IN ('待取','超时')",
                    (person_id,))['n'] > 0:
        return {'ok': False, 'message': '此人还有未取包裹，请先处理完再注销'}

    face_service.delete(person_id)
    db.execute("UPDATE person SET status = 'disabled', face_token = '' WHERE id = ?",
               (person_id,))
    db.log('staff', 'delete_person', f'person:{person_id}', person['name'])
    return {'ok': True, 'message': f"{person['name']} 已注销"}


# ------------------------------------------------------------------ 包裹
def _code_exists(code):
    return db.query_one('SELECT 1 FROM parcel WHERE pickup_code = ?', (code,)) is not None


def inbound(tracking_no, company, receiver_id):
    """入库：检查运单号、分配货架、生成取件码。"""
    tracking_no = str(tracking_no or '').strip().upper()
    if not validators.is_tracking(tracking_no):
        return {'ok': False, 'message': '运单号格式不对（8—25 位字母或数字）'}
    if not get_person(receiver_id):
        return {'ok': False, 'message': '请选择收货人'}
    if db.query_one('SELECT 1 FROM parcel WHERE tracking_no = ?', (tracking_no,)):
        return {'ok': False, 'message': '这个运单号已经入库了'}

    code = validators.gen_pickup_code(_code_exists)
    shelf = validators.shelf_for(tracking_no)
    parcel_id = db.execute(
        'INSERT INTO parcel(tracking_no, company, receiver_id, pickup_code, shelf_no, '
        'status, in_time) VALUES (?,?,?,?,?,?,?)',
        (tracking_no, company or '', receiver_id, code, shelf, '待取', now_str()))
    db.log('staff', 'inbound', f'parcel:{parcel_id}', tracking_no)

    person = get_person(receiver_id)
    return {'ok': True, 'parcel_id': parcel_id, 'pickup_code': code, 'shelf_no': shelf,
            'receiver': person['name'] if person else '',
            'message': f'入库成功：{shelf} 货架，取件码 {code}，已通知 {person["name"] if person else ""}'}


def parcels_of(person_id):
    return db.query(
        'SELECT * FROM parcel WHERE receiver_id = ? AND status IN (?,?) ORDER BY in_time DESC',
        (person_id, '待取', '超时'))


def find_by_code(code, phone_tail):
    """取件码兜底校验：码 + 手机尾号必须同时命中同一个包裹。"""
    code = str(code or '').strip()
    tail = str(phone_tail or '').strip()
    if len(code) != 6 or not code.isdigit():
        return None, '取件码是 6 位数字'
    if len(tail) != 4 or not tail.isdigit():
        return None, '请输入手机号后 4 位'

    rows = db.query(
        'SELECT p.*, u.name AS receiver_name, u.phone FROM parcel p '
        'JOIN person u ON p.receiver_id = u.id WHERE p.pickup_code = ?', (code,))
    if not rows:
        return None, '没有找到这个取件码'

    parcel = rows[0]
    if validators.phone_tail(parcel['phone']) != tail:
        return None, '取件码和手机号不匹配'
    if parcel['status'] not in ACTIVE_STATUS:
        return None, f"该包裹状态为「{parcel['status']}」，不能取件"
    return parcel, ''


def pickup(parcel_id, person_id, method, score=None, operator='自助终端'):
    """出库。所有方式最终都走这里，保证留痕一致。"""
    parcel = db.query_one('SELECT * FROM parcel WHERE id = ?', (parcel_id,))
    if not parcel:
        return {'ok': False, 'message': '包裹不存在'}
    if parcel['status'] not in ACTIVE_STATUS:
        return {'ok': False, 'message': f"包裹状态为「{parcel['status']}」，不能重复取件"}

    db.execute("UPDATE parcel SET status = '已取', out_time = ? WHERE id = ?",
               (now_str(), parcel_id))
    db.execute('INSERT INTO pickup_record(parcel_id, person_id, method, score, operator, ts) '
               'VALUES (?,?,?,?,?,?)',
               (parcel_id, person_id, method, score, operator, now_str()))
    db.log(person_id, 'pickup', f'parcel:{parcel_id}', f'{method} score={score}')

    person = get_person(person_id)
    return {'ok': True, 'parcel': parcel,
            'message': f"{person['name'] if person else '用户'} 已取走包裹 {parcel['tracking_no']}"}


def create_proxy(parcel_id, owner_id):
    """为指定包裹生成一次性代取授权码。"""
    parcel = db.query_one('SELECT * FROM parcel WHERE id = ?', (parcel_id,))
    if not parcel or parcel['receiver_id'] != owner_id:
        return {'ok': False, 'message': '只能给自己名下的包裹授权'}
    if parcel['status'] not in ACTIVE_STATUS:
        return {'ok': False, 'message': '该包裹当前不能代取'}

    ttl = int(config.get('proxy_ttl_minutes', 10))
    code = validators.gen_auth_code()
    expire_at = add_minutes(ttl)
    db.execute('INSERT INTO proxy_auth(parcel_id, owner_id, auth_code, expire_at, used, created_at) '
               'VALUES (?,?,?,?,0,?)',
               (parcel_id, owner_id, code, expire_at, now_str()))
    db.log(owner_id, 'proxy_create', f'parcel:{parcel_id}', code)
    return {'ok': True, 'auth_code': code, 'expire_at': expire_at,
            'message': f'授权码 {code} 已生成，{ttl} 分钟内有效，仅可使用一次'}


def redeem_proxy(auth_code, proxy_person_id):
    """代取核销：校验授权码 -> 出库。"""
    code = str(auth_code or '').strip()
    if len(code) != 6 or not code.isdigit():
        return {'ok': False, 'message': '授权码是 6 位数字'}
    if not get_person(proxy_person_id):
        return {'ok': False, 'message': '请选择代取人（代取人需先登记）'}

    auth = db.query_one('SELECT * FROM proxy_auth WHERE auth_code = ? ORDER BY id DESC', (code,))
    if not auth:
        return {'ok': False, 'message': '授权码不存在'}
    if auth['used']:
        return {'ok': False, 'message': '这个授权码已经用过了'}
    if auth['expire_at'] < now_str():
        return {'ok': False, 'message': '授权码已过期，请让原收货人重新生成'}
    if auth['owner_id'] == proxy_person_id:
        return {'ok': False, 'message': '原收货人取件请直接刷脸，不需要代取授权'}

    parcel = db.query_one('SELECT * FROM parcel WHERE id = ?', (auth['parcel_id'],))
    if not parcel or parcel['status'] not in ACTIVE_STATUS:
        return {'ok': False, 'message': '该包裹已经取走或不处于待取状态'}

    db.execute('UPDATE proxy_auth SET used = 1, proxy_id = ? WHERE id = ?',
               (proxy_person_id, auth['id']))
    result = pickup(parcel['id'], proxy_person_id, 'proxy', None, '代取')
    if result['ok']:
        owner = get_person(auth['owner_id'])
        result['message'] = (f"{get_person(proxy_person_id)['name']} 代 "
                             f"{owner['name'] if owner else ''} 取走包裹 {parcel['tracking_no']}")
    return result


# ------------------------------------------------------------------ 超时
def scan_overtime():
    """扫描超时与过期包裹，写提醒记录。返回本次标记的清单。"""
    overtime_hours = float(config.get('overtime_hours', 24))
    expire_hours = float(config.get('expire_hours', 72))

    rows = db.query("SELECT * FROM parcel WHERE status IN ('待取','超时')")
    marked_over, marked_expired = [], []

    for p in rows:
        age = hours_since(p['in_time'])
        if age >= expire_hours and p['status'] != '过期':
            db.execute("UPDATE parcel SET status = '过期' WHERE id = ?", (p['id'],))
            db.execute('INSERT INTO notice_log(parcel_id, type, channel, content, ts) '
                       'VALUES (?,?,?,?,?)',
                       (p['id'], 'expire', 'ui', f"包裹 {p['tracking_no']} 已过期", now_str()))
            marked_expired.append(p)
        elif age >= overtime_hours and p['status'] == '待取':
            db.execute("UPDATE parcel SET status = '超时' WHERE id = ?", (p['id'],))
            db.execute('INSERT INTO notice_log(parcel_id, type, channel, content, ts) '
                       'VALUES (?,?,?,?,?)',
                       (p['id'], 'overtime', 'ui', f"包裹 {p['tracking_no']} 超时未取", now_str()))
            marked_over.append(p)

    return {'overtime': marked_over, 'expired': marked_expired,
            'message': (f'本次扫描：新增超时 {len(marked_over)} 件，新增过期 {len(marked_expired)} 件')}


def overtime_list():
    rows = db.query(
        "SELECT p.*, u.name, u.phone FROM parcel p JOIN person u ON p.receiver_id = u.id "
        "WHERE p.status IN ('待取','超时') ORDER BY p.in_time")
    result = []
    for r in rows:
        age = hours_since(r['in_time'])
        if age >= float(config.get('overtime_hours', 24)):
            r['age_hours'] = round(age, 1)
            result.append(r)
    return result


# ------------------------------------------------------------------ 统计
def stats():
    today = now_str()[:10]
    total_today = db.query_one(
        "SELECT COUNT(*) AS n FROM pickup_record WHERE ts LIKE ?", (today + '%',))['n']
    pending = db.query_one(
        "SELECT COUNT(*) AS n FROM parcel WHERE status IN ('待取','超时')")['n']
    overtime = len(overtime_list())
    proxy = db.query_one(
        "SELECT COUNT(*) AS n FROM pickup_record WHERE method = 'proxy' AND ts LIKE ?",
        (today + '%',))['n']
    all_today = total_today or 1
    return {
        'total_today': total_today,
        'pending': pending,
        'overtime': overtime,
        'proxy_today': proxy,
        'proxy_ratio': round(proxy * 100.0 / all_today, 1),
        'persons': db.query_one("SELECT COUNT(*) AS n FROM person WHERE status='active'")['n'],
    }


def daily_trend(days=7):
    rows = db.query(
        "SELECT substr(ts,1,10) AS day, COUNT(*) AS n FROM pickup_record "
        "GROUP BY day ORDER BY day DESC LIMIT ?", (days,))
    data = {r['day']: r['n'] for r in rows}
    from datetime import date, timedelta
    out = []
    for i in range(days - 1, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        out.append((d[5:], data.get(d, 0)))
    return out


def recent_records(limit=100):
    return db.query(
        'SELECT r.ts, u.name, u.building, p.tracking_no, r.method, r.score '
        'FROM pickup_record r JOIN parcel p ON r.parcel_id = p.id '
        'JOIN person u ON r.person_id = u.id ORDER BY r.ts DESC LIMIT ?', (limit,))


def export_csv():
    os.makedirs(EXPORT_DIR, exist_ok=True)
    path = os.path.join(EXPORT_DIR, f'取件记录_{now_str().replace(":", "").replace(" ", "_")}.csv')
    rows = recent_records(10000)
    headers = ['取件时间', '取件人', '楼栋', '运单号', '方式', '相似度']
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            w.writerow([r['ts'], r['name'], r['building'], r['tracking_no'],
                        r['method'], r['score'] if r['score'] is not None else ''])
    return path

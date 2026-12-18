# -*- coding: utf-8 -*-
"""业务流程测试：登记 -> 入库 -> 取件 -> 代取 -> 超时扫描 -> 统计。

用临时数据库跑，不影响演示数据：
    python tests/test_flow.py
"""

import os
import sys
import tempfile

# 必须在导入业务模块之前设置数据库路径
_TMP = os.path.join(tempfile.gettempdir(), 'zhidi_test.db')
if os.path.exists(_TMP):
    os.remove(_TMP)
os.environ['ZHIDI_DB'] = _TMP

# 业务流程测试不调用真实百度接口：清空密钥，强制演示模式（也避免消耗额度）
for _key in ('FACE_APP_ID', 'FACE_API_KEY', 'FACE_SECRET_KEY',
             'OCR_APP_ID', 'OCR_API_KEY', 'OCR_SECRET_KEY',
             'SPEECH_APP_ID', 'SPEECH_API_KEY', 'SPEECH_SECRET_KEY',
             'BAIDU_APP_ID', 'BAIDU_API_KEY', 'BAIDU_SECRET_KEY'):
    os.environ[_key] = ''

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import parcel_service  # noqa: E402
from utils import db  # noqa: E402


def sample_image():
    """造一张真图片，模拟摄像头抓拍结果。"""
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (240, 240), (200, 180, 160)).save(buf, format='JPEG')
    return buf.getvalue()


IMG = sample_image()

PASS = 0
FAIL = 0


def check(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  [PASS] {name}')
    else:
        FAIL += 1
        print(f'  [FAIL] {name}  {detail}')


def main():
    db.init_db()
    print('\n== 1. 居民登记 ==')
    r1 = parcel_service.add_person('张伟', '13800001111', '3栋501', img=IMG)
    check('登记成功', r1['ok'], r1.get('message'))
    pid1 = r1.get('person_id')

    r2 = parcel_service.add_person('李娜', '13800002222', '5栋302', img=IMG)
    pid2 = r2.get('person_id')

    bad = parcel_service.add_person('错号', '12345', '', img=IMG)
    check('手机号格式校验', not bad['ok'], bad.get('message'))

    dup = parcel_service.add_person('重复', '13800001111', '', img=IMG)
    check('手机号唯一性校验', not dup['ok'], dup.get('message'))

    print('\n== 2. 包裹入库 ==')
    inb = parcel_service.inbound('SF1234567890', '顺丰速运', pid1)
    check('入库成功', inb['ok'], inb.get('message'))
    check('生成 6 位取件码', len(inb.get('pickup_code', '')) == 6)
    check('分配货架', bool(inb.get('shelf_no')), inb.get('shelf_no'))

    dup_in = parcel_service.inbound('SF1234567890', '顺丰速运', pid1)
    check('运单号去重', not dup_in['ok'], dup_in.get('message'))

    inb2 = parcel_service.inbound('YT9876543210', '圆通速递', pid2)
    check('第二件入库', inb2['ok'])

    parcels = parcel_service.parcels_of(pid1)
    check('查询待取包裹', len(parcels) == 1, len(parcels))

    print('\n== 3. 取件码取件 ==')
    code = inb['pickup_code']
    p, err = parcel_service.find_by_code(code, '0000')
    check('手机尾号不匹配被拒', p is None, err)

    p, err = parcel_service.find_by_code('999999', '1111')
    check('不存在的取件码被拒', p is None, err)

    p, err = parcel_service.find_by_code(code, '1111')
    check('取件码 + 尾号正确', p is not None, err)

    res = parcel_service.pickup(p['id'], pid1, 'code')
    check('取件成功', res['ok'], res.get('message'))

    res2 = parcel_service.pickup(p['id'], pid1, 'code')
    check('重复取件被拒', not res2['ok'], res2.get('message'))

    check('取件后待取列表为空', len(parcel_service.parcels_of(pid1)) == 0)

    print('\n== 4. 代取授权 ==')
    g = parcel_service.create_proxy(inb2['parcel_id'], pid2)
    check('生成授权码', g['ok'], g.get('message'))
    auth = g.get('auth_code', '')

    bad_target = parcel_service.create_proxy(inb2['parcel_id'], pid1)
    check('不能授权他人包裹', not bad_target['ok'], bad_target.get('message'))

    redeem = parcel_service.redeem_proxy(auth, pid1)
    check('代取核销成功', redeem['ok'], redeem.get('message'))
    check('代取记录方式为 proxy', redeem.get('parcel', {}).get('id') == inb2['parcel_id'])

    again = parcel_service.redeem_proxy(auth, pid1)
    check('授权码不可重复使用', not again['ok'], again.get('message'))

    print('\n== 5. 超时扫描 ==')
    inb3 = parcel_service.inbound('ZTO1111222233', '中通快递', pid1)
    with db.transaction() as conn:
        conn.execute("UPDATE parcel SET in_time = datetime('now','localtime','-30 hours') WHERE id = ?",
                     (inb3['parcel_id'],))
    scan = parcel_service.scan_overtime()
    check('30 小时包裹被标记超时', any(p['id'] == inb3['parcel_id'] for p in scan['overtime']),
          scan['message'])
    check('超时清单包含该包裹',
          any(o['id'] == inb3['parcel_id'] for o in parcel_service.overtime_list()))

    with db.transaction() as conn:
        conn.execute("UPDATE parcel SET in_time = datetime('now','localtime','-80 hours') WHERE id = ?",
                     (inb3['parcel_id'],))
    scan2 = parcel_service.scan_overtime()
    check('80 小时包裹被标记过期',
          any(p['id'] == inb3['parcel_id'] for p in scan2['expired']), scan2['message'])

    expired_pick = parcel_service.pickup(inb3['parcel_id'], pid1, 'code')
    check('过期包裹不能取件', not expired_pick['ok'], expired_pick.get('message'))

    print('\n== 6. 统计与导出 ==')
    s = parcel_service.stats()
    check('统计有今日取件数', s['total_today'] >= 2, s)
    check('统计在册居民数', s['persons'] == 2, s['persons'])
    check('趋势数据 7 天', len(parcel_service.daily_trend(7)) == 7)

    csv_path = parcel_service.export_csv()
    check('导出 CSV 文件', os.path.exists(csv_path), csv_path)

    print('\n== 7. 注销校验 ==')
    parcel_service.inbound('JD5555666677', '京东', pid1)
    d = parcel_service.delete_person(pid1)
    check('有未取包裹时不能注销', not d['ok'], d.get('message'))

    print(f'\n结果：通过 {PASS} 项，失败 {FAIL} 项')
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())

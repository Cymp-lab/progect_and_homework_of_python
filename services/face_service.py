# -*- coding: utf-8 -*-
"""人脸能力封装：检测、注册、1:N 搜索、删除。

接口约定：一律返回 dict，含 ok 字段，调用方不需要抛异常的感知。
"""

import base64
import io

from services import baidu_client
from utils.logger import log

GROUP_ID = 'station_community'
MAX_IMAGE_BYTES = 2 * 1024 * 1024


def to_jpeg(img, max_side=1280, quality=85):
    """把各种输入统一转成压缩后的 JPEG 字节流，控制在上传限制以内。"""
    from PIL import Image

    if isinstance(img, (bytes, bytearray)):
        pil = Image.open(io.BytesIO(img))
    elif isinstance(img, str):
        pil = Image.open(img)
    else:
        pil = Image.fromarray(img)

    if pil.mode in ('RGBA', 'LA', 'P'):
        pil = pil.convert('RGB')

    w, h = pil.size
    if max(w, h) > max_side:
        scale = max_side / float(max(w, h))
        pil = pil.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    buf = io.BytesIO()
    pil.save(buf, format='JPEG', quality=quality)
    data = buf.getvalue()

    # 仍超过限制就继续降质
    q = quality
    while len(data) > MAX_IMAGE_BYTES and q > 30:
        q -= 15
        buf = io.BytesIO()
        pil.save(buf, format='JPEG', quality=q)
        data = buf.getvalue()
    return data


def _b64(data):
    return base64.b64encode(data).decode('utf-8')


def detect(img):
    """检测人脸，用于注册与取件前的质量把关。"""
    if img is None:
        return {'ok': False, 'count': 0, 'message': '没有拿到图片，请先拍照或上传'}

    if baidu_client.mock_mode('face'):
        try:
            to_jpeg(img)
            return {'ok': True, 'count': 1, 'score': 99.0,
                    'message': '演示模式：已跳过真实人脸检测'}
        except Exception as exc:
            return {'ok': False, 'count': 0, 'message': f'图片无法解析：{exc}'}

    client = baidu_client.get('face')
    if client is None:
        return {'ok': False, 'count': 0, 'message': '人脸客户端不可用，请检查依赖与密钥'}

    try:
        data = to_jpeg(img)
    except Exception as exc:
        return {'ok': False, 'count': 0, 'message': f'图片无法解析：{exc}'}

    try:
        res = client.detect(_b64(data), 'BASE64',
                            {'face_field': 'quality', 'max_face_num': 2})
    except Exception as exc:
        log.exception('人脸检测调用异常')
        return {'ok': False, 'count': 0, 'message': f'调用失败：{exc}'}

    if res.get('error_code') != 0:
        return {'ok': False, 'count': 0,
                'message': baidu_client.explain(res.get('error_code'), res.get('error_msg'))}

    faces = res.get('result', {}).get('face_list', [])
    if not faces:
        return {'ok': False, 'count': 0, 'message': '没有检测到人脸，请正对镜头重新拍照'}
    if len(faces) > 1:
        return {'ok': False, 'count': len(faces),
                'message': f'画面里有 {len(faces)} 张人脸，请只让一个人入镜'}

    prob = faces[0].get('face_probability', 0)
    if prob < 0.8:
        return {'ok': False, 'count': 1, 'score': round(prob * 100, 1),
                'message': '人脸不够清晰，请靠近一点或换个光线好的地方'}

    return {'ok': True, 'count': 1, 'score': round(prob * 100, 1), 'message': '检测通过'}


def register(person_id, name, img):
    """把人脸注册到分组底库。重复注册前先删除旧脸，避免一人多脸。"""
    checked = detect(img)
    if not checked['ok']:
        return {'ok': False, 'message': checked['message']}

    if baidu_client.mock_mode('face'):
        return {'ok': True, 'face_token': f'mock_{person_id}',
                'message': '演示模式：人脸已模拟登记'}

    client = baidu_client.get('face')
    if client is None:
        return {'ok': False, 'message': '人脸客户端不可用'}

    delete(person_id)  # 失败也无所谓，继续注册

    data = to_jpeg(img)
    try:
        res = client.addUser(_b64(data), 'BASE64', GROUP_ID, str(person_id),
                             {'user_info': name, 'quality_control': 'NORMAL',
                              'liveness_control': 'NORMAL'})
    except Exception as exc:
        log.exception('人脸注册调用异常')
        return {'ok': False, 'message': f'调用失败：{exc}'}

    if res.get('error_code') != 0:
        return {'ok': False,
                'message': baidu_client.explain(res.get('error_code'), res.get('error_msg'))}

    token = res.get('result', {}).get('face_token', '')
    return {'ok': True, 'face_token': token, 'message': '人脸登记成功'}


def search(img, threshold=85, group_id=GROUP_ID):
    """1:N 搜索。threshold 以下的候选不返回；未命中 ok=False。"""
    if img is None:
        return {'ok': False, 'message': '没有拿到图片'}

    if baidu_client.mock_mode('face'):
        return {'ok': False,
                'message': '演示模式：无法自动识别，请在下方"演示：识别为"里指定是谁'}

    client = baidu_client.get('face')
    if client is None:
        return {'ok': False, 'message': '人脸客户端不可用'}

    try:
        data = to_jpeg(img)
        res = client.search(_b64(data), 'BASE64', group_id,
                            {'max_user_num': 1,
                             'match_threshold': int(threshold)})
    except Exception as exc:
        log.exception('人脸搜索调用异常')
        return {'ok': False, 'message': f'调用失败：{exc}'}

    if res.get('error_code') != 0:
        return {'ok': False,
                'message': baidu_client.explain(res.get('error_code'), res.get('error_msg'))}

    users = res.get('result', {}).get('user_list', [])
    if not users:
        return {'ok': False, 'message': '没有匹配到已登记的人脸'}

    best = users[0]
    score = float(best.get('score', 0))
    try:
        pid = int(best.get('user_id'))
    except (TypeError, ValueError):
        return {'ok': False, 'message': '识别结果异常，用户编号无法解析'}

    return {'ok': True, 'person_id': pid, 'score': score, 'message': '识别完成'}


def delete(person_id):
    """删除某人的人脸，注销或重新注册时使用。"""
    if baidu_client.mock_mode('face'):
        return {'ok': True, 'message': '演示模式：已模拟删除'}
    client = baidu_client.get('face')
    if client is None:
        return {'ok': False, 'message': '人脸客户端不可用'}
    try:
        res = client.deleteUser(GROUP_ID, str(person_id))
        ok = res.get('error_code') == 0
        return {'ok': ok, 'message': '已删除' if ok else baidu_client.explain(
            res.get('error_code'), res.get('error_msg'))}
    except Exception as exc:
        log.exception('人脸删除异常')
        return {'ok': False, 'message': f'调用失败：{exc}'}

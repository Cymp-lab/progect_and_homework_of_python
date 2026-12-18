# -*- coding: utf-8 -*-
"""智递驿站 —— 社区智能快递取件系统

启动：python app.py
没有配置百度密钥时会自动进入演示模式，界面顶部有提示。
"""

import os

import gradio as gr

from services import (baidu_client, face_service, llm_service, ocr_service,
                      parcel_service, speech_service)
from utils import config, db, validators
from utils.timeutil import hours_since, humanize_hours, now_str

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG = config.load()
STATION = CFG.get('station_name', '智递驿站')

METHOD_CN = {'face': '刷脸', 'code': '取件码', 'proxy': '代取', 'manual': '人工'}


# ------------------------------------------------------------------ 小工具
def person_choices():
    return [(f"{p['name']}（{validators.mask_phone(p['phone'])} · {p['building'] or '未填'}）", p['id'])
            for p in parcel_service.list_persons()]


def parcel_choices(person_id):
    return [(f"{p['tracking_no']} · {p['shelf_no']} · {p['status']}", p['id'])
            for p in parcel_service.parcels_of(person_id)]


def md_table(headers, rows):
    if not rows:
        return '_（暂无数据）_'
    out = ['| ' + ' | '.join(headers) + ' |',
           '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(c) for c in r) + ' |')
    return '\n'.join(out)


def face_sync_hint():
    """真实模式下提醒人脸库同步延迟。"""
    if baidu_client.mock_mode('face'):
        return ''
    return '（人脸库约 30 秒后同步，稍等片刻再刷脸）'


def mock_badge():
    status = baidu_client.credential_status()
    labels = {'face': '人脸', 'ocr': 'OCR', 'speech': '语音'}
    missing = [labels[k] for k, ok in status.items() if not ok]
    connected = [labels[k] for k, ok in status.items() if ok]

    if not missing:
        extra = ''
        try:
            if db.query("SELECT id FROM person WHERE face_token LIKE 'mock_%' LIMIT 1"):
                extra = ('　注意：现有居民的人脸是演示数据，请在「居民登记」→'
                         '「重新采集人脸」里为每位居民录入真实人脸。')
        except Exception:
            pass
        return ('<div style="padding:10px 14px;border-radius:8px;background:#E7F5EA;'
                'border:1px solid #B7E0C0;color:#1F6B34;font-size:14px;margin-bottom:8px;">'
                f'<b>{STATION}</b>　百度 AI 已连接（人脸 / OCR / 语音均为真实调用）。'
                f'{extra}</div>')

    if len(missing) == 3:
        return ('<div style="padding:10px 14px;border-radius:8px;background:#FFF4E5;'
                'border:1px solid #FFD8A8;color:#8A5300;font-size:14px;margin-bottom:8px;">'
                '<b>演示模式</b>　未检测到百度密钥，人脸/OCR 返回模拟结果，'
                '语音播报使用本机朗读。在项目根目录新建 <code>.env</code> '
                '并填入三要素后重启即可切换为真实调用。</div>')

    return ('<div style="padding:10px 14px;border-radius:8px;background:#FFF4E5;'
            'border:1px solid #FFD8A8;color:#8A5300;font-size:14px;margin-bottom:8px;">'
            f'<b>部分演示模式</b>　已连接百度 AI：{"、".join(connected)}；'
            f'未配置密钥：{"、".join(missing)}（这些功能仍返回模拟结果）。'
            '在 <code>.env</code> 里补齐对应密钥后重启即可。</div>')


# ------------------------------------------------------------------ 取件
def do_recognize(img, demo_pid):
    """刷脸识别：找到人 -> 列出待取包裹。"""
    if img is None:
        return None, '请先点击摄像头拍照，或上传一张人脸照片。', ''

    if baidu_client.mock_mode('face'):
        if not demo_pid:
            return None, '演示模式下请在下方"演示：识别为"里选一个人。', ''
        result = {'ok': True, 'person_id': int(demo_pid), 'score': 92.0}
        mode_note = '（演示模式）'
    else:
        result = face_service.search(img, threshold=CFG.get('mid_threshold', 85))
        mode_note = ''

    if not result['ok']:
        msg = f"识别失败：{result['message']}\n\n可以改用「取件码」页取件。"
        try:
            if db.query("SELECT id FROM person WHERE face_token LIKE 'mock_%' LIMIT 1"):
                msg += ('\n\n提示：当前还有居民的人脸是演示数据，'
                        '请到「居民登记」→「重新采集人脸」录入真实人脸。')
        except Exception:
            pass
        return None, msg, ''

    person = parcel_service.get_person(result['person_id'])
    if not person:
        return None, '识别到的人不在档案里，请先登记。', ''

    parcels = parcel_service.parcels_of(person['id'])
    score = round(result['score'], 1)

    if not parcels:
        return ({'person_id': person['id'], 'score': score, 'parcels': []},
                f"**{person['name']}** 你好{mode_note}，相似度 {score}。\n\n"
                f"你当前没有待取包裹。", '')

    since = hours_since(parcels[-1]['in_time'])
    tip = ''
    if score < CFG.get('face_threshold', 90):
        tip = f'\n\n> 相似度 {score} 未达到直接放行标准（{CFG["face_threshold"]}），取件时需补验手机号后四位。'

    rows = [(p['tracking_no'], p['shelf_no'], p['status'],
             humanize_hours(hours_since(p['in_time']))) for p in parcels]
    body = md_table(['运单号', '货架', '状态', '已存放'], rows)

    state = {'person_id': person['id'], 'score': score, 'parcels': parcels}
    msg = (f"识别成功{mode_note}：**{person['name']}**（{person['building'] or '未填楼栋'}）"
           f"　相似度 **{score}**{tip}\n\n共 {len(parcels)} 件待取，最早一件已存放 {humanize_hours(since)}。")
    return state, msg, body


def do_pickup(state, parcel_id, tail):
    if not state or not state.get('person_id'):
        return state, '请先完成人脸识别。', ''
    if not parcel_id:
        return state, '请选择要取走的包裹。', ''

    person = parcel_service.get_person(state['person_id'])
    if state['score'] < CFG.get('face_threshold', 90):
        if str(tail or '').strip() != validators.phone_tail(person['phone']):
            return state, '手机号后四位不正确，无法取件。', ''

    result = parcel_service.pickup(int(parcel_id), person['id'], 'face', state['score'])
    if not result['ok']:
        return state, result['message'], ''

    left = parcel_service.parcels_of(person['id'])
    speech_service.tts(f"{person['name']}，取件成功，您还有{len(left)}个包裹")
    rows = [(p['tracking_no'], p['shelf_no'], p['status']) for p in left]
    state['parcels'] = left
    return state, f"✅ {result['message']}　剩余 {len(left)} 件。", md_table(['运单号', '货架', '状态'], rows)


def do_pickup_by_code(code, tail):
    parcel, err = parcel_service.find_by_code(code, tail)
    if not parcel:
        return f'❌ {err}'
    result = parcel_service.pickup(parcel['id'], parcel['receiver_id'], 'code')
    if not result['ok']:
        return f"❌ {result['message']}"
    speech_service.tts('取件成功')
    return (f"✅ 取件成功：{parcel['tracking_no']}，货架 {parcel['shelf_no']}，"
            f"收货人 {parcel['receiver_name']}")


# ------------------------------------------------------------------ 入库
def do_ocr(img):
    if img is None:
        return '', '', '', '请先拍照或上传运单照片。'
    res = ocr_service.extract_waybill(img)
    if not res['ok']:
        return '', '', '', f"识别失败：{res['message']}　请手动填写运单号。"
    return (res.get('tracking_no', ''), res.get('company', ''),
            res.get('phone_tail', ''), f"{res['message']}\n\n识别原文：\n{res.get('raw_text', '')[:300]}")


def do_inbound(tracking_no, company, receiver_id):
    if not receiver_id:
        return '请选择收货人。'
    res = parcel_service.inbound(tracking_no, company, int(receiver_id))
    if not res['ok']:
        return f"❌ {res['message']}"
    speech_service.tts(f"入库成功，货架{res['shelf_no']}")
    return (f"✅ {res['message']}\n\n"
            f"- 运单号：`{tracking_no.upper()}`\n"
            f"- 货架：**{res['shelf_no']}**\n"
            f"- 取件码：**{res['pickup_code']}**\n"
            f"- 收货人：{res['receiver']}")


def do_register(name, phone, building, img):
    res = parcel_service.add_person(name, phone, building, img)
    choices = person_choices()
    if not res['ok']:
        return f"❌ {res['message']}", gr.update(choices=choices), gr.update(choices=choices)
    return (f"✅ {res['message']}{face_sync_hint()}",
            gr.update(choices=choices), gr.update(choices=choices))


def do_reface(person_id, img):
    """已有居民重新采集人脸，用于换照片或从演示 token 切到真实人脸。"""
    if not person_id:
        return '请先选择居民。'
    if img is None:
        return '请先拍一张人脸照片。'

    person = parcel_service.get_person(int(person_id))
    if not person:
        return '找不到这位居民。'

    res = face_service.register(int(person_id), person['name'], img)
    if not res['ok']:
        return f"❌ 人脸更新失败：{res['message']}"

    db.execute('UPDATE person SET face_token = ? WHERE id = ?',
               (res.get('face_token', ''), int(person_id)))
    db.log(int(person_id), 'reface', f'person:{person_id}', person['name'])
    return f"✅ {person['name']} 的人脸已重新录入{face_sync_hint()}"


# ------------------------------------------------------------------ 代取
def load_owner_parcels(owner_id):
    if not owner_id:
        return gr.update(choices=[], value=None)
    return gr.update(choices=parcel_choices(int(owner_id)), value=None)


def do_create_proxy(owner_id, parcel_id):
    if not owner_id or not parcel_id:
        return '请先选择原收货人和要授权的包裹。'
    res = parcel_service.create_proxy(int(parcel_id), int(owner_id))
    if not res['ok']:
        return f"❌ {res['message']}"
    return (f"✅ 授权码：**{res['auth_code']}**\n\n"
            f"有效期至 `{res['expire_at']}`，仅可使用一次。\n\n"
            f"请把这 6 位数字告诉代取人。")


def do_redeem(auth_code, proxy_id):
    if not proxy_id:
        return '请选择代取人。'
    res = parcel_service.redeem_proxy(auth_code, int(proxy_id))
    if not res['ok']:
        return f"❌ {res['message']}"
    speech_service.tts('代取成功')
    return f"✅ {res['message']}"


# ------------------------------------------------------------------ 语音
def do_voice(audio, typed_text):
    text = ''
    if audio:
        text = speech_service.asr(audio)
    if not text and typed_text:
        text = str(typed_text).strip()
    if not text:
        return '没有听到声音，请在下方输入框里直接打字提问。', '', None

    answer = llm_service.ask(text) or answer_question(text)
    mp3 = speech_service.tts(answer)
    return f'识别到：**{text}**', answer, mp3


def do_chat(message, history):
    """AI 助手多轮对话；未配置大模型时回退到关键词规则。"""
    message = str(message or '').strip()
    history = list(history or [])
    if not message:
        return history, '', history

    reply = llm_service.ask(message, history)
    if not reply:
        reply = answer_question(message)
        if llm_service.available():
            reply += '\n\n> 大模型暂时不可用，以上为规则回答。'
        else:
            reply += '\n\n> 未配置大模型密钥，以上为规则回答。'

    new_history = history + [
        {'role': 'user', 'content': message},
        {'role': 'assistant', 'content': reply},
    ]
    return new_history, '', new_history


def answer_question(text):
    """关键词意图识别：是否有包裹、几件、在哪、是否超时。"""
    persons = parcel_service.list_persons()
    hit = None
    for p in persons:
        if p['name'] in text:
            hit = p
            break

    if hit:
        parcels = parcel_service.parcels_of(hit['id'])
        if not parcels:
            return f'{hit["name"]}，您目前没有待取包裹。'
        places = '、'.join(f"{p['shelf_no']} 货架" for p in parcels)
        return f'{hit["name"]}，您有 {len(parcels)} 个包裹，分别在 {places}，请及时取件。'

    if any(k in text for k in ('超时', '多久', '积压')):
        over = parcel_service.overtime_list()
        if not over:
            return '目前没有超时未取的包裹。'
        longest = max(over, key=lambda x: x['age_hours'])
        return (f'当前有 {len(over)} 件包裹超时未取，'
                f'最长的一件已经放了 {humanize_hours(longest["age_hours"])}。')

    if any(k in text for k in ('几个', '多少', '包裹', '取件')):
        total = parcel_service.stats()['pending']
        return f'目前驿站一共有 {total} 件包裹待取。请问您的姓名或手机号是多少？'

    return '没太听懂。您可以问"我有几个包裹"、"包裹在哪"或者"有没有超时的包裹"。'


# ------------------------------------------------------------------ 管理
def refresh_dashboard():
    s = parcel_service.stats()
    trend = parcel_service.daily_trend(7)
    mx = max([v for _, v in trend] + [1])
    bars = '\n'.join(f'`{d}` {"█" * max(1, int(v / mx * 24)) if v else "·"} {v}' for d, v in trend)

    cards = (f"### 今日概览\n\n"
             f"| 今日取件 | 待取包裹 | 超时未取 | 今日代取 | 在册居民 |\n"
             f"|---|---|---|---|---|\n"
             f"| **{s['total_today']}** | **{s['pending']}** | **{s['overtime']}** | "
             f"**{s['proxy_today']}**（{s['proxy_ratio']}%） | **{s['persons']}** |\n\n"
             f"### 近 7 日取件量\n\n```\n{bars}\n```")

    over = parcel_service.overtime_list()
    rows = [(o['tracking_no'], o['name'], o['shelf_no'], f"{o['age_hours']} 小时")
            for o in over[:20]]
    over_md = f"### 超时包裹（{len(over)} 件）\n\n" + md_table(['运单号', '收货人', '货架', '已存放'], rows)

    recs = parcel_service.recent_records(20)
    rec_rows = [(r['ts'], r['name'], r['tracking_no'], METHOD_CN.get(r['method'], r['method']),
                 r['score'] if r['score'] is not None else '—') for r in recs]
    rec_md = '### 最近取件记录\n\n' + md_table(['时间', '取件人', '运单号', '方式', '相似度'], rec_rows)

    return cards, over_md, rec_md


def do_scan():
    res = parcel_service.scan_overtime()
    cards, over_md, rec_md = refresh_dashboard()
    if res['overtime'] or res['expired']:
        speech_service.tts(f"当前有{len(res['overtime'])}件包裹超时未取")
    return res['message'], cards, over_md, rec_md


def do_export():
    path = parcel_service.export_csv()
    return path, f'已导出到 `{path}`'


# ------------------------------------------------------------------ 界面
def build():
    bootstrap()
    with gr.Blocks(title='智递驿站') as demo:
        gr.HTML(mock_badge())

        state = gr.State({})

        with gr.Tabs():
            # ---------------- 刷脸取件
            with gr.Tab('刷脸取件'):
                with gr.Row():
                    with gr.Column(scale=1):
                        cam = gr.Image(label='拍一张人脸', type='numpy',
                                       sources=['webcam', 'upload'], height=260)
                        demo_pick = gr.Dropdown(
                            label='演示：识别为', choices=person_choices(), value=None,
                            info='仅演示模式可见；配置密钥后自动隐藏',
                            visible=baidu_client.mock_mode('face'))
                        btn_rec = gr.Button('识别', variant='primary')
                    with gr.Column(scale=1):
                        rec_msg = gr.Markdown('拍好照片后点「识别」。')
                        parcel_list = gr.Markdown('')
                        pick_sel = gr.Dropdown(label='要取走的包裹', choices=[], value=None)
                        tail_box = gr.Textbox(label='手机号后四位（相似度不足时填写）',
                                              placeholder='例如 1111', max_lines=1)
                        btn_pick = gr.Button('确认取件', variant='primary')

                btn_rec.click(do_recognize, [cam, demo_pick], [state, rec_msg, parcel_list]) \
                    .then(lambda s: gr.update(
                        choices=parcel_choices(s['person_id']) if s and s.get('person_id') else [],
                        value=None),
                        [state], [pick_sel])
                btn_pick.click(do_pickup, [state, pick_sel, tail_box],
                               [state, rec_msg, parcel_list])

            # ---------------- 取件码取件
            with gr.Tab('取件码'):
                gr.Markdown('### 刷不了脸？用取件码 + 手机后四位')
                with gr.Row():
                    code_in = gr.Textbox(label='取件码', placeholder='6 位数字', max_lines=1)
                    tail_in = gr.Textbox(label='手机号后四位', placeholder='4 位数字', max_lines=1)
                btn_code = gr.Button('取件', variant='primary')
                code_msg = gr.Markdown('')
                btn_code.click(do_pickup_by_code, [code_in, tail_in], [code_msg])

            # ---------------- 包裹入库
            with gr.Tab('包裹入库'):
                gr.Markdown('### 拍运单，自动识别')
                with gr.Row():
                    with gr.Column(scale=1):
                        waybill_img = gr.Image(label='运单照片', type='numpy',
                                               sources=['webcam', 'upload'], height=240)
                        btn_ocr = gr.Button('识别运单')
                    with gr.Column(scale=1):
                        in_tracking = gr.Textbox(label='运单号', max_lines=1)
                        in_company = gr.Textbox(label='快递公司', max_lines=1)
                        in_tail = gr.Textbox(label='手机后四位（仅用于核对）', max_lines=1)
                        in_receiver = gr.Dropdown(label='收货人', choices=person_choices(), value=None)
                        btn_in = gr.Button('确认入库', variant='primary')
                in_msg = gr.Markdown('')
                btn_ocr.click(do_ocr, [waybill_img], [in_tracking, in_company, in_tail, in_msg])
                btn_in.click(do_inbound, [in_tracking, in_company, in_receiver], [in_msg])

            # ---------------- 居民登记
            with gr.Tab('居民登记'):
                gr.Markdown('### 新居民登记人脸')
                with gr.Row():
                    reg_img = gr.Image(label='人脸照片', type='numpy',
                                       sources=['webcam', 'upload'], height=240)
                    with gr.Column():
                        reg_name = gr.Textbox(label='姓名', max_lines=1)
                        reg_phone = gr.Textbox(label='手机号', max_lines=1)
                        reg_build = gr.Textbox(label='楼栋房号', max_lines=1)
                        btn_reg = gr.Button('登记', variant='primary')
                reg_msg = gr.Markdown('')

                gr.Markdown('---\n### 已有居民重新录入人脸')
                with gr.Row():
                    reface_person = gr.Dropdown(label='已有居民', choices=person_choices(), value=None)
                    btn_reface = gr.Button('重新采集人脸')
                reface_msg = gr.Markdown('')

                btn_reg.click(do_register, [reg_name, reg_phone, reg_build, reg_img],
                              [reg_msg, demo_pick, reface_person])
                btn_reface.click(do_reface, [reface_person, reg_img], [reface_msg])

            # ---------------- 代取授权
            with gr.Tab('代取授权'):
                gr.Markdown('### 原收货人生成授权码')
                with gr.Row():
                    owner = gr.Dropdown(label='原收货人', choices=person_choices(), value=None)
                    owner_parcel = gr.Dropdown(label='要授权的包裹', choices=[], value=None)
                btn_gen = gr.Button('生成授权码', variant='primary')
                proxy_msg = gr.Markdown('')

                gr.Markdown('---\n### 代取人核销')
                with gr.Row():
                    auth_in = gr.Textbox(label='授权码', placeholder='6 位数字', max_lines=1)
                    proxy_person = gr.Dropdown(label='代取人', choices=person_choices(), value=None)
                btn_use = gr.Button('核销取件', variant='primary')
                redeem_msg = gr.Markdown('')

                owner.change(load_owner_parcels, [owner], [owner_parcel])
                btn_gen.click(do_create_proxy, [owner, owner_parcel], [proxy_msg])
                btn_use.click(do_redeem, [auth_in, proxy_person], [redeem_msg])

            # ---------------- 语音助手
            with gr.Tab('语音助手'):
                gr.Markdown('### 说出来就行：我有几个包裹 / 包裹在哪 / 有没有超时的')
                with gr.Row():
                    with gr.Column():
                        mic = gr.Audio(sources=['microphone', 'upload'], type='filepath',
                                       label='按住说话 / 上传录音')
                        typed = gr.Textbox(label='或者直接打字', max_lines=1)
                        btn_voice = gr.Button('查询', variant='primary')
                    with gr.Column():
                        heard = gr.Markdown('')
                        answer = gr.Markdown('')
                        voice_out = gr.Audio(label='语音播报', autoplay=True, type='filepath')
                btn_voice.click(do_voice, [mic, typed], [heard, answer, voice_out])

            # ---------------- AI 助手
            with gr.Tab('AI 助手'):
                gr.Markdown('### 智能助手（只读）\n'
                            '可以问包裹、超时、货架和取件规则；只查询，不会修改任何数据。')
                chat_status = gr.Markdown(llm_service.status_text())
                chatbot = gr.Chatbot(
                    value=[{'role': 'assistant',
                            'content': '你好，我是智递驿站助手。可以问我：'
                                       '张伟有几个包裹、现在有哪些超时件、代取码多久有效。'}],
                    height=360, label='对话')
                with gr.Row():
                    chat_in = gr.Textbox(placeholder='输入问题，例如：张伟有几个包裹？',
                                         scale=4, max_lines=1, show_label=False)
                    chat_send = gr.Button('发送', variant='primary', scale=1)
                chat_history = gr.State([])
                gr.Examples(
                    examples=[['张伟有几个包裹？'], ['现在有哪些超时的包裹？'],
                              ['代取授权码有效期多久？'], ['取件码 100274，尾号 2222 在哪？']],
                    inputs=[chat_in], label='试试这些问题')
                chat_send.click(do_chat, [chat_in, chat_history],
                                [chatbot, chat_in, chat_history])
                chat_in.submit(do_chat, [chat_in, chat_history],
                               [chatbot, chat_in, chat_history])

            # ---------------- 管理后台
            with gr.Tab('管理后台'):
                with gr.Row():
                    btn_refresh = gr.Button('刷新数据', variant='primary')
                    btn_scan = gr.Button('扫描超时包裹')
                    btn_exp = gr.Button('导出取件记录 CSV')
                scan_msg = gr.Markdown('')
                cards = gr.Markdown('')
                over_md = gr.Markdown('')
                rec_md = gr.Markdown('')
                export_msg = gr.Markdown('')
                export_file = gr.File(label='导出的 CSV（点上方按钮生成）')

                btn_refresh.click(refresh_dashboard, None, [cards, over_md, rec_md])
                btn_scan.click(do_scan, None, [scan_msg, cards, over_md, rec_md])
                btn_exp.click(do_export, None, [export_file, export_msg])
                demo.load(refresh_dashboard, None, [cards, over_md, rec_md])

        gr.Markdown(
            f'---\n*{STATION}　·　创意编程与智能设计课程项目　·　'
            f'数据库只保存 face_token，不保存人脸原图*')

    return demo


def bootstrap():
    db.init_db()
    if not db.query('SELECT id FROM person LIMIT 1'):
        try:
            import seed_demo
            seed_demo.seed()
            print('检测到空数据库，已自动生成演示数据。')
        except Exception as exc:
            print('生成演示数据失败：', exc)
    speech_service.cleanup_temp()


if __name__ == '__main__':
    bootstrap()
    print(f'当前模式：{"演示模式（未配置密钥）" if baidu_client.mock_mode() else "真实调用"}')
    build().launch(server_name='127.0.0.1', server_port=7860, inbrowser=True,
                   theme=gr.themes.Soft())

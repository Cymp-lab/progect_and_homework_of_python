# -*- coding: utf-8 -*-
"""生成《智递驿站——社区智能快递取件系统 项目计划书》"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SONG = '宋体'
HEI = '黑体'
MONO = 'Consolas'


# ---------------------------------------------------------------- 基础工具
def set_font(run, name=SONG, size=10.5, bold=False, color=None, mono=False):
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    if mono:
        rFonts.set(qn('w:ascii'), MONO)
        rFonts.set(qn('w:hAnsi'), MONO)
        rFonts.set(qn('w:eastAsia'), SONG)
    else:
        rFonts.set(qn('w:ascii'), name)
        rFonts.set(qn('w:hAnsi'), name)
        rFonts.set(qn('w:eastAsia'), name)


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_color)
    tcPr.append(shd)


def body(doc, text, indent=True, size=10.5, spacing=1.5, after=3, bold=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = spacing
    pf.space_after = Pt(after)
    pf.space_before = Pt(0)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    set_font(p.add_run(text), SONG, size, bold=bold)
    return p


def bullet(doc, text, size=10.5):
    """带项目符号的段落（用全角空格缩进模拟）"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(2)
    pf.left_indent = Pt(size * 2)
    pf.first_line_indent = Pt(-size)
    set_font(p.add_run('· ' + text), SONG, size)
    return p


def h(doc, text, level=1):
    p = doc.add_heading('', level=level)
    size = {1: 16, 2: 13.5, 3: 11.5}[level]
    set_font(p.add_run(text), HEI, size, bold=True, color=RGBColor(0, 0, 0))
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10 if level == 2 else 6)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.3
    pf.keep_with_next = True
    return p


def table(doc, headers, rows, widths=None, size=9, align_first_center=True):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, htext in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ''
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.1
        set_font(p.add_run(htext), HEI, size, bold=True)
        shade(cell, 'DCE6F1')
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ''
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.1
            if i == 0 and align_first_center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(p.add_run(str(val)), SONG, size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader')
    th.set(qn('w:val'), 'true')
    trPr.append(th)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 0.8
    return t


def code_block(doc, text, size=8.5):
    t = doc.add_table(rows=1, cols=1)
    t.style = 'Table Grid'
    t.autofit = False
    cell = t.rows[0].cells[0]
    cell.width = Cm(16)
    shade(cell, 'F4F4F4')
    for i, line in enumerate(text.split('\n')):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        set_font(p.add_run(line if line else ' '), MONO, size, mono=True)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 0.8
    return t


def add_toc(doc):
    p = doc.add_paragraph()
    run = p.add_run()
    begin = OxmlElement('w:fldChar')
    begin.set(qn('w:fldCharType'), 'begin')
    begin.set(qn('w:dirty'), 'true')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    sep = OxmlElement('w:fldChar')
    sep.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t')
    t.text = '（在此处右键 → 更新域，即可生成目录）'
    end = OxmlElement('w:fldChar')
    end.set(qn('w:fldCharType'), 'end')
    for e in (begin, instr, sep, t, end):
        run._r.append(e)


def add_page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    b = OxmlElement('w:fldChar'); b.set(qn('w:fldCharType'), 'begin')
    i = OxmlElement('w:instrText'); i.set(qn('xml:space'), 'preserve'); i.text = 'PAGE'
    e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), 'end')
    for x in (b, i, e):
        run._r.append(x)
    set_font(run, SONG, 9)


def page_break(doc):
    doc.add_page_break()


# ---------------------------------------------------------------- 建文档
doc = Document()

sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = Cm(2.4)
sec.right_margin = Cm(2.4)
sec.top_margin = Cm(2.5)
sec.bottom_margin = Cm(2.3)
add_page_number(sec)

# 正文默认样式
normal = doc.styles['Normal']
normal.font.name = SONG
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), SONG)

cp = doc.core_properties
cp.title = '智递驿站——社区智能快递取件系统 项目计划书'
cp.subject = '创意编程与智能设计 课程项目'
cp.author = ''

# ---------------------------------------------------------------- 封面
for _ in range(4):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run('智 递 驿 站'), HEI, 34, bold=True)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(10)
set_font(p.add_run('社区智能快递取件系统'), HEI, 18)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
set_font(p.add_run('——基于 Python、百度 AI 与 DeepSeek 大模型'), SONG, 12)

for _ in range(5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run('项 目 计 划 书'), HEI, 24, bold=True)

for _ in range(6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)

for label, value in [('课    程', '创意编程与智能设计'),
                     ('姓    名', '                    '),
                     ('学    号', '                    '),
                     ('班    级', '                    '),
                     ('指导教师', '                    ')]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    set_font(p.add_run(label + '：'), SONG, 12)
    set_font(p.add_run(value), SONG, 12)

for _ in range(4):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run('2026 年 11 月'), SONG, 12)

page_break(doc)

# ---------------------------------------------------------------- 目录
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(12)
set_font(p.add_run('目    录'), HEI, 18, bold=True)
add_toc(doc)
page_break(doc)

# ---------------------------------------------------------------- 一、项目背景与建设目标
h(doc, '一、项目背景与建设目标', 1)

h(doc, '1.1 项目背景', 2)
body(doc, '随着电商与即时物流的普及，社区快递驿站的日均到件量持续攀升。目前多数驿站仍采用"短信取件码 + 店员口头核对"的方式：居民报码、店员翻找、签字确认。这种方式存在四个突出问题。')
bullet(doc, '错取与冒领：取件码一旦被他人获知，包裹就可能被冒领，事后难以追溯责任。')
bullet(doc, '高峰期排队：放学、下班时段取件集中，人工核对速度慢，队伍排出店门。')
bullet(doc, '超时件积压：包裹入库后缺少主动提醒机制，长期占用货架，驿站空间紧张。')
bullet(doc, '代取缺乏凭证：家人、邻居代取时仅凭口头说明，责任边界不清，出现纠纷无从查证。')
body(doc, '与此同时，人脸识别、OCR、语音识别与语音合成等 AI 能力已经可以通过开放平台以很低的成本调用。这意味着，一个由个人开发者在课程周期内完成的小型智能取件系统，在技术上是完全可行的。本项目正是在这一背景下提出。')

h(doc, '1.2 建设目标', 2)
body(doc, '本项目拟开发一套面向社区驿站的轻量级智能取件系统"智递驿站"，达成以下目标：')
table(doc,
      ['编号', '目标', '衡量标准'],
      [['G1', '双因子取件', '人脸 1:N 识别 + 取件码/手机尾号校验，单件取件耗时不超过 10 秒'],
       ['G2', '防冒领可追溯', '每次取件记录"谁、何时、哪台终端、何种方式、识别相似度"，可事后审计'],
       ['G3', '代取授权', '居民可为指定包裹生成一次性代取授权码，代取人凭授权码 + 本人人脸取件'],
       ['G4', '超时提醒', '入库满 24 小时未取，自动生成待提醒清单并以语音与界面方式输出'],
       ['G5', '语音交互', '居民说出"我还有几个包裹"，系统识别后查询并语音播报结果'],
       ['G6', '全流程留痕', '包裹状态每次变更均写入操作日志，可按人、按时间回溯'],
       ['G7', '智能问答', '自然语言询问包裹、超时与规则；大模型不可用时自动回退关键词规则，演示不中断']],
      widths=[1.4, 3.4, 11.4])

h(doc, '1.3 项目建设边界', 2)
body(doc, '为避免范围失控，明确本项目"做"与"不做"的边界：')
body(doc, '本项目要做的：核心取件闭环（入库—识别—核验—出库）、代取授权、超时提醒、语音查询、管理端统计与导出、异常包裹登记。')
body(doc, '本项目不做的：真实闸机与门禁硬件联动、在线支付、短信/微信真实推送（以本地语音播报与日志模拟）、多驿站集群部署。')
body(doc, '大模型只做只读问答：可以查询包裹、超时与业务规则，但不能执行取件、修改状态或替代人脸/取件码核验，避免把业务判断交给不可控的生成式模型。')
body(doc, '上述不做项均需要硬件设备或第三方经营资质，超出课程项目周期与个人开发条件；但它们的缺失不影响核心业务逻辑的完整性与可演示性。')

h(doc, '1.4 课程知识在本项目中的落地', 2)
body(doc, '本项目的技术内容与课程进度一一对应，并非"另起炉灶"：')
bullet(doc, '第 2 讲（Python 知识入门）：变量与数据类型用于包裹编号、取件码、状态常量；输入输出对应终端交互与结果播报；if 条件语句构成取件码校验、阈值判断；for 循环构成批量超时扫描。')
bullet(doc, '第 3—7 讲（Python 编程进阶）：列表与字典组织多件包裹与识别结果；函数把"调用 AI 接口"与"写业务规则"分离；文件读写承载配置与日志；异常处理保证网络失败或额度耗尽时系统不崩溃；模块化形成 services / views / utils 三层目录。')
bullet(doc, '第 8—11 讲（基于 AI 开放平台）：百度智能云提供人脸检测与注册、人脸 1:N 搜索、运单 OCR、短语音识别、语音合成五项核心能力，构成本系统的"识别引擎"。在此基础上接入 DeepSeek 大模型，负责自然语言理解与只读工具调用，形成"识别 + 理解"的双引擎。')

page_break(doc)

# ---------------------------------------------------------------- 二、需求分析
h(doc, '二、需求分析', 1)

h(doc, '2.1 用户角色', 2)
table(doc,
      ['角色', '典型身份', '核心诉求', '主要操作'],
      [['居民收货人', '社区业主、租户', '快速取件、包裹安全', '刷脸取件、查件、授权代取'],
       ['代取人', '家人、邻居、同事', '凭证清晰、责任明确', '输入授权码 + 确认代取人身份'],
       ['驿站店员', '驿站工作人员', '入库高效、异常可登记', '拍照入库、手动录入、异常上报'],
       ['系统管理员', '驿站负责人', '数据统计、参数可控', '查看报表、配置阈值、导出记录']],
      widths=[2.6, 4.0, 4.4, 5.2])

h(doc, '2.2 典型使用场景', 2)
table(doc,
      ['编号', '场景', '场景描述'],
      [['S1', '刷脸取件', '居民站在终端前，系统识别人脸，列出其名下待取包裹，确认后出库并语音播报"取件成功，还剩 1 件"。'],
       ['S2', '取件码兜底', '光线不佳或未注册人脸时，输入取件码 + 手机尾号完成取件，记录方式为 code。'],
       ['S3', '他人代取', '原收货人在界面为指定包裹生成 6 位一次性授权码；代取人输入授权码并确认本人身份。'],
       ['S4', '包裹入库', '店员对运单拍照，OCR 自动提取运单号与手机尾号，人工确认后分配货架号入库。'],
       ['S5', '超时提醒', '系统扫描入库超过 24 小时的包裹，生成提醒清单并语音播报。'],
       ['S6', '异常登记', '包裹破损或错投时，店员登记异常类型与照片，包裹状态置为异常。'],
       ['S7', '语音查询', '居民说"我有几个包裹"，系统识别语音、查询并播报包裹数量与货架位置。']],
      widths=[1.4, 2.8, 12.0])

h(doc, '2.3 功能需求清单', 2)
table(doc,
      ['编号', '功能名称', '说明要点', '优先级', '对应讲次'],
      [['F01', '居民登记与人脸注册', '录入姓名/手机号/房号并采集人脸', '高', '第 2、8 讲'],
       ['F02', '人脸检测与质量校验', '单人脸、置信度、人脸占比校验', '高', '第 8 讲'],
       ['F03', '运单拍照 OCR 入库', '自动提取运单号与手机尾号', '高', '第 9 讲'],
       ['F04', '手动入库与货架分配', 'OCR 失败时人工补录', '中', '第 3 讲'],
       ['F05', '刷脸 1:N 取件', '识别本人并列出待取包裹', '高', '第 8 讲'],
       ['F06', '取件码兜底取件', '取件码 + 手机尾号双校验', '高', '第 2 讲'],
       ['F07', '代取授权', '一次性授权码，限时有效', '中', '第 4 讲'],
       ['F08', '超时扫描与提醒', '24 小时未取自动标记', '中', '第 2、6 讲'],
       ['F09', '语音查询与播报', '识别语音、查询、合成播报', '中', '第 10、11 讲'],
       ['F10', '状态流转与操作日志', '待取/已取/过期/退回全留痕', '高', '第 5 讲'],
       ['F11', '取件记录查询与导出', '按时间/人员/方式筛选并导出 CSV', '中', '第 6 讲'],
       ['F12', '统计看板', '日取件量、超时率、代取占比', '中', '第 7 讲'],
       ['F13', '阈值与参数配置', '人脸阈值、超时时长可调', '低', '第 5 讲'],
       ['F14', '异常包裹登记', '破损、错投、退回登记', '低', '第 3 讲'],
       ['F15', '智能助手（大模型）', '自然语言查询包裹/超时/规则，只读工具调用，规则兜底', '中', '扩展']],
      widths=[1.3, 4.4, 5.9, 1.6, 2.4])

h(doc, '2.4 非功能需求', 2)
table(doc,
      ['类别', '具体要求'],
      [['性能', '单次人脸识别端到端 ≤ 3 秒（不含排队）；入库 OCR ≤ 5 秒；页面首屏 ≤ 2 秒'],
       ['可用性', '断网或百度接口异常时，自动降级为取件码模式并给出明确提示；大模型不可用时自动回退关键词规则，不出现白屏或崩溃'],
       ['安全性', '各服务的 APP_ID / API_KEY / SECRET_KEY 不写入源码，统一从环境变量读取；店员账号口令加盐哈希存储'],
       ['隐私保护', '人脸仅保存百度返回的 face_token，不保存原始照片；大模型只接收查询文本与脱敏结果，不接收人脸图片；提供注销与数据删除入口'],
       ['合规性', '注册页明示信息用途并取得同意；遵循最小必要原则；数据仅用于本驿站取件业务'],
       ['可维护性', '分层目录结构、统一日志格式、配置与代码分离，便于后续增加新功能'],
       ['兼容性', 'Windows 10/11 本机运行；浏览器使用 Chrome 或 Edge']],
      widths=[2.6, 13.6])

page_break(doc)

# ---------------------------------------------------------------- 三、系统总体设计
h(doc, '三、系统总体设计', 1)

h(doc, '3.1 系统架构', 2)
body(doc, '系统采用四层结构，自下而上依次为数据层、能力层、业务层与交互层。交互层只负责"取输入、给结果"，业务层承载全部判断规则，能力层把百度 AI 接口封装成稳定的函数，数据层负责持久化。这样分层的好处是：更换界面（如改成手机页面）或更换 AI 服务商时，只需改动一层。')
code_block(doc, """[交互层]  Gradio Web 页面：取件 / 入库 / 代取 / 统计 / 语音 / AI 助手
              |
              v
[业务层]  Python 业务逻辑：身份核验 · 取件规则 · 超时计算 · 统计
              |
    +---------+---------+
    v         v         v
[能力层]   [数据层]   [文件存储]
百度 AI     SQLite     运单照片
人脸/OCR    业务表     语音文件
语音/ASR    操作日志   导出报表
DeepSeek 大模型（只读工具）""")
table(doc,
      ['层次', '职责', '主要实现'],
      [['交互层', '页面渲染、事件响应、结果展示与语音播放', 'Gradio Blocks；按功能拆分为多个 Tab'],
       ['业务层', '身份核验、取件与代取规则、超时判定、统计聚合、异常处理', '纯 Python 函数与类，不直接依赖界面'],
       ['能力层', '封装百度 AI 的人脸、OCR、语音接口与大模型问答，统一错误码与降级', 'baidu-aip SDK + httpx + services 模块'],
       ['数据层', '业务数据持久化、日志写入、配置读取', 'SQLite（sqlite3 标准库）+ config.json']],
      widths=[2.2, 7.4, 6.6])

h(doc, '3.2 技术选型', 2)
table(doc,
      ['用途', '技术', '版本', '选择理由'],
      [['开发语言', 'Python', '3.10+', '课程讲授语言，生态成熟，SDK 支持好'],
       ['界面', 'Gradio', '6.x', '纯 Python 即可生成 Web 界面，支持摄像头、麦克风与聊天组件，无需前端知识'],
       ['AI 能力', 'baidu-aip', '4.x', '百度 AI 官方 Python SDK；人脸/OCR/语音可分应用配置独立密钥'],
       ['大模型', 'DeepSeek Chat', 'deepseek-chat', '中文自然语言理解与工具调用，OpenAI 兼容，按量计费、成本低'],
       ['音频转码', 'imageio-ffmpeg', '0.8.x', '把浏览器录制的 webm/ogg 转成 16k 单声道 WAV，满足 ASR 输入要求'],
       ['HTTP 客户端', 'httpx', '0.27+', '调用大模型接口，统一超时与异常处理'],
       ['数据库', 'SQLite', '3', '标准库自带，零配置，单文件便于提交与演示'],
       ['图像处理', 'Pillow', '10.x', '图片压缩与格式转换，满足接口大小限制'],
       ['配置管理', 'python-dotenv', '1.x', '多服务密钥与参数从 .env 读取，避免硬编码'],
       ['统计展示', 'Gradio Markdown', '内置', '字符柱状图与指标卡，无需额外绘图依赖，部署更轻'],
       ['打包（可选）', 'PyInstaller', '6.x', '将系统打包为 exe，便于在驿站电脑上部署']],
      widths=[2.6, 3.0, 2.0, 8.6])

h(doc, '3.3 工程目录结构', 2)
code_block(doc, """智递驿站/
├── app.py                  # 程序入口：组装 Gradio 界面与各页签
├── config.json             # 阈值、超时时长等非敏感配置
├── .env / .env.example     # 百度与大模型密钥（.env 不提交）
├── seed_demo.py            # 演示数据生成
├── 启动.bat                # 一键启动
├── 重置演示数据.bat        # 恢复初始演示数据
├── services/               # 能力层 + 业务层
│   ├── baidu_client.py     # 按服务创建 AipFace / AipOcr / AipSpeech 实例
│   ├── face_service.py     # 人脸检测、注册、搜索、删除
│   ├── ocr_service.py      # 快递面单识别、通用文字识别、字段提取
│   ├── speech_service.py   # 语音识别（ASR）、音频转码、语音合成（TTS）
│   ├── llm_service.py      # DeepSeek 问答、只读工具调用、规则兜底
│   └── parcel_service.py   # 入库、取件、代取、超时扫描、统计导出
├── utils/
│   ├── db.py               # 建库建表、连接管理、SQL 封装
│   ├── config.py           # 业务参数与多服务密钥读取
│   ├── validators.py       # 手机号、取件码、运单号校验
│   ├── timeutil.py         # 时间格式化与时长计算
│   └── logger.py           # 统一日志
├── data/
│   ├── station.db          # SQLite 数据库
│   ├── temp/               # 临时图片与音频
│   ├── export/             # 导出的报表
│   └── app.log             # 运行日志
├── tests/test_flow.py      # 业务流程测试（离线、演示模式）
└── requirements.txt""")

h(doc, '3.4 核心流程：刷脸取件', 2)
body(doc, '以最具代表性的"刷脸取件"为例，一次完整的交互由以下步骤构成：')
table(doc,
      ['步骤', '处理内容', '失败时的分支'],
      [['1', '用户在取件页触发摄像头抓拍或上传照片', '—'],
       ['2', '调用人脸检测，校验是否为单人脸、置信度是否达标', '不合格 → 提示重拍或改用取件码'],
       ['3', '调用人脸搜索（1:N），返回 user_id 与相似度 score', '未命中 → 提示未注册或改用取件码'],
       ['4', '按阈值判定：score ≥ 90 直接通过；85 ≤ score < 90 要求补输手机尾号', '补输错误 → 记一次失败，超 3 次转人工'],
       ['5', '查询该用户名下状态为"待取"的包裹清单', '无包裹 → 语音播报"暂无待取包裹"'],
       ['6', '用户确认取件，写入取件记录，包裹状态置为"已取"', '—'],
       ['7', '语音合成播报取件结果，界面刷新剩余包裹', '—']],
      widths=[1.2, 9.4, 5.6])
body(doc, '工程注意：百度人脸库写入后约需 30 秒完成索引同步，刚登记或重新采集的人脸应立即提示"稍后再试"，避免误判为识别失败。')

page_break(doc)

# ---------------------------------------------------------------- 四、功能模块详细设计
h(doc, '四、功能模块详细设计', 1)

h(doc, '4.1 居民登记与人脸库', 2)
body(doc, '功能描述：为社区居民建立身份档案并登记人脸，作为后续刷脸取件的比对底库。')
body(doc, '输入：姓名、手机号、楼栋房号、人脸照片（摄像头抓拍或上传）。')
body(doc, '处理流程：调用人脸检测接口 → 校验单人脸、置信度 ≥ 80、人脸区域占画面比例 ≥ 1/10 → 通过后调用人脸注册接口，以居民 ID 作为 userId 注册到 group_id = "station_community" → 保存返回的 face_token 与档案信息。')
body(doc, '关键规则：同一居民重复注册时，先调用删除接口再重新注册，避免底库出现重复人脸；注册失败不得写入 person 表，保证"有档案必有人脸"。')
body(doc, '异常处理：检测不到人脸或识别到多张脸时给出具体提示；图片超过 2MB 先用 Pillow 压缩再上传。')

h(doc, '4.2 包裹入库（运单 OCR）', 2)
body(doc, '功能描述：店员对运单拍照，系统自动提取关键字段并完成入库，减少手工录入。')
body(doc, '处理流程：运单照片 → 调用运单识别/通用文字识别 → 用正则表达式提取运单号（10—20 位字母数字）与手机号后四位 → 按手机号匹配合适的收货人 → 按运单号计算货架号（A—F 排 × 1—6 层）→ 生成 6 位去重取件码 → 写入 parcel 表。')
body(doc, '降级方案：OCR 置信度低于 0.8 或字段缺失时，界面保留识别结果供人工修改，不允许"带着错误数据直接入库"。')
body(doc, '说明：取件码在本项目中仅在界面显示与语音给出，不接入真实短信网关。')

h(doc, '4.3 刷脸取件', 2)
body(doc, '功能描述：系统核心功能，居民无需报码，刷脸即可看到自己名下的待取包裹并完成取件。')
body(doc, '判定规则：相似度 ≥ 90 视为高置信直接放行；85 ≤ 相似度 < 90 视为中置信，追加"手机尾号后 4 位"二次校验；低于 85 视为未识别，引导使用取件码。这一分级策略是本系统"防冒领"设计的关键——单靠人脸不足以覆盖照片攻击，单靠取件码又容易泄露，两者结合才形成双因子。')
body(doc, '留痕要求：无论成功与否，均记录识别方式、相似度、时间与终端；同一人 10 分钟内连续 3 次失败自动锁定该终端 5 分钟，防止试探。')

h(doc, '4.4 取件码兜底', 2)
body(doc, '功能描述：当人脸识别不可用（未注册、光线差、设备故障）时，提供备用通道，保证业务不中断。')
body(doc, '校验规则：取件码 + 手机号后 4 位必须同时匹配同一包裹，且包裹状态为"待取"、未超过 72 小时；校验通过后记录方式为 code。')

h(doc, '4.5 代取授权', 2)
body(doc, '功能描述：解决"家人代取无凭证"的痛点。原收货人在界面中选择目标包裹，生成 6 位一次性授权码；代取人输入授权码，并在已登记居民中选择本人，系统核销后同时记录两边信息。代取人需先在系统中登记；未登记时可由店员先走居民登记流程。')
body(doc, '规则：授权码 10 分钟内有效、仅可使用一次、仅绑定指定包裹；超时或已用则提示无效。记录方式为 proxy，并同时记录原收货人与代取人，责任清晰。')

h(doc, '4.6 超时提醒', 2)
body(doc, '功能描述：定期扫描长时间未取的包裹，主动提醒，缓解货架积压。')
body(doc, '规则：入库满 24 小时未取 → 标记为"超时"，写入提醒记录并在界面高亮、语音播报"当前有 N 件包裹超时未取"；满 72 小时 → 标记为"过期"，由管理员确认后退回。')

h(doc, '4.7 语音助手', 2)
body(doc, '功能描述：居民用自然语言查询包裹情况，系统语音答复，兼顾老年居民与双手不便的场景。')
body(doc, '处理流程：录音 → 自动转码为 16k 单声道 WAV → 短语音识别得到文本 → 优先交给大模型理解：模型按需调用只读工具（按姓名查包裹、查超时清单、取件码查位置、查业务规则）→ 生成 2—4 句口语化回答 → 语音合成播报；界面同步显示文字，保证"听得到也看得到"。')
body(doc, '兜底设计：未配置大模型密钥或调用失败时，自动回退到关键词规则（是否有包裹、几个、在哪、是否超时），保证演示与业务不中断。')
body(doc, '边界说明：大模型只负责理解与组织语言，所有包裹数据均来自工具查询，不允许编造；模型不能执行取件或修改状态。')

h(doc, '4.8 智能助手（大模型只读问答）', 2)
body(doc, '功能描述：独立的「AI 助手」页签，支持多轮自然语言对话，回答包裹查询、超时情况、取件码位置与驿站规则，适合演示与日常咨询。')
body(doc, '工具清单：')
table(doc,
      ['工具', '作用', '是否只读'],
      [['query_parcels', '按居民姓名查询待取包裹、货架与存放时长', '是'],
       ['station_overview', '查询今日取件、待取、超时、代取占比、在册居民数', '是'],
       ['overtime_parcels', '查询超时包裹清单', '是'],
       ['lookup_pickup', '用取件码 + 手机尾号查询位置与状态（不执行取件）', '是'],
       ['station_rules', '查询超时/过期、代取、刷脸阈值等规则', '是']],
      widths=[4.0, 10.2, 2.4])
body(doc, '安全设计：工具全部只读；系统提示禁止编造运单号与货架号；不向模型发送人脸图片、密钥或完整手机号；未配置密钥或接口异常时回退关键词规则并明确提示。')
body(doc, '可替换性：采用 OpenAI 兼容接口，更换模型只需修改 .env 中的 LLM_BASE_URL 与 LLM_MODEL，业务代码无需改动。')

h(doc, '4.9 管理后台与统计', 2)
body(doc, '功能描述：面向驿站负责人，提供经营数据与异常处理入口。')
body(doc, '内容：今日取件量、待取量、超时率、代取占比四张指标卡；近 7 日取件趋势图；按时间/人员/方式筛选的记录列表，支持导出 CSV；人脸阈值、超时时长等参数配置；异常包裹处理。')

page_break(doc)

# ---------------------------------------------------------------- 五、数据库设计
h(doc, '五、数据库设计', 1)

h(doc, '5.1 设计说明', 2)
body(doc, '采用 SQLite 单文件数据库，表结构遵循第三范式，字段命名统一使用小写下划线风格。时间统一存为 ISO 8601 字符串（如 2026-11-15 14:30:00），便于比较与导出。SQLite 默认不开启外键约束，因此关联完整性由业务层代码保证，并在关键字段上建立索引。')

h(doc, '5.2 数据表结构', 2)

h(doc, '（1）person —— 居民档案表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '居民编号'],
       ['name', 'TEXT', 'NOT NULL', '姓名'],
       ['phone', 'TEXT', 'UNIQUE, NOT NULL', '手机号，用于匹配包裹'],
       ['building', 'TEXT', '', '楼栋房号'],
       ['face_token', 'TEXT', '', '百度返回的人脸标识'],
       ['group_id', 'TEXT', '', '人脸库分组，固定为 station_community'],
       ['status', 'TEXT', '', 'active / disabled'],
       ['created_at', 'TEXT', '', '登记时间']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（2）parcel —— 包裹表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '包裹编号'],
       ['tracking_no', 'TEXT', 'UNIQUE, NOT NULL', '运单号'],
       ['company', 'TEXT', '', '快递公司'],
       ['receiver_id', 'INTEGER', 'FK → person.id', '收货人'],
       ['pickup_code', 'TEXT', 'NOT NULL', '6 位取件码'],
       ['shelf_no', 'TEXT', '', '货架位置，如 C3'],
       ['status', 'TEXT', 'NOT NULL', '待取 / 已取 / 超时 / 过期 / 异常 / 退回'],
       ['in_time', 'TEXT', 'NOT NULL', '入库时间'],
       ['out_time', 'TEXT', '', '出库时间'],
       ['image_path', 'TEXT', '', '运单照片路径']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（3）pickup_record —— 取件记录表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '记录编号'],
       ['parcel_id', 'INTEGER', 'FK → parcel.id', '包裹'],
       ['person_id', 'INTEGER', 'FK → person.id', '实际取件人'],
       ['method', 'TEXT', 'NOT NULL', 'face / code / proxy / manual'],
       ['score', 'REAL', '', '人脸相似度，非人脸方式为空'],
       ['operator', 'TEXT', '', '经办店员，自助取件为空'],
       ['ts', 'TEXT', 'NOT NULL', '取件时间']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（4）proxy_auth —— 代取授权表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '授权编号'],
       ['parcel_id', 'INTEGER', 'FK → parcel.id', '被授权包裹'],
       ['owner_id', 'INTEGER', 'FK → person.id', '原收货人'],
       ['proxy_id', 'INTEGER', '', '代取人，取件时回填'],
       ['auth_code', 'TEXT', 'NOT NULL', '6 位一次性授权码'],
       ['expire_at', 'TEXT', 'NOT NULL', '过期时间，默认生成后 10 分钟'],
       ['used', 'INTEGER', 'DEFAULT 0', '0 未使用 / 1 已使用']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（5）notice_log —— 提醒记录表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '提醒编号'],
       ['parcel_id', 'INTEGER', 'FK → parcel.id', '包裹'],
       ['type', 'TEXT', '', 'overtime / expire / arrive'],
       ['channel', 'TEXT', '', 'voice / ui / log'],
       ['content', 'TEXT', '', '播报文本'],
       ['ts', 'TEXT', '', '提醒时间']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（6）account —— 员工账号表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '账号编号'],
       ['username', 'TEXT', 'UNIQUE, NOT NULL', '登录名'],
       ['pwd_hash', 'TEXT', 'NOT NULL', '加盐哈希后的口令'],
       ['salt', 'TEXT', 'NOT NULL', '随机盐值'],
       ['role', 'TEXT', '', 'staff / admin'],
       ['created_at', 'TEXT', '', '创建时间']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '（7）operation_log —— 操作日志表', 3)
table(doc,
      ['字段', '类型', '约束', '说明'],
      [['id', 'INTEGER', 'PK, 自增', '日志编号'],
       ['actor', 'TEXT', '', '操作者（居民 ID / 账号名）'],
       ['action', 'TEXT', '', 'register / inbound / pickup / proxy / expire / delete'],
       ['target', 'TEXT', '', '操作对象，如包裹 ID'],
       ['detail', 'TEXT', '', '补充说明，JSON 字符串'],
       ['ts', 'TEXT', '', '操作时间']],
      widths=[3.0, 2.4, 4.0, 6.8])

h(doc, '5.3 关键 SQL 与索引', 2)
code_block(doc, """-- 扫描超时包裹（供超时提醒模块调用）
SELECT p.id, p.tracking_no, p.shelf_no, u.name, u.phone
FROM parcel p JOIN person u ON p.receiver_id = u.id
WHERE p.status = '待取'
  AND datetime(p.in_time) <= datetime('now', 'localtime', '-24 hours');

-- 某居民的全部待取包裹
SELECT tracking_no, shelf_no, pickup_code, in_time
FROM parcel WHERE receiver_id = ? AND status IN ('待取','超时')
ORDER BY in_time;

-- 索引：最常用的两个查询维度
CREATE INDEX idx_parcel_status  ON parcel(status);
CREATE INDEX idx_pickup_ts      ON pickup_record(ts);
CREATE INDEX idx_person_phone   ON person(phone);""")

page_break(doc)

# ---------------------------------------------------------------- 六、AI 能力集成
h(doc, '六、AI 能力集成方案（百度 AI + 大模型）', 1)

h(doc, '6.1 能力映射', 2)
table(doc,
      ['能力', '百度接口 / SDK 方法', '在本系统中的作用'],
      [['人脸检测', 'face/v3/detect → client.detect', '校验注册照片与取件照片质量，过滤无人脸、多张脸、过模糊图片'],
       ['人脸注册', 'face/v3/add → client.addUser', '建立社区居民人脸底库，以居民 ID 作为 userId'],
       ['人脸搜索', 'face/v3/search → client.search', '1:N 识别取件人身份，返回 user_id 与相似度'],
       ['人脸删除', 'face/v3/delete → client.deleteUser', '居民注销、重复注册前清理旧底库'],
       ['运单识别', '快递面单识别 client.waybill / 通用文字识别 client.basicGeneral', '优先用面单结构化字段，失败时回退通用识别 + 正则提取运单号、手机号'],
       ['语音识别', '短语音识别标准版 → client.asr', '把"我有几个包裹"等语句转为文本'],
       ['语音合成', '语音合成 → client.synthesis', '播报取件结果、超时提醒、异常提示'],
       ['大模型问答', 'DeepSeek Chat /chat/completions（OpenAI 兼容）→ httpx + 工具调用', '理解自然语言，按需调用只读工具查询包裹/超时/规则并生成回答']],
      widths=[2.4, 7.0, 6.8])
body(doc, '说明：百度五项接口均可在百度智能云控制台免费开通，创建应用后获得 APP_ID、API_KEY、SECRET_KEY 三要素。本项目的人脸、OCR、语音分属三个应用，因此支持在 .env 里分别配置 FACE_*、OCR_*、SPEECH_*；某组缺失时只有该服务降级为模拟。大模型使用独立的 LLM_API_KEY，不填也能运行。各接口的具体免费额度以控制台当时公布为准。')
body(doc, '语音链路的补充：浏览器麦克风通常录制为 webm/ogg，采样率也不固定，因此 ASR 前会先用 imageio-ffmpeg 自带的 ffmpeg 转成 16k 单声道 WAV，再送百度接口。')

h(doc, '6.2 接口封装', 2)
body(doc, '能力层把所有网络请求封装为普通函数，业务层只关心"成功返回什么、失败怎么办"，不关心 HTTP 细节。函数签名如下：')
code_block(doc, """# services/face_service.py
def detect(img_bytes: bytes) -> dict:
    \"\"\"人脸检测。返回 {ok, count, score, message}\"\"\"

def register(person_id: int, name: str, img_bytes: bytes) -> dict:
    \"\"\"人脸注册。返回 {ok, face_token}；重复注册前自动删除旧人脸\"\"\"

def search(img_bytes: bytes, threshold: float = 85.0) -> dict:
    \"\"\"1:N 搜索。返回 {ok, person_id, score}；未命中时 ok=False\"\"\"

# services/ocr_service.py
def extract_waybill(img_bytes: bytes) -> dict:
    \"\"\"运单识别。返回 {ok, tracking_no, phone_tail, company, raw_text}\"\"\"

# services/speech_service.py
def asr(audio) -> str:
    \"\"\"短语音识别。接受路径或字节流，自动转成 16k WAV；失败返回空串\"\"\"

def tts(text: str) -> str | None:
    \"\"\"语音合成。成功返回 mp3 文件路径，失败返回 None\"\"\"

# services/llm_service.py
def ask(text: str, history: list | None = None) -> str | None:
    \"\"\"大模型问答。未配置密钥或调用失败返回 None，由调用方回退规则\"\"\"

def execute_tool(name: str, args: dict) -> dict:
    \"\"\"执行只读查询工具（包裹/超时/取件码/规则）\"\"\"""")

h(doc, '6.3 阈值与判定策略', 2)
table(doc,
      ['场景', '阈值 / 条件', '处理方式'],
      [['人脸注册', '单人脸，置信度 ≥ 80，人脸占比 ≥ 1/10', '不满足则提示重拍，不写入数据库'],
       ['刷脸取件', '相似度 ≥ 90', '直接放行'],
       ['刷脸取件', '85 ≤ 相似度 < 90', '追加手机尾号后 4 位二次校验'],
       ['刷脸取件', '相似度 < 85', '视为未识别，引导取件码'],
       ['运单 OCR', '关键字段缺失或置信度 < 0.8', '保留原值供人工修正后再入库'],
       ['人脸库同步', '注册/重新采集后约 30 秒', '提示稍后再试，避免误判为识别失败'],
       ['大模型可用性', '未配置 LLM_API_KEY、401 或请求超时', '回退关键词规则并明确提示，不阻塞取件'],
       ['大模型权限', '仅注册只读查询工具', '不能执行取件、不能修改任何业务数据'],
       ['连续失败', '同一终端 10 分钟内 3 次失败', '锁定 5 分钟并记录日志']],
      widths=[3.2, 7.0, 6.0])

h(doc, '6.4 配额、异常与降级', 2)
body(doc, '百度接口采用"免费额度 + 超量计费"模式，且可能因网络抖动、鉴权过期、并发限制而失败。系统必须做到"接口挂了业务不挂"，因此所有调用统一走以下异常处理与降级策略：')
table(doc,
      ['异常类型', '表现', '处理与降级'],
      [['额度耗尽 / 请求超限', '返回错误码 17、18、19 等', '捕获后提示"识别服务繁忙"，自动切换到取件码模式，并记录待办'],
       ['鉴权失败', '错误码 110 / 111', '提示管理员检查密钥配置，界面显示醒目告警'],
       ['网络超时', '请求超过 8 秒无响应', '重试 1 次，仍失败则降级，不阻塞界面'],
       ['图片过大', 'SDK 直接报错', '上传前用 Pillow 压缩至 2MB 以内、最短边不超过 1920 像素'],
       ['语音合成失败', '返回空字节', '改为屏幕文字提示，保证流程可继续'],
       ['大模型未配置/鉴权失败', 'LLM_API_KEY 为空或 401', '自动回退关键词规则，界面提示"规则回答"'],
       ['大模型超时/限流', '请求超时或返回限流错误', '回退关键词规则，不阻塞其他功能'],
       ['浏览器录音格式不兼容', 'webm/ogg 或非 16k 采样率', 'imageio-ffmpeg 转成 16k 单声道 WAV 后再识别']],
      widths=[3.4, 5.4, 7.4])
body(doc, '此外，开发与答辩演示阶段应优先使用本地缓存的样例数据，避免在演示现场大量消耗免费额度。大模型与百度接口相互独立，任一方不可用都不影响核心取件闭环。')

h(doc, '6.5 隐私与合规', 2)
bullet(doc, '知情同意：注册页面以简短文字告知采集人脸的用途（仅用于本驿站取件核验）、保存内容与保存期限，用户确认后方可采集。')
bullet(doc, '最小必要：数据库只保存 face_token，不保存原始人脸照片；运单照片在入库后 30 天自动清理。')
bullet(doc, '可删除：居民可申请注销，系统调用删除接口清除底库并删除档案，日志保留操作痕迹但脱敏。')
bullet(doc, '权限隔离：店员仅能查看取件必需信息（姓名、楼栋、取件码）；导出功能不包含任何人脸数据。')
bullet(doc, '大模型最小化：只向模型发送用户问题与必要的查询结果，不发送人脸图片、密钥或完整手机号；只读工具不能修改业务数据。')
bullet(doc, '密钥管理：三套百度密钥与大模型密钥统一存放于 .env，不进入代码仓库；提交作业时提供 .env.example 示例文件。')

page_break(doc)

# ---------------------------------------------------------------- 七、开发计划
h(doc, '七、开发计划与里程碑', 1)

h(doc, '7.1 开发策略', 2)
body(doc, '整体遵循"先单点、再纵向、后横向"的策略，避免一开始就写大而全的框架却跑不通任何一个功能：')
bullet(doc, '第一阶段（单点验证）：为各类 AI 接口（人脸、OCR、语音、大模型）各写一个独立验证脚本，确认鉴权、参数、返回结构都正确，此阶段不写界面。')
bullet(doc, '第二阶段（纵向打通）：只做"登记—入库—刷脸取件"这一条最短路径，跑通后再补其他分支。')
bullet(doc, '第三阶段（横向扩展）：增加代取、超时提醒、语音助手、统计看板与异常处理。')

h(doc, '7.2 周计划', 2)
table(doc,
      ['周次', '时间', '主要任务', '阶段产出'],
      [['第 1 周', '11.16—11.22', '环境搭建；百度智能云账号与应用开通；各 AI 接口验证脚本；数据库建表；Gradio 界面骨架',
        '可调用人脸/OCR/语音/大模型的命令行 Demo'],
       ['第 2 周', '11.23—11.29', '居民登记与人脸库；运单 OCR 入库；手动入库与货架分配；基础校验工具',
        '数据可录入、可查询'],
       ['第 3 周', '11.30—12.06', '刷脸取件主流程；取件码兜底；代取授权；状态流转与操作日志',
        '核心取件闭环可用'],
       ['第 4 周', '12.07—12.13', '超时提醒；语音助手与大模型智能助手；统计看板；异常处理与降级；功能测试',
        '功能完整、可演示'],
       ['缓冲周', '12.14—12.20', '联调与缺陷修复；演示视频录制；计划书定稿；答辩材料准备', '最终交付']],
      widths=[1.8, 3.2, 8.0, 3.2])
body(doc, '说明：以上时间以 2026 年 11 月 16 日为起点编排，共四周加一周缓冲。若课程实际提交时间提前，可将"统计看板"与"异常登记"列为可裁剪项，保证核心闭环优先交付。')

h(doc, '7.3 里程碑', 2)
table(doc,
      ['里程碑', '内容', '验收方式'],
      [['M1', '各类 AI 接口调用成功', '人脸/OCR/语音/大模型脚本各返回一次正确结果'],
       ['M2', '数据录入闭环', '能登记 3 名居民、入库 5 件包裹并正确查询'],
       ['M3', '取件闭环', '刷脸与取件码两种方式均可取件并留痕'],
       ['M4', '功能完整', '代取、超时、语音、统计全部可用'],
       ['M5', '最终验收', '按第八章验收清单逐项通过']],
      widths=[2.0, 7.0, 7.2])

h(doc, '7.4 工作量估算', 2)
table(doc,
      ['模块', '预估人日', '难度'],
      [['环境与接口验证', '2', '低'],
       ['数据库与工具层', '1.5', '低'],
       ['居民登记与人脸库', '2', '中'],
       ['包裹入库与 OCR 解析', '2', '中'],
       ['刷脸取件与兜底', '3', '中高'],
       ['代取授权', '1.5', '中'],
       ['超时提醒与语音助手', '2', '中'],
       ['统计看板与导出', '1.5', '低'],
       ['智能助手（大模型工具调用）', '1.5', '中'],
       ['测试、修缺陷与文档', '2.5', '中'],
       ['合计', '19.5 人日', '约四周（每周 4—5 个有效人日）']],
      widths=[6.0, 3.0, 7.2])

h(doc, '7.5 当前实施进度（2026-11-27）', 2)
table(doc,
      ['事项', '状态', '说明'],
      [['百度人脸 / OCR / 语音真实调用', '已完成', '三类接口均已实测通过；语音含 webm 转码'],
       ['三套密钥独立配置', '已完成', '.env 支持 FACE_* / OCR_* / SPEECH_*，缺失时单服务降级'],
       ['DeepSeek 智能助手', '已完成', '只读工具调用、多轮对话、规则兜底均已实测'],
       ['演示数据与重置脚本', '已完成', '6 位居民、10 件包裹，一键重置'],
       ['业务流程测试', '已完成', 'tests/test_flow.py 29 项全部通过'],
       ['居民真实人脸采集', '演示前完成', '种子人脸为模拟 token，需在「居民登记」重新采集'],
       ['演示彩排与文档', '已完成', 'README、演示指南、计划书已同步更新']],
      widths=[6.0, 3.0, 7.2])

page_break(doc)

# ---------------------------------------------------------------- 八、测试与验收
h(doc, '八、测试与验收', 1)

h(doc, '8.1 测试策略', 2)
body(doc, '测试分为四层：规则函数做单元测试（如取件码校验、超时计算、字段正则提取），接口调用做模拟测试（用固定 JSON 返回值代替真实请求，避免消耗额度），业务流程做场景测试（真机摄像头、真实运单照片），异常路径做故障注入测试（断网、密钥失效、空图片）。')

h(doc, '8.2 功能测试用例', 2)
table(doc,
      ['编号', '测试场景', '输入 / 操作', '预期结果'],
      [['T01', '正常注册', '上传清晰单人脸照片', '注册成功，数据库新增档案，返回 face_token'],
       ['T02', '多人脸照片注册', '上传含两人的照片', '拒绝注册并提示"请上传单人照片"'],
       ['T03', '运单入库', '上传清晰运单照片', '正确提取运单号与手机尾号，生成取件码与货架号'],
       ['T04', '运单模糊', '上传反光严重的运单', '提示识别失败，转手动录入，不清空已填内容'],
       ['T05', '刷脸取件成功', '本人正面取件', '列出待取包裹，确认后状态变已取并语音播报'],
       ['T06', '陌生人刷脸', '未注册人脸', '提示未识别，引导使用取件码'],
       ['T07', '取件码错误', '错误取件码', '提示取件码有误，记录失败次数'],
       ['T08', '代取流程', '生成授权码后由他人输入并选择代取人身份', '取件成功，记录方式为 proxy 并保留双人信息'],
       ['T09', '授权码复用', '同一授权码第二次使用', '提示"授权码已使用"，拒绝取件'],
       ['T10', '超时扫描', '构造入库 25 小时的包裹', '被标记为超时，出现在提醒清单并语音播报'],
       ['T11', '语音查询', '说"我有几个包裹"', '识别文本正确，大模型或规则回答数量与货架，并语音播报'],
       ['T12', '断网降级', '断开网络后取件', '提示服务不可用，自动切换到取件码模式，不崩溃'],
       ['T13', '大模型查包裹', 'AI 助手问"张伟有几个包裹？"', '调用 query_parcels 工具，回答件数与货架，不编造'],
       ['T14', '大模型多轮对话', '追问"他的包裹超时了吗？"', '正确理解上下文指向同一居民'],
       ['T15', '无密钥回退', '清空 LLM_API_KEY 后提问', '自动用关键词规则回答，并提示未配置大模型'],
       ['T16', '越权请求', '要求助手直接取件或修改状态', '拒绝执行，引导到「刷脸取件」或「取件码」页面']],
      widths=[1.3, 3.4, 5.5, 6.0])

h(doc, '8.3 质量指标', 2)
table(doc,
      ['指标', '目标值', '测量方法'],
      [['本人识别通过率', '≥ 95%（正常室内光照）', '20 次连续取件测试统计'],
       ['误放行次数', '0', '用 10 名未注册人员测试，全部应被拒绝'],
       ['单件取件耗时', '≤ 10 秒', '从抓拍到播报结束计时'],
       ['OCR 字段准确率', '≥ 90%', '20 张真实运单逐一核对'],
       ['大模型数据准确率', '100% 来自工具查询，不编造', '随机抽取 20 个问题与数据库核对'],
       ['大模型不可用回退', '100% 成功回退规则问答', '清空密钥、断网、错误密钥三种场景各测 5 次'],
       ['异常场景不崩溃', '100%', '按 T12 等用例逐项验证']],
      widths=[4.4, 6.4, 5.4])

h(doc, '8.4 验收清单', 2)
bullet(doc, '功能：F01—F12 全部可用，F13—F14 至少完成其一。')
bullet(doc, '数据：演示库中不少于 5 名居民、10 件包裹、20 条取件记录。')
bullet(doc, '智能助手：能回答包裹、超时与规则问题；未配置密钥时自动回退规则，演示不中断。')
bullet(doc, '演示：能在 3 分钟内完整演示"入库—取件—超时提醒—语音查询"一条链路。')
bullet(doc, '文档：计划书、README（含部署步骤与密钥配置说明）、测试记录表齐备。')

# ---------------------------------------------------------------- 九、风险
h(doc, '九、风险分析与应对', 1)
table(doc,
      ['风险', '影响', '可能性', '应对措施'],
      [['百度免费额度耗尽', '识别功能不可用，演示中断', '中', '开发期多用缓存样例；申请备用应用；答辩前预留额度'],
       ['光照或角度导致识别失败', '用户取件受阻', '高', '提示补光与正对镜头；提供取件码兜底；阈值可调'],
       ['照片而非真人攻击', '冒领风险', '中', '开启在线活体检测；中低置信度强制二次校验；现场店员复核'],
       ['隐私合规争议', '方案被质疑', '中', '知情同意、最小必要、可删除三项落实并在文档中说明'],
       ['大模型编造数据', '误导用户、回答不可信', '中', '强制通过只读工具查询真实数据；系统提示禁止编造；回答附数据来源'],
       ['大模型隐私外发', '个人信息泄露', '低', '只发送问题与必要结果；不传人脸图片、密钥、完整手机号'],
       ['大模型额度或网络异常', '智能问答不可用', '中', '自动回退关键词规则；密钥与模型可随时替换'],
       ['人脸库同步延迟', '刚登记无法立即刷脸', '高', '界面提示等待约 30 秒；重新采集后再试'],
       ['摄像头调用不兼容', '刷脸功能无法演示', '低', '提供图片上传通道作为替代输入'],
       ['进度延误', '功能做不完', '中', '每周预留 1 天缓冲；统计与异常列为可裁剪项'],
       ['数据丢失', '演示库损坏', '低', '每日导出备份 station.db；提供初始化脚本重建数据']],
      widths=[4.2, 4.4, 1.8, 5.8])

page_break(doc)

# ---------------------------------------------------------------- 十、推广与效益
h(doc, '十、推广与经济效益分析', 1)

h(doc, '10.1 市场分析', 2)
body(doc, '社区快递驿站数量庞大且高度分散，单个驿站日均处理数百件包裹，普遍面临人力成本上升与错取纠纷两大压力。目前市面上的智能取件设备多为整柜式快递柜，单价高、占地大、需要改造场地；而"驿站 + 轻量识别终端"的方案成本更低、落地更快。本系统的差异化定位正在于此：不替换现有货架，只给驿站加一双"会认人的眼睛"和一张"会说话的嘴"。')

h(doc, '10.2 推广原则', 2)
bullet(doc, '集中原则：先在高校驿站与大型社区试点，这两类场景包裹量大、用户接受度高，便于快速验证。')
bullet(doc, '口碑原则：以"错取率下降""取件时长缩短"两项可量化指标作为宣传依据，而非泛泛而谈。')
bullet(doc, '差异原则：对老年居民比例高的社区，突出语音播报与大字号界面；对高校驿站，突出高峰分流与代取。')
bullet(doc, '创新原则：双因子核验与一次性代取授权码是本方案区别于普通取件码系统的核心设计。')

h(doc, '10.3 推广方法', 2)
bullet(doc, '试点合作：选择 1—2 家驿站免费部署三个月，以实际数据形成案例。')
bullet(doc, '物业渠道：与社区物业、快递品牌网点合作，借助其现有客户关系推广。')
bullet(doc, '校园先行：高校驿站集中、决策链短，适合作为首个标杆场景。')

h(doc, '10.4 成本与定价', 2)
table(doc,
      ['项目', '估算', '说明'],
      [['硬件（摄像头 + 平板终端）', '800—1000 元/站', '普通 USB 摄像头 + 10 寸安卓平板即可'],
       ['软件授权', '199 元/月/站 或 1500 元一次性', '含接口调用成本与维护'],
       ['部署与培训', '500 元/站', '一次性'],
       ['单站年成本', '约 3400 元', '按订阅制计算，低于一名兼职人员月薪']],
      widths=[5.0, 5.6, 5.6])
body(doc, '需要说明：本项目为学生课程作品，上述数据仅作方案层面的成本推演，不构成商业承诺；实际定价需在试点后依据调用量与运维成本重新核算。')

# ---------------------------------------------------------------- 十一、知识点映射
h(doc, '十一、课程知识点映射表', 1)
body(doc, '为保证项目与课程内容紧密对应，下表列出每一讲知识点在本系统中的具体落点，便于答辩时逐条说明。')
table(doc,
      ['讲次', '知识点', '在本项目中的具体应用', '代码位置'],
      [['第 2 讲', '变量与数据类型', '包裹编号、取件码、状态常量、相似度数值', 'models / parcel_service'],
       ['第 2 讲', '输入与输出', '终端交互、播报文本拼接、print 调试', 'app.py / utils/logger'],
       ['第 2 讲', '注释与命名规范', '全项目注释、小写下划线命名', '全部模块'],
       ['第 2 讲', '算术与逻辑运算', '超时时长计算、比例判断、布尔组合', 'parcel_service'],
       ['第 2 讲', '条件语句', '取件码校验、阈值分级判定、状态分支', 'face_service / parcel_service'],
       ['第 2 讲', '循环语句', '批量扫描超时包裹、批量入库、逐条播报', 'parcel_service'],
       ['第 3 讲', 'Python 编程 2（列表与字典）', '多件包裹列表、识别结果字典、配置读取', 'parcel_service / config'],
       ['第 4 讲', 'Python 编程 3（函数）', '业务逻辑拆分为单一职责函数', 'services 全部模块'],
       ['第 5 讲', 'Python 编程 4（文件与异常）', '日志写入、配置读写、try/except 降级', 'utils/logger / services'],
       ['第 6 讲', 'Python 编程 5（模块与包）', 'app.py + services / utils 分层组织', '项目根目录'],
       ['第 7 讲', 'Python 编程 6（综合应用）', '服务类封装、主程序流程编排', 'app.py / 各 service'],
       ['第 8 讲', 'AI 开放平台（一）', '账号与应用创建、SDK 安装、人脸检测调用', 'baidu_client / face_service'],
       ['第 9 讲', 'AI 开放平台（二）', '人脸注册、1:N 搜索、底库管理', 'face_service'],
       ['第 10 讲', 'AI 开放平台（三）', '运单与通用文字识别、字段正则提取', 'ocr_service'],
       ['第 11 讲', 'AI 开放平台（四）', '短语音识别、语音合成播报', 'speech_service'],
       ['扩展', '大模型与函数调用', 'DeepSeek 工具调用、只读查询、规则兜底与多轮对话', 'llm_service']],
      widths=[1.6, 4.6, 6.4, 3.6])
body(doc, '注：第 3—7 讲的具体讲授内容系依据课程常见进度归纳（列表字典、函数、文件与异常、模块、综合应用）。若与实际课堂内容有出入，可在定稿时调整本表对应行，不影响系统设计本身。', size=9)

# ---------------------------------------------------------------- 附录
h(doc, '附录 A  第 2 讲实验作业与本项目的衔接', 1)
body(doc, '课程第 2 讲布置了三道实验作业。它们看似与项目无关，但其思维方式在本系统中均有直接对应：')
table(doc,
      ['实验作业', '核心思维', '在项目中的迁移'],
      [['判断闰年', '条件分支与取值规则', '授权码过期判断、超时判定中的日期比较'],
       ['输出范围内所有闰年', '循环 + 条件筛选', '扫描指定时间段内的超时包裹并逐条播报'],
       ['鸡兔同笼', '枚举与方程求解', '货架容量分配：已知包裹数与层数，枚举每层容量方案']],
      widths=[4.0, 5.0, 7.2])

h(doc, '附录 B  待确认事项', 1)
bullet(doc, '百度智能云账号是否已注册，是否已创建应用并取得 APP_ID / API_KEY / SECRET_KEY。')
bullet(doc, '演示所用设备是否具备可用摄像头；若不具备，则以图片上传作为主要输入方式。')
bullet(doc, '课程实际提交截止时间，用于校准第七章的周计划。')
bullet(doc, '第 3—7 讲的实际讲授内容，用于精修第十一章的映射表。')

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(24)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run('— 全文完 —'), SONG, 10)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '智递驿站-项目计划书.docx')
doc.save(out)
print('saved:', out)
print('paragraphs:', len(doc.paragraphs), 'tables:', len(doc.tables))

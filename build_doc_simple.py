# -*- coding: utf-8 -*-
"""生成《智递驿站》简化版项目计划书（参照大作业模板的写法）"""

import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

SONG = '宋体'
HEI = '黑体'


def set_font(run, name=SONG, size=12, bold=False):
    run.font.size = Pt(size)
    run.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:ascii'), name)
    rFonts.set(qn('w:hAnsi'), name)
    rFonts.set(qn('w:eastAsia'), name)


def para(doc, text, indent=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(3)
    pf.space_before = Pt(0)
    if indent:
        pf.first_line_indent = Pt(24)
    set_font(p.add_run(text))
    return p


def head(doc, text, size=14):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.3
    pf.keep_with_next = True
    set_font(p.add_run(text), HEI, size, bold=True)
    return p


def sub(doc, text):
    """小标题，如"目标用户群体："""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.first_line_indent = Pt(24)
    set_font(p.add_run(text), HEI, 12, bold=True)
    return p


doc = Document()

sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = Cm(2.6)
sec.right_margin = Cm(2.6)
sec.top_margin = Cm(2.5)
sec.bottom_margin = Cm(2.5)

normal = doc.styles['Normal']
normal.font.name = SONG
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), SONG)

# 标题
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(18)
set_font(p.add_run('智递驿站——社区智能快递取件系统'), HEI, 18, bold=True)

# ---- 系统设计背景
head(doc, '系统设计背景：')
para(doc, '平时去驿站取快递，总能碰上几种情况：报取件码的时候旁边人听见了，包裹被谁先领走都不知道；下班高峰排队能排到门外；家里人帮忙代取，店员问一句"是本人吗"，只能靠口头保证；货架上还堆着一堆放了一周都没人取的包裹。')
para(doc, '我了解了一下，现在大部分驿站还是"短信取件码＋店员翻找＋签字"这一套，基本没什么智能化的东西。而人脸识别、文字识别、语音这些技术，百度AI开放平台上就能直接调用，不用自己训练模型，入门门槛并不高。所以我想做一套给社区驿站用的智能取件系统，取名叫"智递驿站"。')

# ---- 系统功能描述
head(doc, '系统功能描述')
sub(doc, '刷脸取件：')
para(doc, '居民第一次来驿站先登记信息、拍一张人脸照片存进系统。以后来取件，站在终端前刷一下脸，系统认出这个人，把他名下所有还没取的包裹列出来，确认后就能拿走。每次取件都会记录当时的相似度分数，万一出了问题，事后能查得清楚。')
sub(doc, '取件码取件：')
para(doc, '刷脸不能保证每次都成功，光线暗了、角度偏了，或者这个人还没登记，就得有条后路。这时候用取件码加手机号后四位取件。技术出问题不能让业务停下来，所以这条通道必须一直留着。')
sub(doc, '代取授权：')
para(doc, '原收货人在界面上给自己的某个包裹生成一个6位授权码，10分钟内有效，只能用一次。代取的人输入授权码，再确认自己的身份，系统把两个人的信息都记下来，谁替谁取的、什么时候取的，清楚明白，不用再靠嘴说。')
sub(doc, '拍照入库：')
para(doc, '店员拿到包裹，对着运单拍张照，系统自动认出运单号和手机号，按手机号找到收货人，再自动分一个货架位置，生成取件码。不用一个字一个字敲，也不容易录错。实在识别不出来的，手动补一下就行。')
sub(doc, '超时提醒：')
para(doc, '包裹放超过24小时没人取，系统把它标出来，界面上高亮，还会用语音提示"当前有N件包裹超时未取"。超过72小时还没取的，标记为过期，管理员确认以后退回。这样货架能周转起来，驿站也不至于越堆越满。')
sub(doc, '语音查询：')
para(doc, '居民可以直接问"我还有几个包裹"，系统先用语音识别转成文字，再交给大模型理解：模型会去查数据库里真实的包裹和超时情况，然后用语音回答"您有2个包裹，分别在C3和A2"，屏幕上同时显示文字，听得见也看得见，年纪大的人也能用。没有配置大模型时，系统会自动退回关键词规则，不会卡住。')
sub(doc, '智能助手（大模型）：')
para(doc, '单独做了一个"AI助手"页面，可以多轮对话。除了按姓名问包裹，还能问"现在有哪些超时的""取件码100274在哪""代取码多久有效"。大模型只做查询，不会替人取件，也不会改数据；包裹数量、货架号都来自数据库查询，不是模型编出来的。')
sub(doc, '管理后台：')
para(doc, '能看今天取了多少件、还有多少待取、超时率多少、代取占多大比例，取件记录也能导出成表格，方便驿站对账和查问题。')

# ---- 用户描述及分析
head(doc, '用户描述及分析')
sub(doc, '目标用户群体：')
para(doc, '社区里的居民、帮忙代取的家人和邻居、驿站的工作人员，以及负责驿站运营的管理者。')
sub(doc, '用户需求分析：')
para(doc, '居民最在意的是快和安全。报取件码要排队，码被别人看见了还有风险，刷脸能同时解决这两件事。')
para(doc, '上班族和老人不方便自己去取，需要有人代取，但代取又怕事后说不清，所以要有一个正式的凭证，这就是授权码要解决的问题。')
para(doc, '驿站店员每天要处理几百件包裹，录得慢、找得慢，最希望的是少打字、少出错。')
para(doc, '驿站负责人关心的是包裹积压和取件纠纷，需要的是一份能查、能导出的数据。')

# ---- 产品使用流程展望
head(doc, '产品使用流程展望')
para(doc, '录入信息：居民第一次到驿站，登记姓名、手机号、楼栋房号，现场拍一张人脸照片存进人脸库。')
para(doc, '包裹入库：店员用平板对着运单拍照，系统自动识别运单号和手机号，确认以后分配货架号、生成取件码。')
para(doc, '到站取件：居民刷脸，系统列出他的待取包裹，点确认，包裹状态改成已取，语音播报取件结果。')
para(doc, '异常情况：刷脸不成功就输入取件码和手机尾号；别人代取就输授权码再刷脸；包裹破损或者投错了，店员在系统里登记一下。')
para(doc, '日常管理：系统每天自动扫一遍超时包裹，生成提醒清单；负责人随时可以看看板上的数据，需要的时候导出。')

# ---- 推广与经济效益
head(doc, '产品应用推广及经济效益分析')
sub(doc, '产品市场分析：')
para(doc, '社区驿站数量多而且分散，几乎每个小区都有一个。现有方案要么是整柜的智能快递柜，占地大、价格高、还得改场地；要么就是纯人工，靠店员盯着。我们这套系统不改动原有货架，只加一台带摄像头的平板，成本低、装得快，这是它最实在的优势。')
sub(doc, '市场推广原则：')
para(doc, '集中原则：先找高校驿站和大型社区。这两类地方包裹量大、居民接受新东西快，容易做出效果。')
para(doc, '口碑原则：拿数据说话。错取率降了多少、平均取件时间短了多少，比讲一堆功能有用得多。')
para(doc, '差异原则：老人多的社区，把字放大、语音提示多一点；高校驿站，重点做高峰期分流和代取。')
para(doc, '创新原则：人脸加密码的双重核验、一次性的代取授权码，这两点是普通取件码系统没有的，也是我们和别人的区别。')
sub(doc, '推广方法：')
para(doc, '先找一两家驿站免费试用三个月，跑出真实数据做成案例；再通过物业和快递网点介绍，一个小区带一个小区地推；高校驿站决策链短，适合当第一个样板。')
sub(doc, '经济效益分析：')
para(doc, '一台平板加一个摄像头，大概800到1000元；软件按每月199元，或者一次性1500元来收。一个驿站一年下来三千多块，比雇一个兼职还便宜，驿站应该能接受。当然这只是方案层面的估算，真正定价还要看试用之后的接口调用量和维护成本。')

# ---- AI开放能力
head(doc, '将使用到的AI开放能力')
sub(doc, '百度AI开放平台中的人脸识别技术：')
para(doc, '这是系统的核心。人脸检测用来检查照片拍得行不行，人脸注册把居民存进底库，人脸搜索负责刷脸时认出是谁，人脸删除用于注销和重新登记。整个取件环节都靠它。')
sub(doc, '百度AI开放平台中的文字识别技术：')
para(doc, '用来识别快递运单，把运单号和手机号自动提取出来，减少店员手工录入，也少出错。')
sub(doc, '百度AI开放平台中的语音识别技术：')
para(doc, '把居民说的话转成文字，用在"我还有几个包裹"这类查询上。')
sub(doc, '百度AI开放平台中的语音合成技术：')
para(doc, '把查询结果、取件结果、超时提醒读出来，让不方便看屏幕的人也能用。')
sub(doc, 'DeepSeek 大语言模型：')
para(doc, '用在"AI助手"和语音问答上，负责听懂居民的自然语言、判断该查什么数据，再把查询结果组织成两三句口语化的回答。系统给模型只读的工具，它只能查包裹、查超时、查取件码位置和业务规则，不能执行取件或修改状态。模型不可用时自动退回关键词规则，保证演示和日常使用都不会中断。')

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '智递驿站-项目计划书-简版.docx')
doc.save(out)
print('saved:', out)
print('paragraphs:', len(doc.paragraphs))
print('chars:', sum(len(p.text) for p in doc.paragraphs))

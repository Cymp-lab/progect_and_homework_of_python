# 智递驿站 · 社区智能快递取件系统

创意编程与智能设计 课程项目。基于 Python + 百度 AI 开放平台，给社区快递驿站做一套
"刷脸取件"的轻量系统。

## 一、功能

| 功能 | 说明 |
|---|---|
| 居民登记 | 姓名、手机号、楼栋 + 采集人脸，存入百度人脸库 |
| 拍照入库 | 运单 OCR 自动提取运单号、手机尾号，按运单号分配货架，生成 6 位取件码 |
| 刷脸取件 | 人脸 1:N 识别，≥90 直接放行，85—90 追加手机尾号核验 |
| 取件码取件 | 取件码 + 手机后四位双重校验，作为兜底通道 |
| 代取授权 | 一次性 6 位授权码，10 分钟有效，记录原收货人与代取人 |
| 超时提醒 | 24 小时未取标记超时，72 小时标记过期，语音播报提醒 |
| 语音查询 | 说"我有几个包裹"，语音识别后查询并语音播报 |
| 智能助手 | 大模型只读问答：按姓名查包裹、查超时、取件码查位置、回答驿站规则 |
| 管理后台 | 今日取件量、待取量、超时率、代取占比、7 日趋势、记录导出 CSV |

## 二、快速开始

本机已经建好虚拟环境 `venv/`，依赖也装好了，直接双击 **`启动.bat`** 即可。
课堂演示的具体操作顺序、示例数据和常见问题见 **[`演示指南.md`](演示指南.md)**；排练后想恢复数据，双击 `重置演示数据.bat`。

如果要在一台新机器上重新部署：

```bash
# 1. 建虚拟环境并装依赖（国内建议用镜像，直连 PyPI 会很慢）
python -m venv venv
uv pip install --python venv/Scripts/python.exe \
    --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
    -r requirements.txt chardet

# 2. 配置密钥（可选，不配也能跑演示模式）
copy .env.example .env
# 编辑 .env，分别填入人脸 / OCR / 语音三套应用的 APP_ID / API_KEY / SECRET_KEY

# 3. 生成演示数据
venv/Scripts/python.exe seed_demo.py --reset

# 4. 启动
venv/Scripts/python.exe app.py
```

启动后浏览器访问 http://127.0.0.1:7860。

> `chardet` 是 baidu-aip 的隐式依赖，它的包信息里没写，需要单独装。

## 三、真实调用与演示模式

人脸、OCR、语音在百度智能云里通常是三个独立应用，所以 `.env` 支持分别配置：

| 服务 | 变量 |
|---|---|
| 人脸识别 | `FACE_APP_ID` / `FACE_API_KEY` / `FACE_SECRET_KEY` |
| 文字识别 | `OCR_APP_ID` / `OCR_API_KEY` / `OCR_SECRET_KEY` |
| 语音识别+合成 | `SPEECH_APP_ID` / `SPEECH_API_KEY` / `SPEECH_SECRET_KEY` |

- 三组都配好：界面顶部显示绿色「百度 AI 已连接」，全部为真实调用
- 只配了部分：已配置的服务走真实调用，其余服务单独降级为模拟结果，顶部会列出未配置项
- 一组都没配：整体进入演示模式，人脸/OCR 返回模拟结果，语音用 Windows 本机朗读

几个真实模式下的注意点：

- **人脸库有约 30 秒同步延迟**：刚登记或重新采集人脸后，稍等半分钟再刷脸识别
- 种子数据里的 6 位居民是模拟 `face_token`，切到真实模式后需要在「居民登记」→「重新采集人脸」里逐个录入真实人脸
- 浏览器麦克风录制的 webm/ogg 会自动转成 16k WAV 再送百度 ASR（依赖 `imageio-ffmpeg`，已包含在 requirements 中）

## 四、大模型助手（可选）

「AI 助手」页签接入 DeepSeek（或任意 OpenAI 兼容接口），可以按姓名查包裹、
查超时清单、用取件码查位置、回答驿站规则。**只读**，不会修改任何业务数据。

在 `.env` 里配置：

```ini
LLM_API_KEY=sk-你的DeepSeekKey
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

- 不填 `LLM_API_KEY`：自动回退到原来的关键词规则，演示不受影响
- 换其他厂商（通义、智谱、Moonshot 等）：改 `LLM_BASE_URL` 和 `LLM_MODEL` 即可
- 模型只会拿到查询结果，不会拿到人脸图片、密钥或完整手机号
- 「语音助手」页的文字/语音提问也会优先走大模型

## 五、目录结构

```
智递驿站/
├── app.py                 # 入口与界面
├── config.json            # 业务参数（阈值、超时时长）
├── .env                   # 百度密钥（不提交）
├── seed_demo.py           # 演示数据
├── services/
│   ├── baidu_client.py    # 客户端与错误码翻译
│   ├── face_service.py    # 人脸检测/注册/搜索/删除
│   ├── ocr_service.py     # 运单识别
│   ├── speech_service.py  # 语音识别与合成
│   ├── llm_service.py     # 大模型问答与只读工具调用
│   └── parcel_service.py  # 业务规则：入库/取件/代取/超时/统计
├── utils/
│   ├── db.py              # SQLite 访问
│   ├── config.py          # 配置与密钥读取
│   ├── validators.py      # 字段校验
│   ├── timeutil.py        # 时间处理
│   └── logger.py          # 日志
├── data/                  # 数据库、日志、导出文件（运行时生成）
└── tests/                 # 测试脚本
```

## 六、隐私说明

- 数据库只保存百度返回的 `face_token`，不保存原始人脸照片
- 运单照片不入库，仅临时处理
- `.env` 存放密钥，不进入版本控制
- 居民可注销，注销时同步删除百度人脸库中的记录

## 七、注意事项

- 百度各接口有免费调用额度，反复测试会消耗额度；真实模式需要联网
- 摄像头需要浏览器授权；没有摄像头时可用"上传图片"替代
- 语音识别要求音频为 wav / pcm / amr / m4a，采样率 16000；系统会自动把浏览器录音转成该格式

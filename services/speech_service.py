# -*- coding: utf-8 -*-
"""语音能力封装：语音识别（ASR）与语音合成（TTS）。"""

import base64
import os
import subprocess
import uuid

from services import baidu_client
from utils.logger import log

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMP_DIR = os.path.join(BASE_DIR, 'data', 'temp')

# 百度短语音识别支持的格式
SUPPORTED_FORMATS = {'wav', 'pcm', 'amr', 'm4a'}


def _read_audio(audio):
    """接受文件路径或字节流，返回 (bytes, 格式)。"""
    if audio is None:
        return None, None
    if isinstance(audio, (bytes, bytearray)):
        return bytes(audio), 'wav'
    if isinstance(audio, str):
        ext = os.path.splitext(audio)[1].lower().lstrip('.')
        with open(audio, 'rb') as f:
            return f.read(), ext or 'wav'
    return None, None


def _ffmpeg_exe():
    """优先用 imageio-ffmpeg 自带的 ffmpeg，其次用系统 PATH 里的。"""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        from shutil import which
        return which('ffmpeg')


def _to_wav16k(data, fmt):
    """把浏览器录音（webm/ogg 等）统一转成 16k 单声道 WAV。"""
    exe = _ffmpeg_exe()
    if not exe:
        return None

    os.makedirs(TEMP_DIR, exist_ok=True)
    tag = uuid.uuid4().hex[:8]
    src = os.path.join(TEMP_DIR, f'asr_src_{tag}.{fmt or "bin"}')
    dst = os.path.join(TEMP_DIR, f'asr_16k_{tag}.wav')
    try:
        with open(src, 'wb') as f:
            f.write(data)
        proc = subprocess.run(
            [exe, '-y', '-i', src, '-ar', '16000', '-ac', '1', '-f', 'wav', dst],
            capture_output=True, timeout=60, check=False)
        if proc.returncode != 0:
            log.warning('音频转码失败：%s',
                        proc.stderr.decode('utf-8', 'ignore')[-300:])
        if os.path.isfile(dst) and os.path.getsize(dst) > 1000:
            return dst
    except Exception:
        log.exception('音频转码异常')
    finally:
        try:
            os.remove(src)
        except OSError:
            pass
    return None


def asr(audio):
    """语音转文字。失败返回空串，由界面提示改用键盘输入。"""
    data, fmt = _read_audio(audio)
    if not data:
        return ''

    if baidu_client.mock_mode('speech'):
        # 演示模式不做真实识别，返回一个示例问题，保证麦克风流程也能走通
        return '张伟有几个包裹'

    # 统一转码成 16k 单声道 wav，兼容浏览器录音和任意采样率的上传文件
    converted = _to_wav16k(data, fmt) if _ffmpeg_exe() else None
    if converted:
        data, fmt = _read_audio(converted)

    try:
        if fmt not in SUPPORTED_FORMATS:
            log.warning('不支持的音频格式：%s', fmt)
            return ''

        client = baidu_client.get('speech')
        if client is None:
            return ''

        try:
            res = client.asr(data, fmt, 16000, {'dev_pid': 1537})
        except Exception:
            log.exception('语音识别调用异常')
            return ''

        # 语音接口用 err_no，人脸/OCR 用 error_code，两种都兼容
        err = res.get('error_code')
        if err is None:
            err = res.get('err_no', 0)
        if err not in (0, None):
            log.warning('语音识别失败：%s %s',
                        err, res.get('err_msg') or res.get('error_msg'))
            return ''

        parts = res.get('result') or []
        return ''.join(parts).strip()
    finally:
        if converted:
            try:
                os.remove(converted)
            except OSError:
                pass


def _windows_tts(text):
    """演示模式兜底：用 Windows 自带语音合成，保证课堂演示有声音。"""
    if os.name != 'nt':
        return None

    os.makedirs(TEMP_DIR, exist_ok=True)
    path = os.path.join(TEMP_DIR, f'tts_{uuid.uuid4().hex[:8]}.wav')
    safe_text = text.replace("'", "''")
    script = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{path}');"
        f"$s.Speak('{safe_text}');"
        "$s.Dispose()"
    )
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')

    try:
        subprocess.run(
            ['powershell', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
            capture_output=True, timeout=30, check=False)
    except Exception:
        log.exception('本机语音合成失败')
        return None

    if os.path.isfile(path) and os.path.getsize(path) > 1000:
        return path
    return None


def tts(text):
    """文字转语音，返回音频文件路径；失败返回 None。"""
    text = str(text or '').strip()
    if not text:
        return None
    if baidu_client.mock_mode('speech'):
        return _windows_tts(text)

    client = baidu_client.get('speech')
    if client is None:
        return None

    try:
        res = client.synthesis(text, 'zh', 1,
                               {'vol': 6, 'spd': 5, 'pit': 5, 'per': 0})
    except Exception as exc:
        log.exception('语音合成调用异常')
        return None

    # 合成成功返回字节流，失败返回 dict
    if not isinstance(res, (bytes, bytearray)):
        log.warning('语音合成失败：%s', res)
        return None

    os.makedirs(TEMP_DIR, exist_ok=True)
    path = os.path.join(TEMP_DIR, f'tts_{uuid.uuid4().hex[:8]}.mp3')
    with open(path, 'wb') as f:
        f.write(res)
    return path


def cleanup_temp(keep=30):
    """清掉太旧的临时音频，避免目录无限增长。"""
    if not os.path.isdir(TEMP_DIR):
        return 0
    files = [os.path.join(TEMP_DIR, f) for f in os.listdir(TEMP_DIR)]
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    removed = 0
    for p in files[keep:]:
        try:
            os.remove(p)
            removed += 1
        except OSError:
            pass
    return removed

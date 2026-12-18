# -*- coding: utf-8 -*-
"""统一日志：控制台 + data/app.log，便于排查接口调用问题。"""

import logging
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, 'data')
_PATH = os.path.join(LOG_DIR, 'app.log')

_ready = False


def get_logger(name='zhidi'):
    global _ready
    logger = logging.getLogger(name)
    if not _ready:
        os.makedirs(LOG_DIR, exist_ok=True)
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s - %(message)s')

        fh = logging.FileHandler(_PATH, encoding='utf-8')
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)
        _ready = True
    return logger


log = get_logger()

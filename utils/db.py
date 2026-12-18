# -*- coding: utf-8 -*-
"""数据库访问层：建表、连接管理、通用查询封装。"""

import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
# 测试时可用环境变量 ZHIDI_DB 指向临时库，避免污染演示数据
DB_PATH = os.getenv('ZHIDI_DB') or os.path.join(DATA_DIR, 'station.db')

SCHEMA = """
CREATE TABLE IF NOT EXISTS person (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL UNIQUE,
    building    TEXT,
    face_token  TEXT,
    group_id    TEXT NOT NULL DEFAULT 'station_community',
    status      TEXT NOT NULL DEFAULT 'active',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parcel (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_no  TEXT NOT NULL UNIQUE,
    company      TEXT,
    receiver_id  INTEGER NOT NULL,
    pickup_code  TEXT NOT NULL,
    shelf_no     TEXT,
    status       TEXT NOT NULL DEFAULT '待取',
    in_time      TEXT NOT NULL,
    out_time     TEXT,
    image_path   TEXT
);

CREATE TABLE IF NOT EXISTS pickup_record (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    parcel_id  INTEGER NOT NULL,
    person_id  INTEGER NOT NULL,
    method     TEXT NOT NULL,
    score      REAL,
    operator   TEXT,
    ts         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proxy_auth (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    parcel_id  INTEGER NOT NULL,
    owner_id   INTEGER NOT NULL,
    proxy_id   INTEGER,
    auth_code  TEXT NOT NULL,
    expire_at  TEXT NOT NULL,
    used       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notice_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    parcel_id INTEGER,
    type      TEXT,
    channel   TEXT,
    content   TEXT,
    ts        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS account (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    username   TEXT NOT NULL UNIQUE,
    pwd_hash   TEXT NOT NULL,
    salt       TEXT NOT NULL,
    role       TEXT NOT NULL DEFAULT 'staff',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS operation_log (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    actor  TEXT,
    action TEXT,
    target TEXT,
    detail TEXT,
    ts     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_parcel_status ON parcel(status);
CREATE INDEX IF NOT EXISTS idx_parcel_receiver ON parcel(receiver_id);
CREATE INDEX IF NOT EXISTS idx_pickup_ts ON pickup_record(ts);
CREATE INDEX IF NOT EXISTS idx_person_phone ON person(phone);
"""


def _connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


@contextmanager
def connection():
    """只读或手动提交时使用，退出时关闭连接。"""
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction():
    """写操作使用，异常自动回滚。"""
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """建表（幂等，可重复执行）。"""
    with transaction() as conn:
        conn.executescript(SCHEMA)


def query(sql, params=()):
    with connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """执行写语句，返回自增主键。"""
    with transaction() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid


def execute_many(sql, seq):
    with transaction() as conn:
        conn.executemany(sql, seq)


def log(actor, action, target='', detail=''):
    """写操作日志，任何异常都不应影响主流程。"""
    from utils.timeutil import now_str
    try:
        with transaction() as conn:
            conn.execute(
                'INSERT INTO operation_log(actor, action, target, detail, ts) VALUES (?,?,?,?,?)',
                (str(actor), action, str(target), str(detail), now_str()),
            )
    except Exception:
        pass

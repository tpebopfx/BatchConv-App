"""Small, bounded synthetic objects and persistent admission receipts for S3."""

from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import stat
import threading
import time
from contextlib import contextmanager
from pathlib import Path


class Rejected(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code
        super().__init__(code)


def opaque(prefix):
    return prefix + "_" + secrets.token_hex(16)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(data):
    return sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def owned(row):
    if row is None:
        raise Rejected(404, "not_found")
    return row


class Store:
    """Own a directory until close. Transactions serialize claims across HTTP threads."""

    def __init__(self, root: Path):
        info = root.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or root.resolve() != root
            or os.geteuid() == 0
        ):
            raise ValueError("private_directory_required")
        self.active = threading.Lock()
        self.root = root
        self.path = root / "lab.sqlite3"
        self.lock = os.open(root, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for item in root.iterdir():
                meta = item.lstat()
                if (
                    item.name not in {"lab.sqlite3", "lab.sqlite3-journal"}
                    or not stat.S_ISREG(meta.st_mode)
                    or meta.st_nlink != 1
                    or meta.st_uid != os.geteuid()
                ):
                    raise ValueError("unexpected_storage")
            self._init()
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.lock is not None:
            os.close(self.lock)
            self.lock = None

    @contextmanager
    def transaction(self):
        if self.lock is None:
            raise RuntimeError("store_closed")
        db = sqlite3.connect(self.path, timeout=3)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def _init(self):
        with self.transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError("unsupported_schema")
            if not version:
                for sql in (
                    "CREATE TABLE identity(id TEXT PRIMARY KEY)",
                    """CREATE TABLE clients(id TEXT PRIMARY KEY, verifier TEXT UNIQUE NOT NULL,
                        expires INTEGER NOT NULL, writer INTEGER NOT NULL, revoked INTEGER DEFAULT 0)""",
                    """CREATE TABLE receipts(owner TEXT REFERENCES clients, kind TEXT, key TEXT,
                        digest TEXT, body TEXT, PRIMARY KEY(owner,kind,key))""",
                    """CREATE TABLE uploads(id TEXT PRIMARY KEY, owner TEXT REFERENCES clients,
                        digest TEXT, size INTEGER, data BLOB, asset TEXT UNIQUE)""",
                    """CREATE TABLE plans(id TEXT PRIMARY KEY, owner TEXT REFERENCES clients,
                        asset TEXT REFERENCES uploads(asset), revision TEXT, digest TEXT)""",
                    """CREATE TABLE jobs(id TEXT PRIMARY KEY, owner TEXT REFERENCES clients,
                        plan TEXT UNIQUE REFERENCES plans, state TEXT, revision INTEGER, error TEXT,
                        artifact TEXT UNIQUE, data BLOB, digest TEXT)""",
                ):
                    db.execute(sql)
                db.execute("INSERT INTO identity VALUES (?)", (opaque("s"),))
                db.execute("PRAGMA user_version=1")
            self.server_id = db.execute("SELECT id FROM identity").fetchone()[0]
            self.instance_id = opaque("i")
            db.execute("""UPDATE jobs SET state='failed',error='worker_interrupted',
                          revision=revision+1 WHERE state='processing'""")

    def provision(self, *, writer=True, ttl=900):
        client = opaque("c")
        token = secrets.token_urlsafe(32)
        with self.transaction() as db:
            db.execute(
                "INSERT INTO clients(id,verifier,expires,writer) VALUES (?,?,?,?)",
                (client, sha(token.encode()), int(time.time()) + ttl, writer),
            )
        return client, token

    def revoke(self, client):
        with self.transaction() as db:
            db.execute("UPDATE clients SET revoked=1 WHERE id=?", (client,))

    @staticmethod
    def authenticate(db, token, write):
        digest = sha(token.encode())
        row = db.execute("SELECT * FROM clients WHERE verifier=?", (digest,)).fetchone()
        if (
            not row
            or not hmac.compare_digest(row["verifier"], digest)
            or row["revoked"]
            or row["expires"] <= time.time()
        ):
            raise Rejected(401, "unauthorized")
        if write and not row["writer"]:
            raise Rejected(403, "scope_denied")
        return row["id"]

    @staticmethod
    def once(db, owner, kind, key, body, create):
        digest = fingerprint(body)
        prior = db.execute(
            "SELECT digest,body FROM receipts WHERE owner=? AND kind=? AND key=?", (owner, kind, key)
        ).fetchone()
        if prior:
            if prior["digest"] != digest:
                raise Rejected(409, "request_conflict")
            return json.loads(prior["body"])
        # Bound the entire catalogue, including replay rows, without evicting active receipts.
        if db.execute("SELECT count(*) FROM receipts").fetchone()[0] >= 64:
            raise Rejected(429, "lab_capacity")
        receipt = create()
        db.execute("INSERT INTO receipts VALUES (?,?,?,?,?)", (owner, kind, key, digest, json.dumps(receipt)))
        return receipt

    def claim(self):
        with self.transaction() as db:
            row = db.execute("""SELECT j.id,u.data,u.digest,p.revision FROM jobs j
                JOIN plans p ON j.plan=p.id AND j.owner=p.owner
                JOIN uploads u ON p.asset=u.asset AND u.owner=j.owner
                WHERE j.state='queued' ORDER BY j.rowid LIMIT 1""").fetchone()
            if row:
                db.execute(
                    "UPDATE jobs SET state='processing',revision=revision+1 WHERE id=? AND state='queued'",
                    (row["id"],),
                )
            return row

    def finish(self, key, data=None):
        with self.transaction() as db:
            result = (
                ("completed", opaque("f"), data, sha(data), None)
                if data
                else ("failed", None, None, None, "conversion_failed")
            )
            updated = db.execute(
                """UPDATE jobs SET state=?,artifact=?,data=?,digest=?,error=?,
                    revision=revision+1 WHERE id=? AND state='processing'""",
                (*result, key),
            )
            if updated.rowcount != 1:
                raise RuntimeError("stale_claim")

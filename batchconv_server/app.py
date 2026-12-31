"""Server API v1, synthetic S3 subset. No mobile UI or local application token."""

import errno
import re
import sqlite3
from functools import wraps

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from batchconv.json_input import read_object

from .storage import Rejected, fingerprint, opaque, owned, sha
from .worker import PROFILE, REVISION, SAMPLE, SIZE

KEY = re.compile(r"[A-Za-z0-9_-]{1,96}")
V1 = "/api/v1"


def payload(*fields):
    if request.mimetype != "application/json" or request.content_length is None:
        raise Rejected(415, "json_required")
    try:
        body = read_object(request.get_data(cache=False), 4096)
    except ValueError as exc:
        raise Rejected(400, "invalid_json") from exc
    if (
        set(body) != {"schema_version", *fields}
        or type(body["schema_version"]) is not int
        or body["schema_version"] != 1
        or any(type(body[field]) is not (int if field == "size_bytes" else str) for field in fields)
    ):
        raise Rejected(400, "invalid_request")
    return body


def create_app(store, scheduler):
    app = Flask(__name__, static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=4096, PROVIDE_AUTOMATIC_OPTIONS=False)

    @app.before_request
    def guard():
        if (
            not request.is_secure
            or request.remote_addr != "127.0.0.1"
            or not re.fullmatch(r"127[.]0[.]0[.]1(:[0-9]{1,5})?", request.host)
            or request.query_string
            or request.headers.get("Origin")
            or request.headers.get("Cookie")
            or request.headers.get("Transfer-Encoding")
            or request.headers.get("Content-Encoding")
        ):
            raise Rejected(400, "invalid_transport")
        if request.content_length and request.content_length > 4096:
            raise Rejected(413, "too_large")

    @app.after_request
    def safe(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.errorhandler(Exception)
    def error(exc):
        status, code = 500, "internal_error"
        if isinstance(exc, Rejected):
            status, code = exc.status, exc.code
        elif isinstance(exc, HTTPException):
            status, code = exc.code, "not_found" if exc.code == 404 else "invalid_request"
        elif isinstance(exc, (sqlite3.Error, OSError)):
            full = (
                getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_FULL
                or getattr(exc, "errno", None) == errno.ENOSPC
            )
            status, code = (507, "insufficient_storage") if full else (503, "storage_unavailable")
        response = jsonify(
            schema_version=1,
            error=dict(code=code, request_id=opaque("r"), retryable=status in {429, 503, 507}),
        )
        if status == 429:
            response.headers["Retry-After"] = "60"
        return response, status

    def protected(fn):
        @wraps(fn)
        def handle(**params):
            bearer = re.fullmatch(r"Bearer ([A-Za-z0-9_-]{43})", request.headers.get("Authorization", ""))
            if not bearer:
                raise Rejected(401, "unauthorized")
            write = request.method in {"PATCH", "POST"}
            if write:
                with store.transaction() as db:
                    store.authenticate(db, bearer[1], True)
                # Never wait on the peer while holding a database transaction.
                request.get_data()
            with store.transaction() as db:
                owner = store.authenticate(db, bearer[1], write)
                response = fn(db, owner, **params)
            # Wake only after the acceptance transaction committed.
            if request.endpoint == "submit":
                scheduler.wake.set()
            return response

        return handle

    def post(db, owner, kind, body, status, create):
        key = request.headers.get("Idempotency-Key", "")
        if not KEY.fullmatch(key):
            raise Rejected(400, "invalid_key")
        result = store.once(db, owner, kind, key, body, create)
        return jsonify(schema_version=1, **result), status

    @app.get(V1 + "/hello")
    def hello():
        return jsonify(
            schema_version=1, major=1, minor=0, server_id=store.server_id, instance_id=store.instance_id
        )

    @app.get(V1 + "/capabilities")
    @protected
    def capabilities(db, owner):
        return jsonify(
            schema_version=1,
            capability_revision=REVISION,
            profiles=[PROFILE],
            synthetic_only=True,
            max_file_bytes=len(SAMPLE),
            resumable=False,
            range_supported=False,
        )

    @app.post(V1 + "/uploads")
    @protected
    def upload(db, owner):
        body = payload("display_name", "media_kind", "size_bytes", "sha256")

        def create():
            if (
                body["display_name"] != "sample.bmp"
                or body["media_kind"] != "image"
                or body["size_bytes"] != len(SAMPLE)
                or body["sha256"] != sha(SAMPLE)
            ):
                raise Rejected(400, "fixture_required")
            key = opaque("u")
            db.execute(
                "INSERT INTO uploads(id,owner,digest,size) VALUES(?,?,?,?)",
                (key, owner, body["sha256"], body["size_bytes"]),
            )
            return dict(upload_id=key, offset=0)

        return post(db, owner, "upload", body, 201, create)

    @app.patch(V1 + "/uploads/<upload_id>")
    @protected
    def patch(db, owner, upload_id):
        row = owned(db.execute("SELECT * FROM uploads WHERE id=? AND owner=?", (upload_id, owner)).fetchone())
        if request.headers.get("Upload-Offset") != "0" or row["data"] is not None:
            raise Rejected(409, "upload_offset_conflict")
        if request.mimetype != "application/octet-stream" or request.content_length != row["size"]:
            raise Rejected(400, "invalid_body")
        data = request.get_data(cache=False)
        if sha(data) != row["digest"] or data != SAMPLE:
            raise Rejected(400, "checksum_mismatch")
        db.execute("UPDATE uploads SET data=? WHERE id=? AND owner=?", (data, upload_id, owner))
        return "", 204, {"Upload-Offset": str(len(data))}

    @app.post(V1 + "/uploads/<upload_id>/complete")
    @protected
    def complete(db, owner, upload_id):
        row = owned(db.execute("SELECT * FROM uploads WHERE id=? AND owner=?", (upload_id, owner)).fetchone())

        def create():
            if row["data"] != SAMPLE or row["digest"] != sha(SAMPLE):
                raise Rejected(409, "incomplete_upload")
            asset = row["asset"] or opaque("a")
            db.execute("UPDATE uploads SET asset=? WHERE id=? AND owner=?", (asset, upload_id, owner))
            return dict(asset_id=asset, sha256=row["digest"])

        return post(db, owner, "complete", dict(payload(), upload_id=upload_id), 200, create)

    @app.post(V1 + "/preparations")
    @protected
    def prepare(db, owner):
        body = payload("asset_id", "profile_id", "capability_revision")
        asset = body["asset_id"]
        row = owned(db.execute("SELECT * FROM uploads WHERE asset=? AND owner=?", (asset, owner)).fetchone())

        def create():
            if body["profile_id"] != PROFILE or body["capability_revision"] != REVISION:
                raise Rejected(409, "capability_mismatch")
            key = opaque("p")
            digest = fingerprint(dict(body, source_sha256=row["digest"], size_bytes=row["size"]))
            db.execute("INSERT INTO plans VALUES(?,?,?,?,?)", (key, owner, asset, REVISION, digest))
            return dict(preparation_id=key, plan_digest=digest, width=SIZE[0], height=SIZE[1])

        return post(db, owner, "prepare", body, 201, create)

    @app.post(V1 + "/jobs")
    @protected
    def submit(db, owner):
        body = payload("preparation_id", "plan_digest", "client_request_id")
        if body["client_request_id"] != request.headers.get("Idempotency-Key"):
            raise Rejected(400, "invalid_key")

        def create():
            plan = body["preparation_id"]
            row = owned(db.execute("SELECT * FROM plans WHERE id=? AND owner=?", (plan, owner)).fetchone())
            if row["digest"] != body["plan_digest"] or row["revision"] != REVISION:
                raise Rejected(409, "plan_changed")
            if db.execute("SELECT 1 FROM jobs WHERE plan=? AND owner=?", (plan, owner)).fetchone():
                raise Rejected(409, "already_submitted")
            if scheduler.failed or scheduler.stop.is_set():
                raise Rejected(503, "worker_unavailable")
            if (
                db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','processing')").fetchone()[0]
                >= 4
            ):
                raise Rejected(429, "queue_full")
            key = opaque("j")
            db.execute(
                "INSERT INTO jobs(id,owner,plan,state,revision) VALUES(?,?,?,'queued',1)", (key, owner, plan)
            )
            return dict(job_id=key, status="queued", revision=1)

        return post(db, owner, "job", body, 202, create)

    @app.get(V1 + "/requests/<key>")
    @protected
    def receipt(db, owner, key):
        import json

        row = owned(
            db.execute(
                "SELECT body FROM receipts WHERE owner=? AND kind='job' AND key=?", (owner, key)
            ).fetchone()
        )
        return jsonify(schema_version=1, **json.loads(row["body"]))

    @app.get(V1 + "/jobs/<job_id>")
    @protected
    def status(db, owner, job_id):
        row = owned(db.execute("SELECT * FROM jobs WHERE id=? AND owner=?", (job_id, owner)).fetchone())
        return jsonify(
            schema_version=1,
            job_id=job_id,
            status=row["state"],
            revision=row["revision"],
            error_code=row["error"],
        )

    def checked(row):
        if row["state"] != "completed" or not row["data"] or sha(row["data"]) != row["digest"]:
            raise Rejected(409, "result_unavailable")
        return row

    @app.get(V1 + "/jobs/<job_id>/artifacts")
    @protected
    def descriptors(db, owner, job_id):
        row = checked(
            owned(db.execute("SELECT * FROM jobs WHERE id=? AND owner=?", (job_id, owner)).fetchone())
        )
        return jsonify(
            schema_version=1,
            artifacts=[
                dict(
                    artifact_id=row["artifact"],
                    size_bytes=len(row["data"]),
                    sha256=row["digest"],
                    mime="image/png",
                )
            ],
        )

    @app.get(V1 + "/artifacts/<artifact_id>")
    @protected
    def artifact(db, owner, artifact_id):
        row = checked(
            owned(
                db.execute("SELECT * FROM jobs WHERE artifact=? AND owner=?", (artifact_id, owner)).fetchone()
            )
        )
        if request.headers.get("Range"):
            raise Rejected(416, "range_unsupported")
        result = Response(row["data"], mimetype="application/octet-stream")
        result.headers["Content-Disposition"] = 'attachment; filename="sample.png"'
        result.set_etag(row["digest"])
        return result

    return app

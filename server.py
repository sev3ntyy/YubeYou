"""YubeYou — локальный видеохостинг без сторонних зависимостей.

Запуск: py server.py
Открыть: http://localhost:8000
"""
import hashlib
import json
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(ROOT, "data", "yubeyou.db")
UPLOADS = os.path.join(ROOT, "uploads")
SEED_PATH = os.path.join(ROOT, "data", "seed.json")
PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "0.0.0.0")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(UPLOADS, exist_ok=True)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS channels (
            id TEXT PRIMARY KEY, name TEXT, handle TEXT, subscribers INTEGER,
            color TEXT, verified INTEGER, category TEXT, description TEXT
        );
        CREATE TABLE IF NOT EXISTS videos (
            id TEXT PRIMARY KEY, title TEXT, channel_id TEXT, description TEXT,
            category TEXT, tags TEXT, views INTEGER, likes INTEGER, dislikes INTEGER,
            duration INTEGER, created_at TEXT, palette TEXT, motif TEXT, badge TEXT,
            is_short INTEGER, monetized INTEGER, ad_slots TEXT, video_url TEXT, owner TEXT
        );
        CREATE TABLE IF NOT EXISTS comments (
            id TEXT PRIMARY KEY, video_id TEXT, author TEXT, color TEXT, text TEXT,
            likes INTEGER, created_at TEXT, parent_id TEXT
        );
        CREATE TABLE IF NOT EXISTS user_state (owner TEXT PRIMARY KEY, data TEXT);
        CREATE TABLE IF NOT EXISTS analytics (owner TEXT PRIMARY KEY, data TEXT);
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY, username TEXT UNIQUE, pass_hash TEXT, salt TEXT,
            channel_id TEXT, created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id TEXT, created_at TEXT);
    """)
    if conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0] == 0:
        with open(SEED_PATH, encoding="utf-8") as f:
            seed = json.load(f)
        for c in seed["channels"]:
            conn.execute("INSERT INTO channels VALUES (?,?,?,?,?,?,?,?)", (
                c["id"], c["name"], c["handle"], c["subscribers"], c["color"],
                int(c["verified"]), c["category"], c["description"]))
        for v in seed["videos"]:
            conn.execute("INSERT INTO videos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                v["id"], v["title"], v["channelId"], v["description"], v["category"],
                json.dumps(v["tags"], ensure_ascii=False), v["views"], v["likes"], v["dislikes"],
                v["duration"], str(v["createdAt"]), json.dumps(v["palette"]), v["motif"],
                v["badge"], int(v["isShort"]), int(v["monetized"]),
                json.dumps(v["adSlots"]), v["videoUrl"], None))
        for cm in seed["comments"]:
            conn.execute("INSERT INTO comments VALUES (?,?,?,?,?,?,?,?)", (
                cm["id"], cm["videoId"], cm["author"], cm["color"], cm["text"],
                cm["likes"], str(cm["createdAt"]), cm["parentId"]))
        conn.commit()
    conn.close()


def row_to_video(r):
    created = r["created_at"]
    try:
        created = int(created)
    except (ValueError, TypeError):
        pass
    return {
        "id": r["id"], "title": r["title"], "channelId": r["channel_id"],
        "description": r["description"], "category": r["category"],
        "tags": json.loads(r["tags"] or "[]"), "views": r["views"],
        "likes": r["likes"], "dislikes": r["dislikes"], "duration": r["duration"],
        "createdAt": created, "palette": json.loads(r["palette"] or '["#5b6cff","#22d3ee"]'),
        "motif": r["motif"], "badge": r["badge"], "isShort": bool(r["is_short"]),
        "monetized": bool(r["monetized"]), "adSlots": json.loads(r["ad_slots"] or "[]"),
        "videoUrl": r["video_url"], "owner": r["owner"],
    }


def row_to_channel(r):
    return {
        "id": r["id"], "name": r["name"], "handle": r["handle"],
        "subscribers": r["subscribers"], "color": r["color"],
        "verified": bool(r["verified"]), "category": r["category"],
        "description": r["description"],
    }


def row_to_comment(r):
    return {
        "id": r["id"], "videoId": r["video_id"], "author": r["author"],
        "color": r["color"], "text": r["text"], "likes": r["likes"],
        "createdAt": r["created_at"], "parentId": r["parent_id"],
    }


def get_snapshot(conn, owner):
    channels = [row_to_channel(r) for r in conn.execute("SELECT * FROM channels")]
    videos = [row_to_video(r) for r in conn.execute("SELECT * FROM videos ORDER BY rowid")]
    comments = [row_to_comment(r) for r in conn.execute("SELECT * FROM comments")]
    state_row = conn.execute("SELECT data FROM user_state WHERE owner=?", (owner,)).fetchone()
    analytic_row = conn.execute("SELECT data FROM analytics WHERE owner=?", (owner,)).fetchone()
    with open(SEED_PATH, encoding="utf-8") as f:
        default = json.load(f)
    state = json.loads(state_row["data"]) if state_row else default["state"]
    analytics = json.loads(analytic_row["data"]) if analytic_row else default["analytics"]
    return {"channels": channels, "videos": videos, "comments": comments,
            "state": state, "analytics": analytics}


def save_json(conn, table, owner, data):
    conn.execute(f"INSERT INTO {table}(owner,data) VALUES (?,?) "
                 f"ON CONFLICT(owner) DO UPDATE SET data=excluded.data",
                 (owner, json.dumps(data, ensure_ascii=False)))


def hash_pass(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()


def parse_multipart(body, boundary):
    """Минимальный парсер multipart/form-data для загрузки одного файла + полей."""
    fields = {}
    files = {}
    parts = body.split(b"--" + boundary)
    for part in parts:
        if not part or part in (b"\r\n", b"--\r\n", b"--"):
            continue
        if b"\r\n\r\n" not in part:
            continue
        head, content = part.split(b"\r\n\r\n", 1)
        content = content.rstrip(b"\r\n")
        name_m = re.search(rb'name="([^"]+)"', head)
        if not name_m:
            continue
        name = name_m.group(1).decode("utf-8")
        file_m = re.search(rb'filename="([^"]*)"', head)
        if file_m:
            filename = os.path.basename(file_m.group(1).decode("utf-8", "ignore"))
            files[name] = (filename, content)
        else:
            fields[name] = content.decode("utf-8", "ignore")
    return fields, files


class Handler(BaseHTTPRequestHandler):
    server_version = "YubeYou/1.0"

    def log_message(self, fmt, *args):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.address_string()} {fmt % args}")

    def send_error(self, code, message=None, explain=None):
        super().send_error(code, None if message else None, explain=None)

    def send_json(self, data, status=HTTPStatus.OK, extra_headers=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def owner(self):
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        token = cookie.get("yubeyou_session")
        if token and token.value:
            with db() as conn:
                row = conn.execute("SELECT user_id FROM sessions WHERE token=?", (token.value,)).fetchone()
                if row:
                    return (("user:" + row["user_id"]) if row["user_id"] else ("guest:" + token.value)), token.value, None
        token_val = secrets.token_hex(24)
        with db() as conn:
            conn.execute("INSERT INTO sessions(token,user_id,created_at) VALUES (?,NULL,?)",
                         (token_val, datetime.now(timezone.utc).isoformat()))
        set_cookie = f"yubeyou_session={token_val}; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000"
        return "guest:" + token_val, token_val, set_cookie

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/bootstrap":
            owner, _, set_cookie = self.owner()
            with db() as conn:
                snap = get_snapshot(conn, owner)
                user = self.current_user(conn)
            self.send_json({**snap, "user": user},
                           extra_headers={"Set-Cookie": set_cookie} if set_cookie else None)
            return
        if path.startswith("/api/"):
            self.send_json({"error": "Неизвестный эндпоинт"}, HTTPStatus.NOT_FOUND)
            return
        self.serve_static(path)

    def current_user(self, conn):
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        t = cookie.get("yubeyou_session")
        if not t:
            return None
        row = conn.execute("""SELECT u.id, u.username, u.channel_id FROM sessions s
                              JOIN users u ON u.id=s.user_id WHERE s.token=?""", (t.value,)).fetchone()
        if not row:
            return None
        return {"id": row["id"], "username": row["username"], "channelId": row["channel_id"]}

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        if length > 200 * 1024 * 1024:
            self.send_json({"error": "Файл слишком большой (макс. 200 МБ)"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        body = self.rfile.read(length)
        if path == "/api/upload":
            self.handle_upload(body)
            return
        if path != "/api/action":
            self.send_json({"error": "Неизвестный эндпоинт"}, HTTPStatus.NOT_FOUND)
            return
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            self.send_json({"error": "Некорректный JSON"}, HTTPStatus.BAD_REQUEST)
            return
        owner, token, set_cookie = self.owner()
        try:
            result = self.handle_action(owner, token, data.get("type"), data.get("payload") or {})
            self.send_json({"ok": True, **result},
                           extra_headers={"Set-Cookie": set_cookie} if set_cookie else None)
        except ValueError as e:
            self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST,
                           extra_headers={"Set-Cookie": set_cookie} if set_cookie else None)

    def handle_upload(self, body):
        ctype = self.headers.get("Content-Type", "")
        m = re.search(r"boundary=(?:\"([^\"]+)\"|([^;]+))", ctype)
        if not m:
            self.send_json({"error": "Нет boundary"}, HTTPStatus.BAD_REQUEST)
            return
        boundary = (m.group(1) or m.group(2)).strip().encode("utf-8")
        _, files = parse_multipart(body, boundary)
        if "file" not in files:
            self.send_json({"error": "Файл не найден"}, HTTPStatus.BAD_REQUEST)
            return
        filename, content = files["file"]
        ext = os.path.splitext(filename)[1].lower()
        if ext not in (".mp4", ".webm", ".mov", ".mkv", ".m4v", ".ogg", ".ogv"):
            ext = ".mp4"
        name = uuid.uuid4().hex + ext
        with open(os.path.join(UPLOADS, name), "wb") as f:
            f.write(content)
        self.send_json({"ok": True, "url": "/uploads/" + name, "size": len(content), "filename": filename})

    def handle_action(self, owner, token, action, p):
        with db() as conn:
            snap = get_snapshot(conn, owner)
            state = snap["state"]
            analytics = snap["analytics"]
            user = self.current_user(conn)

            if action == "setLikes":
                vid = p["videoId"]
                liked, disliked = bool(p.get("liked")), bool(p.get("disliked"))
                state["likedVideos"] = [x for x in state["likedVideos"] if x != vid]
                state["dislikedVideos"] = [x for x in state["dislikedVideos"] if x != vid]
                row = conn.execute("SELECT likes, dislikes FROM videos WHERE id=?", (vid,)).fetchone()
                if row:
                    old_liked = vid in snap["state"]["likedVideos"]
                    old_disliked = vid in snap["state"]["dislikedVideos"]
                    dl = int(liked) - int(old_liked)
                    dd = int(disliked) - int(old_disliked)
                    conn.execute("UPDATE videos SET likes=MAX(0,likes+?), dislikes=MAX(0,dislikes+?) WHERE id=?",
                                 (dl, dd, vid))
                if liked:
                    state["likedVideos"].append(vid)
                if disliked:
                    state["dislikedVideos"].append(vid)
                save_json(conn, "user_state", owner, state)
                out = dict(conn.execute("SELECT likes, dislikes FROM videos WHERE id=?", (vid,)).fetchone() or {})
                return {"counts": out}

            if action == "setWatchLater":
                vid = p["videoId"]
                lst = state["watchLater"]
                if p.get("save") and vid not in lst:
                    lst.append(vid)
                elif not p.get("save"):
                    state["watchLater"] = [x for x in lst if x != vid]
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "addHistory":
                vid = p["videoId"]
                state["history"] = [vid] + [x for x in state["history"] if x != vid]
                state["history"] = state["history"][:100]
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "clearHistory":
                state["history"] = []
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "setSubscribe":
                cid = p["channelId"]
                subs = state["subscriptions"]
                add = bool(p.get("subscribe"))
                if add and cid not in subs:
                    subs.append(cid)
                elif not add:
                    state["subscriptions"] = [x for x in subs if x != cid]
                conn.execute("UPDATE channels SET subscribers=MAX(0,subscribers+?) WHERE id=?",
                             (1 if add else -1, cid))
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "addComment":
                vid = p["videoId"]
                text = str(p.get("text", "")).strip()[:2000]
                if not text:
                    raise ValueError("Комментарий пустой")
                author = user["username"] if user else "Вы"
                cm = {
                    "id": "cm_" + uuid.uuid4().hex[:12], "videoId": vid, "author": author,
                    "color": "#a855f7", "text": text, "likes": 0, "createdAt": "только что",
                    "parentId": p.get("parentId"),
                }
                conn.execute("INSERT INTO comments VALUES (?,?,?,?,?,?,?,?)",
                             (cm["id"], vid, cm["author"], cm["color"], cm["text"], 0, cm["createdAt"], cm["parentId"]))
                return {"comment": cm}

            if action == "likeComment":
                cid = p["commentId"]
                lst = state["commentLikes"]
                if cid in lst:
                    lst.remove(cid)
                    conn.execute("UPDATE comments SET likes=MAX(0,likes-1) WHERE id=?", (cid,))
                else:
                    lst.append(cid)
                    conn.execute("UPDATE comments SET likes=likes+1 WHERE id=?", (cid,))
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "addVideo":
                v = p["video"]
                vid = v.get("id") or "u_" + uuid.uuid4().hex[:10]
                channel = state["myChannel"]
                conn.execute("""INSERT OR IGNORE INTO channels VALUES (?,?,?,?,?,?,?,?)""",
                             (channel["id"], channel["name"], channel["handle"], channel["subscribers"],
                              channel["color"], 0, "Мой канал", channel["description"]))
                conn.execute("UPDATE channels SET name=?, handle=?, description=? WHERE id=?",
                             (channel["name"], channel["handle"], channel["description"], channel["id"]))
                conn.execute("INSERT INTO videos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                    vid, v["title"], channel["id"], v.get("description", ""), v.get("category", "Другое"),
                    json.dumps(v.get("tags", []), ensure_ascii=False), 0, 0, 0,
                    int(v.get("duration", 0)), datetime.now(timezone.utc).isoformat(),
                    json.dumps(v.get("palette", ["#a855f7", "#5b6cff"])), v.get("motif", "grid"),
                    "НОВОЕ", 1 if v.get("isShort") else 0, 1,
                    json.dumps(["preroll", "midroll", "postroll"]), v.get("videoUrl"), owner))
                return {"video": row_to_video(conn.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())}

            if action == "deleteVideo":
                conn.execute("DELETE FROM videos WHERE id=? AND owner=?", (p["videoId"], owner))
                conn.execute("DELETE FROM comments WHERE video_id=?", (p["videoId"],))
                return {}

            if action == "recordView":
                vid = p["videoId"]
                row = conn.execute("SELECT views, duration FROM videos WHERE id=?", (vid,)).fetchone()
                if row:
                    conn.execute("UPDATE videos SET views=views+1 WHERE id=?", (vid,))
                    analytics["watchMinutes"] += row["duration"] / 60.0
                    analytics["events"].append({"type": "view", "videoId": vid,
                                                "ts": datetime.now(timezone.utc).isoformat()})
                    analytics["events"] = analytics["events"][-400:]
                    save_json(conn, "analytics", owner, analytics)
                return {}

            if action == "recordAd":
                rev = float(p.get("revenue", 0))
                analytics["impressions"] += 1
                analytics["adRevenue"] += rev
                analytics["events"].append({"type": "ad", "videoId": p.get("videoId"), "revenue": rev,
                                            "slot": p.get("slot", "preroll"),
                                            "ts": datetime.now(timezone.utc).isoformat()})
                analytics["events"] = analytics["events"][-400:]
                save_json(conn, "analytics", owner, analytics)
                return {"adRevenue": analytics["adRevenue"]}

            if action == "setSettings":
                state["settings"].update(p.get("settings") or {})
                save_json(conn, "user_state", owner, state)
                return {}

            if action == "updateChannel":
                state["myChannel"].update(p.get("channel") or {})
                save_json(conn, "user_state", owner, state)
                conn.execute("UPDATE channels SET name=?, handle=?, description=? WHERE id=?",
                             (state["myChannel"]["name"], state["myChannel"]["handle"],
                              state["myChannel"]["description"], state["myChannel"]["id"]))
                return {"channel": state["myChannel"]}

            if action == "register":
                username = str(p.get("username", "")).strip()
                password = str(p.get("password", ""))
                if len(username) < 3 or len(username) > 24:
                    raise ValueError("Логин должен быть от 3 до 24 символов")
                if len(password) < 4:
                    raise ValueError("Пароль слишком короткий")
                if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                    raise ValueError("Такой логин уже занят")
                uid = "u_" + uuid.uuid4().hex[:10]
                salt = secrets.token_hex(16)
                chid = "c_" + uid
                conn.execute("INSERT INTO users VALUES (?,?,?,?,?,?)",
                             (uid, username, hash_pass(password, salt), salt, chid,
                              datetime.now(timezone.utc).isoformat()))
                conn.execute("INSERT INTO channels VALUES (?,?,?,?,?,?,?,?)",
                             (chid, username, "@" + username.lower(), 1, "#a855f7", 0,
                              "Мой канал", "Новый канал на YubeYou"))
                state["myChannel"] = {"id": chid, "name": username, "handle": "@" + username.lower(),
                                      "subscribers": 1, "color": "#a855f7", "verified": False,
                                      "description": "Новый канал на YubeYou"}
                save_json(conn, "user_state", owner, state)
                conn.execute("UPDATE sessions SET user_id=? WHERE token=?", (uid, token))
                return {"user": {"id": uid, "username": username, "channelId": chid}}

            if action == "login":
                username = str(p.get("username", "")).strip()
                password = str(p.get("password", ""))
                row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
                if not row or row["pass_hash"] != hash_pass(password, row["salt"]):
                    raise ValueError("Неверный логин или пароль")
                conn.execute("UPDATE sessions SET user_id=? WHERE token=?", (row["id"], token))
                return {"user": {"id": row["id"], "username": row["username"], "channelId": row["channel_id"]}}

            if action == "logout":
                conn.execute("UPDATE sessions SET user_id=NULL WHERE token=?", (token,))
                return {"user": None}

            if action == "resetSeed":
                with db() as c2:
                    for t in ("channels", "videos", "comments"):
                        c2.execute(f"DELETE FROM {t}")
                init_db()
                return {}

            raise ValueError("Неизвестное действие: " + str(action))

    def serve_static(self, path):
        rel = unquote(path).lstrip("/") or "index.html"
        full = os.path.normpath(os.path.join(ROOT, rel))
        if not full.startswith(ROOT + os.sep) and full != ROOT:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if os.path.isdir(full):
            full = os.path.join(full, "index.html")
        if not os.path.isfile(full):
            self.send_error(HTTPStatus.NOT_FOUND, "Файл не найден")
            return
        ctype, _ = mimetypes.guess_type(full)
        if full.lower().endswith((".js", ".mjs")):
            ctype = "text/javascript; charset=utf-8"
        elif full.lower().endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif full.lower().endswith(".svg"):
            ctype = "image/svg+xml"
        ctype = ctype or "application/octet-stream"
        size = os.path.getsize(full)
        range_hdr = self.headers.get("Range")
        start, end = 0, size - 1
        status = HTTPStatus.OK
        if range_hdr and range_hdr.startswith("bytes="):
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr)
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
                elif not m.group(1):
                    start = max(0, size - int(m.group(2)))
                if start > end or start >= size:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
                status = HTTPStatus.PARTIAL_CONTENT
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with open(full, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)


if __name__ == "__main__":
    init_db()
    print(f"YubeYou запущена: http://localhost:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()

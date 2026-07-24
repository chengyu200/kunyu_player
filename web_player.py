#!/usr/bin/env python3
# web_player.py — 鲲宇播放器 Web 版后端

from flask import Flask, jsonify, request, render_template
import requests
import os

# ===== 配置 =====
VOLUMIO_API = "http://192.168.3.220:3000/api/v1"
PORT = 8080

app = Flask(__name__)

# ===== 内部工具 =====
def _volumio_get(path, params=None, timeout=3):
    try:
        r = requests.get(f"{VOLUMIO_API}{path}", params=params, timeout=timeout)
        return r.json(), r.status_code
    except requests.exceptions.ConnectionError:
        return {"error": "无法连接 Volumio，请检查网络"}, 503
    except requests.exceptions.Timeout:
        return {"error": "Volumio 响应超时"}, 504
    except Exception as e:
        return {"error": str(e)}, 500

# ===== API 路由 =====

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/state")
def api_state():
    data, code = _volumio_get("/getState")
    return jsonify(data), code

@app.route("/api/playlists")
def api_playlists():
    data, code = _volumio_get("/listplaylists")
    # 统一成 [{name: ...}] 格式，方便前端处理
    if isinstance(data, list):
        normalized = []
        for item in data:
            if isinstance(item, str):
                normalized.append({"name": item})
            elif isinstance(item, dict):
                normalized.append(item)
        return jsonify(normalized), code
    return jsonify(data), code

@app.route("/api/cmd/<cmd>")
def api_cmd(cmd):
    """通用命令转发：/api/cmd/play  /api/cmd/pause  /api/cmd/next ..."""
    allowed = {"play", "pause", "stop", "toggle", "prev", "next",
               "volume", "random", "repeat", "repeatSingle", "playplaylist",
               "clearQueue", "shuffle", "seek"}
    if cmd not in allowed:
        return jsonify({"error": "不支持的命令"}), 400

    params = {"cmd": cmd}
    # 把 query string 里的额外参数透传给 Volumio
    for k, v in request.args.items():
        params[k] = v

    data, code = _volumio_get("/commands/", params=params)
    return jsonify(data), code

@app.route("/api/volume", methods=["POST"])
def api_volume():
    """POST /api/volume  body: {"volume": 60}"""
    body = request.get_json(silent=True) or {}
    vol = body.get("volume")
    if vol is None:
        return jsonify({"error": "缺少 volume 参数"}), 400
    vol = max(0, min(100, int(vol)))
    data, code = _volumio_get("/commands/", params={"cmd": "volume", "volume": vol})
    return jsonify(data), code

@app.route("/api/queue")
def api_queue():
    """GET /api/queue  返回当前播放队列"""
    data, code = _volumio_get("/getQueue")
    return jsonify(data), code

@app.route("/api/playlist/play", methods=["POST"])
def api_play_playlist():
    """POST /api/playlist/play  body: {"name": "歌单名"}"""
    body = request.get_json(silent=True) or {}
    name = body.get("name", "")
    if not name:
        return jsonify({"error": "缺少 name 参数"}), 400
    data, code = _volumio_get("/commands/", params={"cmd": "playplaylist", "name": name})
    return jsonify(data), code

if __name__ == "__main__":
    print(f"\n🎵 鲲宇播放器 Web 版")
    print(f"   本机访问: http://127.0.0.1:{PORT}")
    print(f"   局域网访问: http://<本机IP>:{PORT}")
    print(f"   Volumio: {VOLUMIO_API}\n")
    app.run(host="0.0.0.0", port=PORT, debug=False)

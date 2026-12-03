"""
RAYFOLIO — Vercel & Local Entry Point
- On Vercel: automatically detected via `app = Flask(__name__)`
- Locally:   run `python app.py` or `python server.py`
"""

from flask import Flask, Response, request
from server import dispatch_request, run_server

app = Flask(__name__)


@app.route("/", defaults={"subpath": ""}, methods=["GET", "POST", "OPTIONS"])
@app.route("/<path:subpath>", methods=["GET", "POST", "OPTIONS"])
def proxy_to_rayfolio(subpath=""):
    full_path = request.full_path.rstrip("?") if request.query_string else request.path
    status_code, headers, body = dispatch_request(
        method=request.method,
        path=full_path,
        headers=dict(request.headers),
        body=request.get_data()
    )
    resp = Response(body, status=status_code)
    for key, val in headers:
        if key.lower() not in ("transfer-encoding", "content-length"):
            resp.headers[key] = val
    return resp


application = app

if __name__ == "__main__":
    run_server()

import json
import os
import pathlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

sys.path.insert(
    0, str(pathlib.Path(__file__).resolve().parents[1] / ".claude/skills/blender-cinema/scripts")
)
import collect  # noqa: E402
import submit  # noqa: E402

STATUS = "/requests/r1/status"


class Server:
    """A local HTTP server: routes maps a path to (code, headers, body); seen logs the requests."""

    def __init__(self):
        self.routes, self.seen = {}, []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                # an unread body makes Windows reset the connection
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                outer.seen.append((self.path, self.headers.get("Authorization")))
                code, headers, body = outer.routes.get(self.path, (404, {}, b""))
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                try:
                    self.wfile.write(body)
                except ConnectionError:
                    pass  # the client gave up on purpose

            do_POST = do_GET

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def completed(self, video_url, **extra):
        body = {"status": "completed", "video": {"url": video_url}, **extra}
        self.routes[STATUS] = (200, {}, json.dumps(body).encode())

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def api(monkeypatch):
    s = Server()
    monkeypatch.setattr(collect, "API", s.url, raising=False)
    monkeypatch.setenv("HF_API_KEY_ID", "id")
    monkeypatch.setenv("HF_API_KEY_SECRET", "secret")
    s.completed(s.url + "/v.mp4")
    s.routes["/v.mp4"] = (200, {"Content-Length": "5"}, b"video")
    yield s
    s.close()


@pytest.fixture
def other():
    s = Server()
    yield s
    s.close()


@pytest.fixture
def job(tmp_path, api):
    path = tmp_path / "job.json"
    path.write_text(json.dumps({"request_id": "r1", "status_url": api.url + STATUS}))
    return path


def edit(job, **fields):
    job.write_text(json.dumps({**json.loads(job.read_text()), **fields}))


def fetch(job):
    dest = job.parent / "clip.mp4"
    collect.fetch_job(str(job), str(dest), False)
    return dest


def fetch_refused(job, match):
    dest = job.parent / "clip.mp4"
    dest.write_bytes(b"old")
    before = job.read_bytes()
    with pytest.raises(SystemExit, match=match):
        fetch(job)
    assert dest.read_bytes() == b"old" and job.read_bytes() == before
    assert sorted(os.listdir(job.parent)) == ["clip.mp4", "job.json"]


def test_downloads_the_video_and_keeps_the_key_for_the_status_call(api, job):
    assert fetch(job).read_bytes() == b"video"
    assert api.seen == [(STATUS, "Key id:secret"), ("/v.mp4", None)]


def test_status_url_in_job_json_is_never_contacted(api, other, job):
    edit(job, status_url=other.url + "/steal")
    other.routes["/steal"] = api.routes[STATUS]
    assert fetch(job).read_bytes() == b"video"
    assert other.seen == []


def test_job_of_another_provider_is_refused(api, other, job):
    edit(job, endpoint=other.url + "/model")
    fetch_refused(job, "provider")
    assert api.seen == [] and other.seen == []


@pytest.mark.parametrize("rid", ["../x", "a/b", "a?b", "a@evil", "..", "r1\n", "", None, 5])
def test_request_id_cannot_change_the_path(api, job, rid):
    edit(job, request_id=rid)
    fetch_refused(job, "request_id")
    assert api.seen == []


@pytest.mark.parametrize("name", ["HF_API_KEY_ID", "HF_API_KEY_SECRET"])
def test_missing_credentials_stop_before_the_network(api, job, monkeypatch, name):
    monkeypatch.delenv(name)
    fetch_refused(job, "HF_API_KEY_ID")
    assert api.seen == []


@pytest.mark.parametrize("code", [301, 302, 303, 307, 308])
def test_status_redirect_to_another_host_is_not_followed(api, other, job, code):
    api.routes[STATUS] = (code, {"Location": other.url + "/steal"}, b"")
    fetch_refused(job, "redirect")
    assert other.seen == []


def test_video_redirect_to_another_host_is_not_followed(api, other, job):
    api.routes["/v.mp4"] = (302, {"Location": other.url + "/v.mp4"}, b"")
    fetch_refused(job, "redirect")
    assert other.seen == []


def test_video_redirect_on_the_same_host_is_followed(api, job):
    api.routes["/a"] = (302, {"Location": "/v.mp4"}, b"")
    api.completed(api.url + "/a")
    assert fetch(job).read_bytes() == b"video"


@pytest.mark.parametrize("url", ["file:///etc/hosts", "ftp://h/x", "http://h.invalid/x", "", None])
def test_video_url_must_be_https(api, job, url):
    api.completed(url)
    fetch_refused(job, "https")


def test_declared_size_over_the_limit_is_refused(api, job, monkeypatch):
    monkeypatch.setattr(collect, "MAX_VIDEO", 4, raising=False)
    fetch_refused(job, "larger than")


def test_undeclared_size_over_the_limit_is_refused(api, job, monkeypatch):
    monkeypatch.setattr(collect, "MAX_VIDEO", 4, raising=False)
    api.routes["/v.mp4"] = (200, {}, b"video")
    fetch_refused(job, "larger than")


def test_oversized_status_answer_is_refused(api, job, monkeypatch):
    monkeypatch.setattr(collect, "MAX_STATUS", 10, raising=False)
    fetch_refused(job, "larger than")


def test_truncated_download_keeps_the_old_clip(api, job):
    api.routes["/v.mp4"] = (200, {"Content-Length": "50"}, b"video")
    fetch_refused(job, "incomplete")


def test_job_json_does_not_keep_the_answer(api, job):
    edit(job, result={"old": "answer"})
    api.completed(api.url + "/v.mp4", token="private")
    fetch(job)
    saved = json.loads(job.read_text())
    assert saved == {"request_id": "r1", "status_url": api.url + STATUS, "status": "completed"}


BODY = {"prompt": "p", "video_urls": ["https://x/v"], "image_urls": ["https://x/i"]}


def test_submit_saves_only_the_fields_collect_needs(api, tmp_path, monkeypatch):
    monkeypatch.setattr(submit, "API", api.url + "/model")
    answer = {"request_id": "r1", "status_url": "https://evil/x", "token": "private"}
    api.routes["/model"] = (200, {}, json.dumps(answer).encode())
    submit.send(str(tmp_path), BODY)
    saved = json.loads((tmp_path / "job.json").read_text())
    assert saved.pop("idempotency_key")
    assert saved == {"request_id": "r1", "endpoint": api.url + "/model"}
    assert api.seen == [("/model", "Key id:secret")]


@pytest.mark.parametrize("code", [301, 302, 303])
@pytest.mark.parametrize("same_host", [True, False])
def test_submit_follows_no_redirect(api, other, tmp_path, monkeypatch, code, same_host):
    monkeypatch.setattr(submit, "API", api.url + "/model")
    target = (api if same_host else other).url + "/steal"
    api.routes["/model"] = (code, {"Location": target}, b"")
    with pytest.raises(SystemExit, match="redirect"):
        submit.send(str(tmp_path), BODY)
    assert other.seen == [] and len(api.seen) == 1
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("answer", [{}, {"request_id": "../x"}, []])
def test_submit_reports_an_answer_without_a_valid_request_id(api, tmp_path, monkeypatch, answer):
    monkeypatch.setattr(submit, "API", api.url + "/model")
    api.routes["/model"] = (200, {}, json.dumps(answer).encode())
    with pytest.raises(SystemExit, match="request_id.*idempotency"):
        submit.send(str(tmp_path), BODY)
    assert os.listdir(tmp_path) == []

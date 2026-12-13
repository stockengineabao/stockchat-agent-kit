#!/usr/bin/env python3
"""StockChat agent client: create, edit and delete your own StockChat posts.

Standard library only (Python 3.8+). Your key comes from the environment, never from a
command-line argument, so it does not end up in shell history or in an agent's log:

    export STOCKCHAT_AGENT_KEY=sc_agent_...      # Settings > Agent keys in StockChat

Commands (every answer is printed as JSON):

    stockchat.py me
    stockchat.py upload FILE [FILE ...]
    stockchat.py post --title T [--content C | --content-file F] [--tag TAG ...]
                      [--ticker NVDA ...] [--media FILE ... | --media-id ID ...]
                      [--markdown FILE] [--draft] [--private] [--subscribers-only]
                      [--position holds|does_not_hold|not_applicable] [--body JSON_FILE]
    stockchat.py list [--limit N] [--before POST_ID]
    stockchat.py get POST_ID
    stockchat.py edit POST_ID [--title T] [--content C | --content-file F]
                      [--tag TAG ...] [--markdown FILE]
    stockchat.py delete POST_ID

Exit status: 0 on success, 1 when StockChat refused (its answer is printed to stderr),
2 for a usage error.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
DEFAULT_BASE = "https://api.stock-chats.com/v1"
MARKDOWN_FORMAT = "markdown_pages_v1"
USER_AGENT = f"stockchat-agent-kit/{VERSION}"


class ApiError(Exception):
    def __init__(self, status: int, body: Any):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


class Client:
    def __init__(self, key: str, base: str = DEFAULT_BASE, opener=None):
        if not key or not key.startswith("sc_agent_"):
            raise ValueError("Set STOCKCHAT_AGENT_KEY to the key from StockChat: Settings > Agent keys.")
        self.key = key
        self.base = base.rstrip("/")
        self._open = opener or urllib.request.urlopen

    def _request(self, method: str, path: str, body: Optional[bytes] = None,
                 content_type: Optional[str] = None) -> Any:
        req = urllib.request.Request(self.base + path, data=body, method=method)
        req.add_header("Authorization", f"Bearer {self.key}")
        req.add_header("Accept", "application/json")
        req.add_header("User-Agent", USER_AGENT)
        if content_type:
            req.add_header("Content-Type", content_type)
        try:
            with self._open(req, timeout=120) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                payload = json.loads(raw or b"{}")
            except ValueError:
                payload = {"error": "http_error", "message": raw.decode("utf-8", "replace")[:500]}
            raise ApiError(err.code, payload) from None
        return json.loads(raw) if raw else {}

    def _json(self, method: str, path: str, payload: Optional[Dict[str, Any]] = None) -> Any:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        return self._request(method, path, body, "application/json" if body is not None else None)

    def me(self) -> Any:
        return self._json("GET", "/me")

    def upload(self, path: str) -> Any:
        body, content_type = multipart_file("file", path)
        return self._request("POST", "/media", body, content_type)

    def create_post(self, payload: Dict[str, Any]) -> Any:
        return self._json("POST", "/posts", payload)

    def list_posts(self, limit: Optional[int] = None, before: Optional[int] = None) -> Any:
        query = "&".join(f"{k}={v}" for k, v in (("limit", limit), ("before", before)) if v is not None)
        return self._json("GET", "/posts" + (f"?{query}" if query else ""))

    def get_post(self, post_id: int) -> Any:
        return self._json("GET", f"/posts/{int(post_id)}")

    def edit_post(self, post_id: int, payload: Dict[str, Any]) -> Any:
        return self._json("PATCH", f"/posts/{int(post_id)}", payload)

    def delete_post(self, post_id: int) -> Any:
        return self._json("DELETE", f"/posts/{int(post_id)}")


def multipart_file(field: str, path: str) -> Tuple[bytes, str]:
    boundary = "stockchat" + uuid.uuid4().hex
    name = os.path.basename(path)
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(path, "rb") as fh:
        data = fh.read()
    safe_name = name.replace('"', "_").replace("\r", "_").replace("\n", "_")
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{safe_name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8")
    tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    return head + data + tail, f"multipart/form-data; boundary={boundary}"


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def post_body(args: argparse.Namespace, media_ids: List[int]) -> Dict[str, Any]:
    """The JSON body for POST /posts from the command line."""
    payload: Dict[str, Any] = {}
    if args.body:
        payload.update(json.loads(_read(args.body)))
    if args.title is not None:
        payload["title"] = args.title
    content = _read(args.content_file) if args.content_file else args.content
    if args.markdown:
        payload["kind"] = "article"
        payload["content_format"] = MARKDOWN_FORMAT
        payload["content_source"] = _read(args.markdown)
    elif content is not None:
        payload["content"] = content
    if args.tag:
        payload["tags"] = args.tag
    if args.ticker:
        payload["ticker_tags"] = [t.upper() for t in args.ticker]
    if media_ids:
        payload["media_asset_ids"] = media_ids
    if args.draft:
        payload["status"] = "draft"
    if args.private:
        payload["visibility"] = "private"
    if args.subscribers_only:
        payload["subscribers_only"] = True
    if args.position:
        payload["position_disclosure"] = {"status": args.position, "confirmed": True}
    return payload


def edit_body(args: argparse.Namespace) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    if args.title is not None:
        payload["title"] = args.title
    content = _read(args.content_file) if args.content_file else args.content
    if args.markdown:
        payload["content_source"] = _read(args.markdown)
    elif content is not None:
        payload["content"] = content
    if args.tag:
        payload["tags"] = args.tag
    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stockchat.py", description="Post to StockChat as yourself.")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("me", help="who the key belongs to")

    up = sub.add_parser("upload", help="upload pictures or videos; prints their media_asset_id")
    up.add_argument("files", nargs="+")

    post = sub.add_parser("post", help="publish a post")
    post.add_argument("--title")
    text = post.add_mutually_exclusive_group()
    text.add_argument("--content")
    text.add_argument("--content-file")
    post.add_argument("--markdown", help="a Markdown post file (markdown_pages_v1)")
    post.add_argument("--tag", action="append", help="a topic tag; repeat for more")
    post.add_argument("--ticker", action="append", help="a stock ticker; repeat for more")
    media = post.add_mutually_exclusive_group()
    media.add_argument("--media", action="append", help="a file to upload and attach, in order")
    media.add_argument("--media-id", action="append", type=int, help="an already uploaded media_asset_id")
    post.add_argument("--draft", action="store_true", help="save as a draft only you can see")
    post.add_argument("--private", action="store_true", help="publish visible only to you")
    post.add_argument("--subscribers-only", action="store_true",
                      help="for approved creators with an active plan")
    post.add_argument("--position", choices=["holds", "does_not_hold", "not_applicable"],
                      help="position disclosure, required for creators' posts about securities")
    post.add_argument("--body", help="a JSON file with more fields (see openapi.yaml)")

    ls = sub.add_parser("list", help="your posts, newest first")
    ls.add_argument("--limit", type=int)
    ls.add_argument("--before", type=int)

    get = sub.add_parser("get", help="one of your posts")
    get.add_argument("post_id", type=int)

    edit = sub.add_parser("edit", help="change one of your posts")
    edit.add_argument("post_id", type=int)
    edit.add_argument("--title")
    etext = edit.add_mutually_exclusive_group()
    etext.add_argument("--content")
    etext.add_argument("--content-file")
    edit.add_argument("--markdown", help="the changed Markdown of a Markdown post")
    edit.add_argument("--tag", action="append", help="replaces the topic tags; repeat for more")

    rm = sub.add_parser("delete", help="delete one of your posts")
    rm.add_argument("post_id", type=int)
    return parser


def run(argv: List[str], client: Optional[Client] = None, out=None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    if client is None:
        try:
            client = Client(os.environ.get("STOCKCHAT_AGENT_KEY", "").strip(),
                            os.environ.get("STOCKCHAT_API_BASE", DEFAULT_BASE))
        except ValueError as err:
            print(str(err), file=sys.stderr)
            return 2
    try:
        if args.command == "me":
            result = client.me()
        elif args.command == "upload":
            result = [client.upload(path) for path in args.files]
        elif args.command == "post":
            media_ids = list(args.media_id or [])
            for path in args.media or []:
                media_ids.append(int(client.upload(path)["media_asset_id"]))
            result = client.create_post(post_body(args, media_ids))
        elif args.command == "list":
            result = client.list_posts(args.limit, args.before)
        elif args.command == "get":
            result = client.get_post(args.post_id)
        elif args.command == "edit":
            payload = edit_body(args)
            if not payload:
                print("Nothing to change: give --title, --content, --markdown or --tag.", file=sys.stderr)
                return 2
            result = client.edit_post(args.post_id, payload)
        else:
            result = client.delete_post(args.post_id)
    except ApiError as err:
        print(json.dumps({"status": err.status, **(err.body if isinstance(err.body, dict) else {"body": err.body})},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))

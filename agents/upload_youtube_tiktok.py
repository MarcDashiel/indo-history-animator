"""
Standalone Uploader for Indonesian History Fun-Fact Channel (YouTube Shorts + TikTok).
Uses ISOLATED credentials inside `indo-history-animator/secrets/` — completely separate
from `yt-shorts-multiagent`.

Commands:
  Auth YouTube (once):  python agents/upload_youtube_tiktok.py --auth-youtube
  Auth TikTok (once):   python agents/upload_youtube_tiktok.py --auth-tiktok
  Upload Both:          python agents/upload_youtube_tiktok.py --video output_v7/tan_malaka_v7_FINAL.mp4 --title "..."
  Test TikTok Only:     python agents/upload_youtube_tiktok.py --video output_v7/tan_malaka_v7_FINAL.mp4 --title "..." --only-tiktok
"""

import argparse
import http.server
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_CFG = os.path.join(ROOT_DIR, "config", "upload_config.json")


def load_cfg():
    with open(UPLOAD_CFG, "r", encoding="utf-8") as f:
        return json.load(f)


def auth_youtube(cfg):
    from google_auth_oauthlib.flow import InstalledAppFlow
    scopes = ["https://www.googleapis.com/auth/youtube.upload"]
    client_secrets = os.path.join(ROOT_DIR, cfg["youtube"]["client_secrets_file"])
    token_file = os.path.join(ROOT_DIR, cfg["youtube"]["token_file"])
    if not os.path.exists(client_secrets):
        raise SystemExit(
            f"Missing {client_secrets}.\n"
            "Download your OAuth Desktop App JSON from Google Cloud Console and save it there first."
        )
    flow = InstalledAppFlow.from_client_secrets_file(client_secrets, scopes=scopes)
    creds = flow.run_local_server(port=0)
    os.makedirs(os.path.dirname(token_file), exist_ok=True)
    with open(token_file, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    print(f"[YouTube] Saved NEW channel token -> {token_file}")


def auth_tiktok(cfg):
    """Runs local OAuth2 login for your NEW TikTok account and saves access_token + refresh_token."""
    creds_path = os.path.join(ROOT_DIR, cfg["tiktok"]["credentials_file"])
    if not os.path.exists(creds_path):
        raise SystemExit(
            f"Missing {creds_path}.\n"
            "Copy secrets/tiktok_credentials_indo_history.example.json -> "
            "secrets/tiktok_credentials_indo_history.json and fill client_key & client_secret first."
        )
    with open(creds_path, "r", encoding="utf-8") as f:
        tk = json.load(f)
    client_key = tk.get("client_key", "").strip()
    client_secret = tk.get("client_secret", "").strip()
    if not client_key or "PASTE_" in client_key or not client_secret or "PASTE_" in client_secret:
        raise SystemExit("Please paste your TikTok client_key and client_secret into tiktok_credentials_indo_history.json first.")

    redirect_uri = cfg["tiktok"].get("redirect_uri", "http://127.0.0.1:8765/callback")
    state = secrets.token_urlsafe(16)
    import hashlib
    code_verifier = secrets.token_urlsafe(48)
    code_challenge = hashlib.sha256(code_verifier.encode("ascii")).hexdigest()
    scope = "user.info.basic,video.upload"
    auth_url = (
        "https://www.tiktok.com/v2/auth/authorize/?"
        + urllib.parse.urlencode({
            "client_key": client_key,
            "scope": scope,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        })
    )

    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            result["code"] = qs.get("code", [""])[0]
            result["error"] = qs.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>TikTok connected! You can close this tab and return to PowerShell.</h2>")

        def log_message(self, format, *args):
            pass

    parsed_redir = urllib.parse.urlparse(redirect_uri)
    server = http.server.HTTPServer((parsed_redir.hostname or "127.0.0.1", parsed_redir.port or 8765), Handler)
    print(f"[TikTok] Opening browser for login...\n  If it doesn't open, visit:\n  {auth_url}")
    webbrowser.open(auth_url)
    server.handle_request()
    server.server_close()

    if result.get("error") or not result.get("code"):
        raise SystemExit(f"[TikTok] Auth failed: {result}")

    # Exchange authorization code for access_token + refresh_token
    token_data = urllib.parse.urlencode({
        "client_key": client_key,
        "client_secret": client_secret,
        "code": result["code"],
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://open.tiktokapis.com/v2/oauth/token/",
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        tok = json.loads(resp.read().decode("utf-8"))
    if not tok.get("access_token"):
        raise SystemExit(f"[TikTok] Token exchange failed: {tok}")

    tk["access_token"] = tok["access_token"]
    tk["refresh_token"] = tok.get("refresh_token", "")
    tk["open_id"] = tok.get("open_id", "")
    with open(creds_path, "w", encoding="utf-8") as f:
        json.dump(tk, f, indent=2, ensure_ascii=False)
    print(f"[TikTok] Connected! Saved tokens -> {creds_path}")


def refresh_tiktok_token_if_needed(tk, creds_path):
    if tk.get("refresh_token") and tk.get("client_key") and tk.get("client_secret"):
        data = urllib.parse.urlencode({
            "client_key": tk["client_key"],
            "client_secret": tk["client_secret"],
            "grant_type": "refresh_token",
            "refresh_token": tk["refresh_token"],
        }).encode("utf-8")
        try:
            req = urllib.request.Request(
                "https://open.tiktokapis.com/v2/oauth/token/",
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                rj = json.loads(resp.read().decode("utf-8"))
            if rj.get("access_token"):
                tk["access_token"] = rj["access_token"]
                if rj.get("refresh_token"):
                    tk["refresh_token"] = rj["refresh_token"]
                with open(creds_path, "w", encoding="utf-8") as f:
                    json.dump(tk, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[TikTok] Warning: token refresh skipped ({e})")
    return tk


def upload_youtube(video_path, title, description, cfg, publish_at=None):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    token_file = os.path.join(ROOT_DIR, cfg["youtube"]["token_file"])
    if not os.path.exists(token_file):
        print("[YouTube] Skipped: run `--auth-youtube` first to connect your new channel.")
        return None
    creds = Credentials.from_authorized_user_file(token_file, ["https://www.googleapis.com/auth/youtube.upload"])
    yt = build("youtube", "v3", credentials=creds)
    status = {
        "privacyStatus": "private" if publish_at else cfg["youtube"]["default_privacy"],
        "selfDeclaredMadeForKids": False,
    }
    if publish_at:
        status["publishAt"] = publish_at
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": cfg["youtube"]["default_tags"],
            "categoryId": cfg["youtube"]["category_id"],
        },
        "status": status,
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = req.execute()
    vid_id = resp.get("id")
    if publish_at:
        print(f"[YouTube] Scheduled for {publish_at}! https://youtube.com/shorts/{vid_id}")
    else:
        print(f"[YouTube] Uploaded! https://youtube.com/shorts/{vid_id}")
    return vid_id


def upload_tiktok(video_path, title, cfg, mode_override=None):
    import urllib.error
    creds_path = os.path.join(ROOT_DIR, cfg["tiktok"]["credentials_file"])
    if not os.path.exists(creds_path):
        print(f"[TikTok] Skipped: create {creds_path} and run `--auth-tiktok` first.")
        return None
    with open(creds_path, "r", encoding="utf-8") as f:
        tk = json.load(f)
    token = tk.get("access_token", "")
    if not token or "PASTE_" in token:
        print("[TikTok] Skipped: run `--auth-tiktok` first to authorize your TikTok account.")
        return None

    size = os.path.getsize(video_path)
    mode = mode_override or cfg["tiktok"].get("mode", "inbox")
    hashtags = " ".join(cfg["tiktok"]["default_hashtags"])
    caption = f"{title} {hashtags}"[:2200]

    if mode == "direct":
        init_url = "https://open.tiktokapis.com/v2/post/publish/video/init/"
        init_body = {
            "post_info": {
                "title": caption,
                "privacy_level": cfg["tiktok"].get("default_privacy", "SELF_ONLY"),
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": size,
                "chunk_size": size,
                "total_chunk_count": 1,
            },
        }
    else:
        # Inbox/Drafts mode works immediately in TikTok Sandbox without public audit!
        init_url = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
        init_body = {
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": size,
                "chunk_size": size,
                "total_chunk_count": 1,
            }
        }

    # Try current access_token first; only refresh on HTTP 401 so we don't needlessly rotate refresh_token mid-batch
    init_res = None
    for attempt in range(2):
        req = urllib.request.Request(
            init_url,
            data=json.dumps(init_body).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                init_res = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code == 401 and attempt == 0:
                tk = refresh_tiktok_token_if_needed(tk, creds_path)
                token = tk.get("access_token", "")
                continue
            raise
    upload_url = init_res["data"]["upload_url"]
    with open(video_path, "rb") as vf:
        vid_bytes = vf.read()
    up_req = urllib.request.Request(
        upload_url,
        data=vid_bytes,
        headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
            "Content-Range": f"bytes 0-{size - 1}/{size}",
        },
        method="PUT",
    )
    with urllib.request.urlopen(up_req, timeout=300) as up_resp:
        print(f"[TikTok] Upload complete ({mode} mode)! Status={up_resp.status}, publish_id={init_res['data'].get('publish_id')}")
    return init_res["data"].get("publish_id")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auth-youtube", action="store_true")
    ap.add_argument("--auth-tiktok", action="store_true")
    ap.add_argument("--only-youtube", action="store_true")
    ap.add_argument("--only-tiktok", action="store_true")
    ap.add_argument("--tiktok-mode", choices=["inbox", "direct"], default=None)
    ap.add_argument("--publish-at", default=None, help="ISO-8601 timestamp for YouTube scheduled publish (e.g. 2026-12-26T17:00:00+08:00)")
    ap.add_argument("--video")
    ap.add_argument("--title", default="Fakta Unik Sejarah Indonesia #Shorts")
    ap.add_argument("--description", default="Fakta unik sejarah Indonesia yang jarang diajarin di sekolah! #sejarahindonesia #funfactsejarah #faktaunik")
    args = ap.parse_args()
    cfg = load_cfg()

    if args.auth_youtube:
        auth_youtube(cfg)
        return
    if args.auth_tiktok:
        auth_tiktok(cfg)
        return
    if not args.video:
        ap.print_help()
        sys.exit(1)

    if not args.only_tiktok:
        upload_youtube(args.video, args.title, args.description, cfg, publish_at=args.publish_at)
    if not args.only_youtube:
        upload_tiktok(args.video, args.title, cfg, mode_override=args.tiktok_mode)


if __name__ == "__main__":
    main()

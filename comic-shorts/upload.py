"""유튜브 업로드.

  python upload.py --auth                      # 최초 1회: 내 컴퓨터에서 로그인 → token.json 생성
  python upload.py out/20261216-…              # 해당 영상을 비공개로 업로드(검토용)
  python upload.py out/20261216-… --at "2026-12-17 19:00"   # 그 시각(한국시간)에 공개 예약
  python upload.py --pending                   # 아직 안 올린 영상을 모두 비공개로 업로드

검토 방법: 비공개로 올라간 영상을 YouTube Studio 앱에서 보고, 괜찮으면 '예약'을 누르세요.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN = ROOT / "token.json"
KST = ZoneInfo("Asia/Seoul")


def credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    raw = os.environ.get("YT_TOKEN_JSON") or (TOKEN.read_text() if TOKEN.exists() else None)
    if not raw:
        sys.exit("로그인 정보가 없습니다. 먼저 내 컴퓨터에서 python upload.py --auth 를 실행하세요.")
    creds = Credentials.from_authorized_user_info(json.loads(raw), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
    return creds


def auth() -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow

    secrets = sorted(ROOT.glob("client_secret*.json"))
    if not secrets:
        sys.exit("client_secret….json 파일을 comic-shorts 폴더에 넣으세요 (README 2단계).")
    creds = InstalledAppFlow.from_client_secrets_file(str(secrets[0]), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json())
    print(f"저장됨: {TOKEN}\nGitHub 자동화를 쓰려면 이 파일 내용 전체를 YT_TOKEN_JSON 시크릿에 넣으세요.")


def upload(folder: Path, publish_at: str | None) -> str:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["upload"]
    meta_path = folder / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("mock"):
        sys.exit(f"{folder.name} 은 --mock 테스트 영상이라 올리지 않습니다.")
    if meta.get("video_id"):
        print(f"이미 업로드됨: https://youtu.be/{meta['video_id']}")
        return meta["video_id"]

    status = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": cfg["made_for_kids"],
        "containsSyntheticMedia": cfg["synthetic_media"],
    }
    if publish_at:
        when = dt.datetime.strptime(publish_at, "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        status["publishAt"] = when.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta.get("tags", []),
            "categoryId": cfg["category_id"],
        },
        "status": status,
    }
    yt = build("youtube", "v3", credentials=credentials())
    req = yt.videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(folder / "video.mp4"), chunksize=-1, resumable=True),
    )
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    meta.update(video_id=vid, status="scheduled" if publish_at else "uploaded_private",
                publish_at=publish_at)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✔ {meta['title']} → https://youtu.be/{vid}" + (f" (공개 예약 {publish_at} KST)" if publish_at else " (비공개)"))
    return vid


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="*", type=Path)
    ap.add_argument("--auth", action="store_true")
    ap.add_argument("--pending", action="store_true", help="out/ 안의 미업로드 영상 전부")
    ap.add_argument("--at", help='공개 예약 시각, 한국시간 "YYYY-MM-DD HH:MM"')
    a = ap.parse_args()
    if a.auth:
        return auth()
    folders = list(a.folders)
    if a.pending:
        for m in sorted((ROOT / "out").glob("*/meta.json")):
            meta = json.loads(m.read_text(encoding="utf-8"))
            if not meta.get("video_id") and not meta.get("mock") and (m.parent / "video.mp4").exists():
                folders.append(m.parent)
    if not folders:
        sys.exit("올릴 영상이 없습니다.")
    for f in folders:
        upload(f, a.at)


if __name__ == "__main__":
    main()

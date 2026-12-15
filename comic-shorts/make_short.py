"""코믹 쇼츠 자동 생성기.

순서: (1) Gemini가 대본·제목 작성 → (2) Veo가 장면별 8초 영상 생성
      → (3) ffmpeg로 이어 붙여 out/<날짜-번호>/video.mp4 + meta.json 저장.

사용법:
  python make_short.py                 # config.yaml 기준으로 생성
  python make_short.py --count 1       # 1편만
  python make_short.py --mock          # API 없이 가짜 영상으로 흐름만 시험
  python make_short.py --list-models   # 쓸 수 있는 모델 이름 확인
  python make_short.py --make-characters  # 캐릭터 참조 이미지 생성(최초 1회)

무료(직접 영상 넣기) 방식:
  python make_short.py --plan --count 2   # 대본 + 영상 사이트에 붙여 넣을 프롬프트만 생성
     → out/<id>/prompts.txt 를 열어 프롬프트로 영상을 만들고
       out/<id>/clips/ 에 장면 순서대로(1.mp4, 2.mp4 …) 넣기
  python make_short.py --assemble         # 영상이 다 들어온 폴더를 자동으로 편집
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
CHAR_DIR = ROOT / "characters"


def load_config() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def load_characters() -> tuple[list[dict], list[str]]:
    data = yaml.safe_load((CHAR_DIR / "characters.yaml").read_text(encoding="utf-8"))
    return data["characters"], data.get("settings", [])


def client():
    from google import genai

    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        sys.exit("GEMINI_API_KEY 환경변수가 없습니다. README의 1단계를 보세요.")
    return genai.Client(api_key=key)


def recent_titles(limit: int = 30) -> list[str]:
    titles = []
    for meta in sorted(OUT.glob("*/meta.json"))[-limit:]:
        titles.append(json.loads(meta.read_text(encoding="utf-8"))["title"])
    return titles


# ---------------------------------------------------------------- 1. 대본
SCRIPT_PROMPT = """You write viral comedy YouTube Shorts starring the SAME recurring
cat characters every episode. Photorealistic AI video, cats standing upright in
cute knitted outfits, one cat sings dramatically and the joke lands at the end.

Characters (describe them EXACTLY like this in every scene prompt):
{characters}

Setting for this episode: {setting}
Avoid repeating these past episodes: {past}

Write ONE episode with exactly {scenes} scenes of {seconds} seconds each.
Each scene prompt is for a text-to-video model with audio: describe camera,
action, facial expressions, and put any sung/spoken line in quotes with the
language noted. Keep lyrics short and funny. Last scene = punchline/twist.
No real brands, celebrities, or copyrighted songs - only original lyrics.

Return JSON:
{{
  "title": "short catchy title in {lang} (max 60 chars, 1 emoji ok)",
  "subtitle": "same title in {lang2} or empty",
  "description": "2-3 lines in {lang}, then hashtags incl. #shorts",
  "tags": ["8-12 tags"],
  "scenes": [{{"prompt": "...", "caption": "on-screen caption in {lang}, max 20 chars, or empty"}}]
}}"""


def write_script(c, cfg: dict, chars: list[dict], settings: list[str]) -> dict:
    from google.genai import types

    char_text = "\n".join(f"- {x['name']}: {x['look']}. Personality: {x['personality']}" for x in chars)
    prompt = SCRIPT_PROMPT.format(
        characters=char_text,
        setting=random.choice(settings) if settings else "a cozy kitchen",
        past="; ".join(recent_titles()) or "none",
        scenes=cfg["video"]["scenes"],
        seconds=cfg["video"]["seconds_per_scene"],
        lang=cfg["channel"]["language"],
        lang2=cfg["channel"].get("extra_language") or "none",
    )
    resp = c.models.generate_content(
        model=cfg["models"]["text"],
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=1.0),
    )
    script = json.loads(resp.text)
    if len(script.get("scenes", [])) != cfg["video"]["scenes"]:
        raise ValueError(f"장면 수가 맞지 않습니다: {len(script.get('scenes', []))}")
    return script


# ---------------------------------------------------------------- 2. 영상
def reference_images(chars: list[dict]):
    from google.genai import types

    refs = []
    for ch in chars[:3]:  # Veo는 참조 이미지 최대 3장
        p = CHAR_DIR / ch.get("image", "")
        if ch.get("image") and p.exists():
            refs.append(
                types.VideoGenerationReferenceImage(
                    image=types.Image.from_file(location=str(p)), reference_type="ASSET"
                )
            )
    return refs


def generate_clip(c, cfg: dict, prompt: str, refs, dest: Path) -> None:
    from google.genai import types

    v = cfg["video"]
    conf = dict(
        aspect_ratio=v["aspect_ratio"],
        resolution=v["resolution"],
        duration_seconds=v["seconds_per_scene"],
        generate_audio=v["generate_audio"],
        number_of_videos=1,
        negative_prompt="text, watermark, logo, subtitles, distorted paws, extra limbs",
    )
    if refs:
        conf["reference_images"] = refs
    op = c.models.generate_videos(
        model=cfg["models"]["video"], prompt=prompt, config=types.GenerateVideosConfig(**conf)
    )
    while not op.done:
        time.sleep(10)
        op = c.operations.get(op)
    if op.error or not op.response or not op.response.generated_videos:
        raise RuntimeError(f"영상 생성 실패: {op.error or '결과 없음(안전 필터에 걸렸을 수 있음)'}")
    video = op.response.generated_videos[0].video
    c.files.download(file=video)
    video.save(str(dest))


def mock_clip(dest: Path, seconds: int, n: int) -> None:
    colors = ["0xF4A261", "0x2A9D8F", "0xE76F51"]
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", f"color=c={colors[n % 3]}:s=720x1280:d={seconds}:r=24",
         "-f", "lavfi", "-i", f"sine=frequency={440 + 110 * n}:duration={seconds}",
         "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dest)],
        check=True,
    )


# ---------------------------------------------------------------- 3. 합치기
def _font() -> str | None:
    for f in [ROOT / "characters" / "font.ttf",
              Path("/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")]:
        if f.exists():
            return str(f)
    return None


def assemble(clips: list[Path], captions: list[str], dest: Path) -> None:
    """장면을 이어 붙이고 장면별 자막을 화면 위쪽에 얹습니다(쇼츠 UI에 가리지 않게)."""
    font = _font()
    inputs, filters, labels = [], [], []
    for i, clip in enumerate(clips):
        inputs += ["-i", str(clip)]
        f = f"[{i}:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=24"
        cap = (captions[i] or "").replace("\\", "").replace("'", "’").replace(":", "\\:").replace("%", "\\%")
        if cap and font:
            f += (f",drawtext=fontfile='{font}':text='{cap}':fontsize=54:fontcolor=white"
                  ":borderw=6:bordercolor=black:x=(w-text_w)/2:y=h*0.13")
        filters.append(f + f"[v{i}]")
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    filters.append("".join(labels) + f"concat=n={len(clips)}:v=1:a=1[v][a]")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dest)],
        check=True,
    )


def has_audio(p: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                        "stream=index", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def ensure_audio(p: Path) -> None:
    if has_audio(p):
        return
    tmp = p.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "copy", "-c:a", "aac", str(tmp)],
                   check=True)
    tmp.replace(p)


# ---------------------------------------------------------------- 실행
def make_one(cfg: dict, mock: bool) -> Path:
    chars, settings = load_characters()
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = OUT / f"{stamp}-{random.randint(100, 999)}"
    (folder / "clips").mkdir(parents=True)

    if mock:
        script = {"title": "[테스트] 뭉치의 새벽 트로트 🎤", "subtitle": "Test episode",
                  "description": "파이프라인 테스트용 영상\n#shorts #고양이",
                  "tags": ["test"], "scenes": [{"prompt": "mock", "caption": f"장면 {i + 1}"}
                                                for i in range(cfg["video"]["scenes"])]}
    else:
        c = client()
        script = write_script(c, cfg, chars, settings)
        refs = reference_images(chars)
    (folder / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"▶ {script['title']}  ({folder.name})")

    clips = []
    for i, sc in enumerate(script["scenes"]):
        dest = folder / "clips" / f"scene{i + 1}.mp4"
        print(f"  장면 {i + 1}/{len(script['scenes'])} 생성 중…")
        if mock:
            mock_clip(dest, cfg["video"]["seconds_per_scene"], i)
        else:
            generate_clip(c, cfg, sc["prompt"], refs, dest)
        ensure_audio(dest)
        clips.append(dest)

    assemble(clips, [s.get("caption", "") for s in script["scenes"]], folder / "video.mp4")
    write_meta(folder, script, mock)
    print(f"  ✔ {folder / 'video.mp4'}")
    return folder


def write_meta(folder: Path, script: dict, mock: bool = False) -> None:
    title = script["title"] + (f" | {script['subtitle']}" if script.get("subtitle") else "")
    meta = {
        "title": title[:100],
        "description": script["description"],
        "tags": script.get("tags", [])[:15],
        "status": "pending_review",  # 검토 후 upload.py 로 올림
        "mock": mock,
    }
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- 무료: 직접 영상 넣기
VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v"}


def plan_one(cfg: dict) -> Path:
    """대본과 붙여 넣을 프롬프트만 만든다 (Gemini 무료 등급으로 충분)."""
    chars, settings = load_characters()
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = OUT / f"{stamp}-{random.randint(100, 999)}"
    (folder / "clips").mkdir(parents=True)
    script = write_script(client(), cfg, chars, settings)
    (folder / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        f"에피소드: {script['title']}",
        "",
        "아래 장면 프롬프트를 영상 사이트에 하나씩 붙여 넣어 만드세요.",
        f"설정: 세로 9:16, 장면당 {cfg['video']['seconds_per_scene']}초 안팎, 소리 생성이 있으면 켜기",
        f"완성된 영상은 이 폴더의 clips/ 에 1.mp4, 2.mp4 … 순서로 넣으세요.",
        "캐릭터 사진(characters/*.png)이 있으면 '이미지로 영상 만들기'에 함께 넣으면 얼굴이 일정해집니다.",
        "",
    ]
    for i, sc in enumerate(script["scenes"], 1):
        lines += [f"===== 장면 {i}  (자막: {sc.get('caption') or '없음'}) =====",
                  "Vertical 9:16 video. " + sc["prompt"], ""]
    (folder / "prompts.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"▶ {script['title']}\n  프롬프트: {folder / 'prompts.txt'}")
    return folder


def assemble_folder(folder: Path) -> bool:
    script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
    need = len(script["scenes"])
    clips = sorted((p for p in (folder / "clips").iterdir() if p.suffix.lower() in VIDEO_EXT),
                   key=lambda p: (len(p.stem), p.stem))
    if len(clips) < need:
        print(f"  … {folder.name}: 영상 {len(clips)}/{need}개 — 아직 기다리는 중")
        return False
    fixed = []
    for i, clip in enumerate(clips[:need], 1):  # 오디오 없는 영상은 무음 트랙 추가
        dest = folder / "clips" / f"_norm{i}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-c", "copy", str(dest)], check=True)
        ensure_audio(dest)
        fixed.append(dest)
    assemble(fixed, [s.get("caption", "") for s in script["scenes"]], folder / "video.mp4")
    for f in fixed:
        f.unlink()
    write_meta(folder, script)
    print(f"  ✔ {folder / 'video.mp4'}")
    return True


def make_characters(cfg: dict) -> None:
    from google.genai import types

    c = client()
    chars, _ = load_characters()
    for ch in chars:
        dest = CHAR_DIR / ch["image"]
        if dest.exists():
            print(f"이미 있음: {dest.name}")
            continue
        resp = c.models.generate_content(
            model=cfg["models"]["image"],
            contents=f"Photorealistic full-body character reference photo, plain light grey studio "
                     f"background, front view, soft light: {ch['look']}. No text.",
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
        for part in resp.candidates[0].content.parts:
            if part.inline_data:
                dest.write_bytes(part.inline_data.data)
                print(f"저장: {dest}")
                break


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--make-characters", action="store_true")
    ap.add_argument("--plan", action="store_true", help="대본·프롬프트만 생성 (무료 방식)")
    ap.add_argument("--assemble", nargs="*", type=Path, help="clips/ 영상을 편집 (폴더 생략 시 전부)")
    a = ap.parse_args()
    cfg = load_config()

    if a.assemble is not None:
        folders = a.assemble or [p.parent for p in sorted(OUT.glob("*/prompts.txt"))
                                 if not (p.parent / "video.mp4").exists()]
        if not folders:
            print("편집할 폴더가 없습니다.")
        for f in folders:
            assemble_folder(f)
        return
    if a.plan:
        for _ in range(a.count or cfg["channel"]["shorts_per_run"]):
            plan_one(cfg)
        return

    if a.list_models:
        for m in client().models.list():
            if any(k in m.name for k in ("veo", "gemini", "imagen")):
                print(m.name)
        return
    if a.make_characters:
        make_characters(cfg)
        return

    n = a.count or cfg["channel"]["shorts_per_run"]
    failed = 0
    for _ in range(n):
        try:
            make_one(cfg, a.mock)
        except Exception as e:  # 한 편 실패해도 나머지는 계속
            failed += 1
            print(f"  ✖ 실패: {e}", file=sys.stderr)
    if failed == n:
        sys.exit(1)


if __name__ == "__main__":
    main()

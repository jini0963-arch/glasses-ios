"""Kaggle 노트북(comic_shorts_kaggle.ipynb)을 만드는 스크립트.  python kaggle/build_notebook.py"""
import json
from pathlib import Path

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": s.strip("\n")})


md("""
# 🐾 동물 직업 체험 쇼츠 자동 제작 (무료)
대본(Gemini 무료) → 영상(Wan 2.2, 오픈소스·상업적 이용 가능) → 음악 합치기·자막 → 유튜브 **비공개** 업로드

**매번 실행 전 확인 (오른쪽 ⚙️ Settings 또는 하단 메뉴)**
1. Accelerator: **GPU T4 x2**
2. Internet: **On**
3. Add-ons → Secrets: `GEMINI_API_KEY`, `YT_CLIENT_SECRET`, `YT_TOKEN_JSON` 스위치 켜기
4. 음악: 상단 **+ Add Input** 으로 내 음악 데이터셋 추가 (mp3/wav/m4a)

그다음 **Run All** 을 누르세요. 한 편에 30분~1시간 걸립니다.
""")

code("""
# ===== 설정 (여기만 바꾸면 됩니다) =====
EPISODES = 1          # 이번 실행에서 만들 영상 수
SCENES = 3            # 장면 수 (장면당 약 4초)
QUALITY = "fast"      # "fast" = 480x832(빠름), "hd" = 704x1280(아주 느림)
UPLOAD = True         # False면 업로드하지 않고 Output 탭에만 저장
MOCK = False          # True면 GPU 없이 가짜 영상으로 흐름만 시험

# 채널 주제: 동물 직업 체험. 매 편마다 동물 1마리 + 직업 1개를 무작위로 골라 만듭니다.
# 목록에 마음대로 추가·삭제하세요. (영어로 쓰면 영상 품질이 더 좋습니다)
ANIMALS = [
    "a chubby orange tabby cat", "a fluffy grey British Shorthair cat", "a tiny calico kitten",
    "a golden retriever puppy", "a corgi", "a shiba inu", "a pug",
    "a baby penguin", "a red panda", "a capybara", "a hamster", "a baby otter", "a sloth",
    "a raccoon", "a baby goat", "a hedgehog", "a fluffy white rabbit",
]
JOBS = [
    "barista in a cozy cafe", "sushi chef", "hair stylist in a salon", "convenience store clerk",
    "delivery driver", "dentist", "airline pilot in a cockpit", "flight attendant",
    "fitness trainer at a gym", "bank teller", "pizza chef", "librarian", "car mechanic",
    "news anchor in a TV studio", "firefighter", "street food vendor", "nail artist",
    "piano teacher", "security guard", "elevator operator in a fancy hotel",
]
LANGUAGE = "ko"       # 제목·자막 언어
""")

code("""
# ===== 1. 설치 (2~3분) =====
import subprocess, sys, os
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.35", "transformers",
                "accelerate", "ftfy", "google-genai", "google-api-python-client", "google-auth-oauthlib"], check=True)
os.makedirs("/kaggle/working/fonts", exist_ok=True)
FONT = "/kaggle/working/fonts/NotoSansKR.ttf"
if not os.path.exists(FONT) or os.path.getsize(FONT) < 100_000:
    subprocess.run(["wget", "-q", "-O", FONT,
                    "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf"])
if os.path.exists(FONT) and os.path.getsize(FONT) < 100_000:
    os.remove(FONT)
print("설치 완료", "(자막 글꼴 ✅)" if os.path.exists(FONT) else "(⚠️ 글꼴 다운로드 실패: 자막 없이 진행)")
""")

code("""
# ===== 2. 비밀값 불러오기 =====
def secret(name):
    try:
        from kaggle_secrets import UserSecretsClient
        return UserSecretsClient().get_secret(name)
    except Exception:
        return os.environ.get(name)

GEMINI_API_KEY = secret("GEMINI_API_KEY")
YT_CLIENT_SECRET = secret("YT_CLIENT_SECRET")
YT_TOKEN_JSON = secret("YT_TOKEN_JSON")
print("Gemini 키:", "✅" if GEMINI_API_KEY else "❌ 없음 (Secrets에 GEMINI_API_KEY 추가)")
print("유튜브 앱 정보:", "✅" if YT_CLIENT_SECRET else "❌ 없음 (Secrets에 YT_CLIENT_SECRET 추가)")
print("유튜브 로그인:", "✅" if YT_TOKEN_JSON else "❌ 없음 → 다음 칸(3번)에서 처음 한 번 연결")
""")

code("""
# ===== 3. 유튜브 연결 (처음 한 번만, 휴대폰으로 가능) =====
# YT_TOKEN_JSON 이 이미 있으면 자동으로 건너뜁니다.
import json, urllib.parse
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
if UPLOAD and not MOCK and not YT_TOKEN_JSON:
    if not YT_CLIENT_SECRET:
        raise SystemExit("먼저 Secrets에 YT_CLIENT_SECRET(구글 클라우드에서 받은 JSON 내용)을 넣으세요.")
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(json.loads(YT_CLIENT_SECRET), SCOPES, redirect_uri="http://localhost:8080/")
    url, _ = flow.authorization_url(access_type="offline", prompt="consent")
    print("① 아래 링크를 열고, '새 채널'을 선택해 허용하세요:\\n", url)
    print("② 마지막에 '사이트에 연결할 수 없음' 화면이 나오면 정상입니다. 그 화면의 주소창 주소 전체를 복사하세요.")
    pasted = input("③ 복사한 주소를 여기에 붙여 넣고 Enter: ").strip()
    code_ = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query).get("code", [pasted])[0]
    flow.fetch_token(code=code_)
    YT_TOKEN_JSON = flow.credentials.to_json()
    print("\\n✅ 연결 완료! 아래 한 줄 전체를 복사해서 Secrets에 YT_TOKEN_JSON 이름으로 저장하세요"
          " (다음부터는 이 칸이 자동으로 건너뛰어집니다):\\n")
    print(YT_TOKEN_JSON)
else:
    print("건너뜀")
""")

code(r'''
# ===== 4. 대본 쓰기 (Gemini 무료) =====
import random, re, glob, datetime as dt
from pathlib import Path

OUT = Path("/kaggle/working/out")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = """You write viral comedy YouTube Shorts for a channel called "Animal Job Experience":
in every episode an animal tries to do a human job and fails in a cute, funny way.
Photorealistic video. The animal stands upright like a person and wears a tiny, well-fitted
work uniform for the job. The video has NO dialogue audio - only background music - so every
joke must be VISUAL: the animal's natural instincts clash with the job (a cat knocks things off
the counter, a dog gets distracted by a ball, a sloth is far too slow, a hamster stuffs its cheeks),
exaggerated expressions, deadpan reactions, and an unexpected twist in the last scene.

Today's episode: {animal} working as a {job}.
Do not repeat these past episodes: {past}

Write ONE episode with exactly {n} scenes of about 4 seconds each.
First write a fixed "character" description (60 words max): species, fur colour, eyes, the exact
uniform. Then each scene "prompt" MUST start with that character description word for word,
then describe ONE continuous shot (60-90 words total): the single main action, facial expression,
camera (e.g. medium shot, slow push-in), setting, lighting, and end with
"photorealistic, cinematic, shallow depth of field, 4k". Keep actions simple and physical.
No text, logos, brands, real people or celebrities. Other characters (customers etc.) are animals too.

Return JSON:
{{"character": "...",
  "title": "catchy title in {lang}, max 45 chars, 1 emoji ok",
  "subtitle": "same title in English",
  "description": "2 lines in {lang} then hashtags incl. #shorts #animals #funnyanimals",
  "tags": ["8-12 tags in {lang} and English"],
  "scenes": [{{"prompt": "...", "caption": "funny on-screen caption in {lang}, max 16 chars"}}]}}"""

def past_titles():
    return [json.loads(Path(p).read_text())["title"] for p in glob.glob(str(OUT / "*/meta.json"))][-30:]

def write_script():
    if MOCK:
        return {"title": "[테스트] 고양이 바리스타 첫 출근", "subtitle": "Test", "description": "test\n#shorts",
                "tags": ["test"], "scenes": [{"prompt": "test", "caption": f"장면 {i+1}"} for i in range(SCENES)]}
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=GEMINI_API_KEY)
    text = PROMPT.format(animal=random.choice(ANIMALS), job=random.choice(JOBS),
                         past="; ".join(past_titles()) or "none", n=SCENES, lang=LANGUAGE)
    last = None
    for model in ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"]:
        try:
            r = client.models.generate_content(model=model, contents=text,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=1.0))
            s = json.loads(r.text)
            if len(s["scenes"]) == SCENES:
                return s
        except Exception as e:
            last = e
    raise RuntimeError(f"대본 생성 실패: {last}")

print("준비 완료")
''')

code(r'''
# ===== 5. 영상 모델 불러오기 (처음 5~10분, 모델 다운로드) =====
if not MOCK:
    import torch
    from diffusers import WanPipeline, AutoencoderKLWan
    from diffusers.utils import export_to_video
    MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    DTYPE = torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
    vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanPipeline.from_pretrained(MODEL, vae=vae, torch_dtype=DTYPE)
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()
    print("모델 준비 완료:", torch.cuda.get_device_name(0), DTYPE)

W, H = (480, 832) if QUALITY == "fast" else (704, 1280)
FRAMES, FPS, STEPS = 97, 24, (30 if QUALITY == "fast" else 40)   # 97프레임 ≈ 4초
NEG = ("text, subtitles, watermark, logo, blurry, low quality, deformed, extra limbs, extra legs, "
       "fused paws, distorted face, static, still picture, worst quality, jpeg artifacts")

def make_clip(prompt, dest, i):
    if MOCK:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"testsrc2=s={W}x{H}:d=4:r={FPS}", "-pix_fmt", "yuv420p", str(dest)], check=True)
        return
    frames = pipe(prompt=prompt, negative_prompt=NEG, height=H, width=W, num_frames=FRAMES,
                  guidance_scale=5.0, num_inference_steps=STEPS).frames[0]
    if float(abs(frames).mean()) < 0.02:  # 전부 검은 화면 감지
        print("  ⚠️ 화면이 거의 검게 나왔습니다. QUALITY를 바꾸거나 다시 실행해 보세요.")
    export_to_video(frames, str(dest), fps=FPS)
''')

code(r'''
# ===== 6. 편집 (자막 + 음악) & 업로드 함수 =====
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")

def music_files():
    return sorted(p for p in glob.glob("/kaggle/input/**/*", recursive=True) if p.lower().endswith(AUDIO_EXT))

def esc(s):
    return (s or "").replace("\\", "").replace("'", "’").replace(":", "\\:").replace("%", "\\%")

def assemble(clips, captions, dest, music):
    ins, flt, lab = [], [], ""
    for i, c in enumerate(clips):
        ins += ["-i", str(c)]
        f = f"[{i}:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps={FPS}"
        if captions[i] and os.path.exists(FONT):
            f += (f",drawtext=fontfile='{FONT}':text='{esc(captions[i])}':fontsize=58:fontcolor=white"
                  ":borderw=7:bordercolor=black:x=(w-text_w)/2:y=h*0.13")
        flt.append(f + f"[v{i}]")
        lab += f"[v{i}]"
    flt.append(f"{lab}concat=n={len(clips)}:v=1:a=0[v]")
    total = len(clips) * FRAMES / FPS
    if music:
        ins += ["-i", music]
        m = len(clips)
        flt.append(f"[{m}:a]atrim=0:{total},asetpts=N/SR/TB,afade=t=in:d=0.3,"
                   f"afade=t=out:st={max(0, total - 1.2)}:d=1.2,volume=0.9[a]")
        amap = ["-map", "[a]"]
    else:
        ins += ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=stereo"]
        amap = ["-map", f"{len(clips)}:a"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(flt), "-map", "[v]", *amap,
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(dest)], check=True)

def upload(folder, meta):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials.from_authorized_user_info(json.loads(YT_TOKEN_JSON), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds)
    body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"],
                        "categoryId": "23"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(folder / "video.mp4"), resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]

print("음악 파일:", len(music_files()), "개", music_files()[:5])
''')

code(r'''
# ===== 7. 실행! =====
musics = music_files()
if not musics:
    print("⚠️ 음악 파일이 없습니다. 소리 없는 영상이 만들어집니다 (+ Add Input 으로 음악 데이터셋 추가).")
for ep in range(EPISODES):
    folder = OUT / (dt.datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{random.randint(100, 999)}")
    folder.mkdir(parents=True)
    s = write_script()
    (folder / "script.json").write_text(json.dumps(s, ensure_ascii=False, indent=2))
    print(f"\n▶ [{ep + 1}/{EPISODES}] {s['title']}")
    clips = []
    for i, sc in enumerate(s["scenes"]):
        t0 = dt.datetime.now()
        dest = folder / f"scene{i + 1}.mp4"
        make_clip(sc["prompt"], dest, i)
        clips.append(dest)
        print(f"  장면 {i + 1}/{len(s['scenes'])} 완료 ({(dt.datetime.now() - t0).seconds // 60}분)")
    music = random.choice(musics) if musics else None
    assemble(clips, [sc.get("caption", "") for sc in s["scenes"]], folder / "video.mp4", music)
    title = (s["title"] + (" | " + s["subtitle"] if s.get("subtitle") else ""))[:100]
    meta = {"title": title, "description": s["description"], "tags": s.get("tags", [])[:15],
            "music": os.path.basename(music) if music else None}
    if UPLOAD and not MOCK and YT_TOKEN_JSON:
        meta["video_id"] = upload(folder, meta)
        print(f"  ✅ 비공개 업로드: https://youtu.be/{meta['video_id']}  → YouTube Studio 앱에서 검토 후 예약하세요")
    else:
        print(f"  ✅ 저장: {folder / 'video.mp4'} (Output 탭에서 내려받기)")
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
print("\n끝!")
''')

nb = {
    "cells": cells,
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                 "language_info": {"name": "python"}},
    "nbformat": 4, "nbformat_minor": 5,
}
out = Path(__file__).resolve().parent / "comic_shorts_kaggle.ipynb"
out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print(out)

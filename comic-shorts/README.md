# 코믹 고양이 쇼츠 자동화

이 폴더는 AI로 실사풍 코믹 고양이 쇼츠를 매일 만들어, 새 유튜브 채널에 **비공개로 올려 두는** 자동화입니다. 비공개로 올라간 영상은 사람이 보고 골라서 공개를 예약합니다.

```
Gemini(대본·제목) → Veo(장면별 8초 영상+노래) → ffmpeg(이어 붙이기·자막)
   → 유튜브 비공개 업로드 → [사람] YouTube Studio 앱에서 보고 '예약'
```

| 파일 | 역할 |
|---|---|
| `config.yaml` | 영상 수, 길이, 모델 이름, 업로드 설정 |
| `characters/characters.yaml` | 채널 고정 캐릭터(뭉치, 콩이)와 배경 목록 |
| `make_short.py` | 영상 생성. 결과는 `out/<날짜>/video.mp4`에 저장 |
| `upload.py` | 유튜브 업로드와 공개 예약 |
| `.github/workflows/daily.yml` | 매일 오전 10:17(한국시간)에 자동 실행 |

## 두 가지 방식

| | 무료 방식 (직접 영상 넣기) | 유료 방식 (Veo 완전 자동) |
|---|---|---|
| 대본·프롬프트 | Gemini 무료 등급 | Gemini |
| 영상 만들기 | **직접** 영상 사이트나 Wan 2.2에서 만들어 `clips/`에 넣기 | Veo API가 자동으로 생성 |
| 편집·업로드 | 자동 | 자동 |
| 비용 | 0원 (Gemini 키는 결제 연결 없이 무료) | 한 편에 약 2~3달러 |

### 무료 방식 사용법
```bash
export GEMINI_API_KEY=키        # aistudio.google.com/apikey, 결제 연결 안 해도 됨
python make_short.py --plan --count 2
#   → out/<번호>/prompts.txt 를 열어 장면 프롬프트를 영상 사이트에 붙여 넣기
#   → 만든 영상을 out/<번호>/clips/ 에 1.mp4, 2.mp4 … 순서로 넣기
python make_short.py --assemble   # 영상이 다 모인 폴더만 편집 (가로 영상은 세로로 잘라 맞춤)
python upload.py --pending        # 유튜브에 비공개 업로드 → Studio 앱에서 검토 후 예약
```

> ⚠️ **수익화 주의**: Kling, Hailuo, Vidu, Dreamina 등은 **무료 요금제로 만든 영상의 상업적 이용(수익 창출)을 약관에서 금지**하고, 워터마크도 붙습니다(2026년 12월 조사 기준).
> 무료로 수익 채널을 하려면 상업적 이용이 허용되는 **오픈소스 Wan 2.2**(Apache 2.0)를 Kaggle 무료 GPU에서 돌리거나, 해당 사이트의 가장 싼 유료 요금제(월 7~10달러 수준)를 쓰세요. 약관은 자주 바뀌니 쓰기 전에 직접 확인하세요.

## 유료 방식 준비 (처음 한 번)

### 1. Gemini API 키 + 결제 (Veo 영상 생성)
1. https://aistudio.google.com/apikey 에서 키를 만듭니다.
2. **결제를 연결합니다.** Veo는 유료입니다. 가격은 수시로 바뀌니 https://ai.google.dev/pricing 에서 확인하세요. 기본 설정(16초, fast 모델)은 2025년 가격 기준으로 영상 한 편에 대략 2~3달러, 하루 2편이면 월 15만~25만 원 정도입니다.
3. 내 컴퓨터에서 다음을 실행합니다.
   ```bash
   pip install -r requirements.txt     # ffmpeg도 설치되어 있어야 합니다
   export GEMINI_API_KEY=발급받은키
   python make_short.py --list-models  # veo 모델 이름 확인. 다르면 config.yaml을 고치세요
   python make_short.py --make-characters   # 캐릭터 참조 이미지 생성. 마음에 들 때까지 지우고 다시 실행
   python make_short.py --count 1      # 1편 만들어 보기
   ```

### 2. 새 유튜브 채널과 업로드 권한 (두 방식 공통)
1. 새 채널은 직접 만들어야 합니다. youtube.com에서 프로필 → 설정 → **새 채널 만들기**(브랜드 계정)를 누르세요.
2. https://console.cloud.google.com 에서 새 프로젝트를 만들고 **YouTube Data API v3**를 사용 설정합니다.
3. **OAuth 동의 화면**은 외부로 만들고, 게시 상태를 반드시 **'프로덕션'**으로 바꿉니다. '테스트' 상태로 두면 로그인이 7일마다 끊깁니다.
4. 사용자 인증 정보 → OAuth 클라이언트 ID → **데스크톱 앱**을 만들고 JSON을 내려받아 이 폴더에 `client_secret.json`으로 넣습니다.
5. `python upload.py --auth`를 실행하고, 브라우저가 열리면 **새 채널**을 선택해 로그인합니다. 그러면 `token.json`이 생깁니다.
6. **API 감사 신청**: Google이 감사하기 전까지 API로 올린 영상은 비공개로 고정됩니다. https://support.google.com/youtube/contact/yt_api_form 에서 신청하세요. 승인이 나기 전에는 `out/`의 영상을 앱으로 직접 올리면 됩니다.

### 3. 매일 자동 실행 (GitHub Actions, 유료 방식 전용)
1. 이 폴더를 **새 비공개 GitHub 저장소**로 옮깁니다. 워크플로 파일이 저장소 최상위의 `.github/`에 있어야 실행됩니다.
2. 저장소 Settings → Secrets → Actions에 다음 두 개를 추가합니다.
   - `GEMINI_API_KEY`
   - `YT_TOKEN_JSON`: `token.json` 파일 내용 전체
3. Actions 탭에서 `daily-shorts` → Run workflow로 한 번 실행해 확인합니다.

## 매일 할 일 (5분)
1. YouTube Studio 앱 → 콘텐츠 → 비공개 영상을 봅니다.
2. 괜찮으면 제목을 조금 다듬고 **예약**을 누릅니다. 저녁 7~9시를 추천합니다.
3. 별로인 영상은 삭제합니다.

같은 일을 명령어로 하려면 다음과 같이 실행합니다.
`python upload.py out/20261216-xxxx --at "2026-12-17 19:00"`

## 수익화 기준과 주의할 점
- **수익 창출 조건(YPP)**: 구독자 1,000명과, 최근 90일 쇼츠 조회수 1,000만 회 또는 최근 1년 긴 영상 시청시간 4,000시간이 필요합니다.
- **'진정성 없는 콘텐츠' 정책**: 똑같은 틀로 찍어낸 AI 영상은 수익 창출이 거절되거나 중단됩니다. 그래서 다음을 지켜야 합니다.
  - 같은 캐릭터가 계속 나와서 이야기가 이어지게 합니다(뭉치와 콩이 세계관).
  - 매일 반드시 사람이 골라서 올립니다. 제목과 아이디어에 직접 손을 대면 더 좋습니다.
  - 가끔은 여러 편을 엮은 긴 영상이나 캐릭터 소개 영상처럼 형식을 바꿉니다.
- **AI 표시**: `containsSyntheticMedia: true`가 기본으로 켜져 있습니다. 실사풍 AI 영상은 이 표시가 의무입니다.
- **따라 하지 말 것**: 참고한 채널의 캐릭터, 옷, 채널명을 베끼거나 남의 노래를 쓰면 저작권 신고와 수익화 거절 사유가 됩니다. 대본 프롬프트는 창작 가사만 쓰도록 되어 있습니다.
- **같은 영상을 다른 곳에도**: TikTok, 인스타그램 릴스, 페이스북 릴스에 함께 올리면 수익원이 늘어납니다. 페이스북은 콘텐츠 수익화 프로그램이 있습니다.

## 시험 실행 (API 키 없이)
`python make_short.py --mock --count 1`을 실행하면 색 화면과 삐 소리로 된 가짜 영상을 만들어 전체 흐름을 확인합니다. 이 영상은 업로드되지 않습니다.

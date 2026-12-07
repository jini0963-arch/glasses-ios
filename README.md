# glasses-ios

AIBuds 계열 AI 스마트 안경용 아이폰 전용 앱 (개발 중).

## 현재 버전
- **V0 (0.1.0)**: 빌드·설치 경로 검증용 화면만 있음. 안경 기능 없음.

## 빌드 방식
- Mac 없이 GitHub Actions(macOS)에서 XcodeGen + xcodebuild로 서명 없는 IPA 생성
- Actions 탭 → 최신 실행 → Artifacts의 `GlassesApp-ipa` 다운로드
- Windows의 Sideloadly + 무료 Apple ID로 서명·설치 (7일마다 재설치 필요)

## 주의
- API 키, 개인정보, 기기 고유 식별자는 이 저장소에 올리지 않습니다.

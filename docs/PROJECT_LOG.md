# 프로젝트 기록 (glasses-ios)

> API 키, 비밀번호, Apple ID, 기기 고유번호(UDID)는 이 파일에 적지 않는다.

## 기기 정보
- 안경: AliExpress 구매 AI 스마트 안경 (MT5 계열 판매 페이지, 사양표 모델명 M98 표기) — 배송 대기 중
- 판매 페이지 기재 사양 (미검증): 메인 BT 칩 Bluetrum BT8961C5, 카메라 칩 Allwinner V821L2,
  카메라 3280x2464, BT 5.4, 듀얼밴드 Wi-Fi6로 사진/영상/녹음 전송
- 전용 앱: AIBuds (iOS App Store id6743778861, v1.4.4) — Google Play 버전은 찾지 못함
- 폰: iPhone (iOS 27.2.1)
- PC: Windows 노트북 (Mac 없음, 안드로이드 폰 없음)

## 개발 환경 (검증 완료)
- 소스: 이 저장소 (Swift / SwiftUI, XcodeGen `project.yml`)
- 빌드: GitHub Actions `macos-15` → 서명 없는 `GlassesApp.ipa` (Artifacts)
- 설치: Windows Sideloadly v0.80 + 무료 Apple ID (7일마다 재설치)
- 아이폰: 개발자 모드 ON, VPN 및 기기 관리에서 개발자 신뢰

## 버전 기록
| 버전 | 내용 | 소스 | 빌드 | 설치 | 실기기 동작 |
|---|---|---|---|---|---|
| V0 (0.1.0) | 빌드·설치 경로 검증 화면 | ✅ | ✅ | ✅ | ✅ (2026-12-08) |

## 분석 계획 (안드로이드 없이)
1. nRF Connect (iPhone)로 GATT 서비스/특성 확인
2. iOS Bluetooth 로깅 프로파일 + sysdiagnose로 AIBuds 통신 기록 수집 (로그 수집 당일에 프로파일 설치)
3. 안드로이드 APK 확보 시 정적 분석 (공식 경로에서만)

## 다음 목표
- 안경 도착 → 상자/설명서 확인 → AIBuds 정상 동작 확인 → nRF Connect GATT 구조 캡처

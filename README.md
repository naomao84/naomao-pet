# 🦄 naomao-pet ('뽕뽕이' & '트리') — Zero-Friction Ambient Desktop Minipet

> **일상 PC 활동이 방해 없이 펫의 세계를 키우는 오프라인 완결형 3D 앰비언트 데스크톱 동반자**

![Minipet Showcase](showcase_pet_with_outlook_hud.png)

---

## ✨ 핵심 아키텍처 (Phase 1 ~ 3)

### 1. 코어 루프 (`game_event_bus.py` · `workday_cairn.py` · `expedition_engine.py`)
- **단일 이벤트 버스(`GameEventBus`) & 무처벌 저장소(`pet_world_state.json`)**:
  - 키 입력/클릭 **정수 틱 수**(키로깅·문자 저장 없음)를 집중 에너지로 자동 변환 (`30pt = 돌탑 1돌`).
  - 앱 종료·방치 시 HP 감소나 페널티가 없으며, 4시간 이상 미접속 복귀 시 **복귀 선물(Return Gift)** 1회를 지급합니다.
- **출근~퇴근 돌탑(`workday_cairn.py`)**: 집중 에너지에 연동해 돌탑을 쌓고, 목표 완공 또는 수동 `✨ 하루 결산` 시 영구 히스토리(`cairn_history`)와 별조각 보상을 기록합니다.
- **하루 3회 탐험 파견(`expedition_engine.py`)**: 방사형 메뉴 1클릭으로 3개 탐험지(*안개 낀 탕비실*, *고대 도면 서고*, *칼퇴의 숲*) 중 선택 파견, 완료 시 1줄 탐험 로그와 전리품 수령.

### 2. 메타 루프 (`micro_event_director.py` · `diorama_controller.py` · `pet_interactive_ai.py`)
- **16종 돌발 마이크로 이벤트(`assets/data/micro_events.json`)**: 2~3시간 주기 비콘 알림(Focus/Zen 시 자동 보류), 10초 트레이드오프 선택 시 4축 성격·보상·전용 펫 리액션 반영.
- **4축 성격 분화**: `꼼꼼한 기록가(archivist)`, `몽상가(dreamer)`, `카페인 중독자(caffeine)`, `칼퇴 수호자(clockout_guardian)`. 지배 성격에 따라 대기 모션 템포·3D 소품·AI 시스템 프롬프트/폴백 대사·탐험 일지 문체가 전환됩니다.
- **상호작용형 3D 코너 디오라마(`diorama_manager.js` + `diorama_state.json`)**: 오프라인 Three.js 프로시저럴 8종 가구(구름 해먹, 미니 커피머신, 별 망원경, 푹신한 방석, 미니 화분, 야광 별 램프, 서재 책상, 낚시 연못) 해금·배치 및 펫의 직접 접근·상호작용 지원.

### 3. 무방해 업무 공존 UX & 적응형 FPS
- **업무 유틸리티 긍정 융합**: Outlook 회의 종료(`outlook.meeting_finished`)·회의 중 자동 Focus 전환(`auto_focus_during_meeting`), 3D 알람 확인(`alarm.acknowledged`), PC 정리(`cleaner.completed`) 시 긍정 보너스 지급 (Outlook 미설치 환경에서도 오프라인 폴백).
- **원클릭 유령 모드 (`Alt+Shift+H`)**: 즉시 반투명(`0.25`) + 완전 클릭 투과(`WS_EX_TRANSPARENT`) + GPU `0 FPS` 정지, 재입력 시 즉시 원복.
- **전체화면 자동 잠복 & Focus Mode 일원화**: 전체화면 앱/세션 잠금 시 자동 숨김·정지, Focus/Zen 시 방해 요소 100% 보류 및 조용한 휴식 모션 유지.
- **적응형 FPS 제어**: 활성 상호작용/이동/디오라마 중 `60 FPS`, 평상시 유휴 `18 FPS`, 유령·잠복·최소화 시 `0 FPS`.

---

## ⌨️ 단축키 안내

| 단축키 | 기능 설명 |
| :--- | :--- |
| **Alt + Shift + H** | 원클릭 유령 모드 토글 (`0.25` 반투명 + 클릭 투과 + `0 FPS`, `pet_config.json` 변경 가능) |
| **Ctrl + Shift + Z** | 집중(Zen) 모드 토글 |
| **Ctrl + Shift + W** | 클릭 관통 모드 토글 |
| **Ctrl + Shift + D** | 3D 코너 디오라마 공방 열기 |
| **Ctrl + Shift + E** | 돌발 마이크로 이벤트 즉시 테스트 카드 열기 |
| **Ctrl + R / Ctrl + I** | 데스크탑 힐링 쉼터 / 손님 도감 열기 |
| **Ctrl + G / Ctrl + M / Ctrl + 7** | AI 대화창 / Outlook 메일 허브 / 알람 관리자 |
| **Ctrl + 1~5 / 8~9** | 거미줄 · 빼꼼 · 화면 캡처 · 네온 낙서 · 슈퍼맨 · 마우스 회피 · 자유 산책 |
| **Ctrl + + / - / 0 / Q** | 크기 조절 및 안전 종료 |

---

## 🚀 실행 · 테스트 · 빌드

```cmd
:: 원클릭 실행 (가상환경 자동 구성)
run_ppong.bat

:: 단축 디버그 테스트 (PowerShell)
$env:MINIPET_FAST_EXPEDITION_SEC="5"; $env:MINIPET_FAST_MICRO_EVENT_SEC="10"; .venv\Scripts\python.exe main.py

:: 자동 검증 스위트 (순차 단독 실행)
.venv\Scripts\python.exe verify_v17_ambient_core.py
.venv\Scripts\python.exe verify_v17_ambient_companion.py
.venv\Scripts\python.exe verify_v18_meta_diorama.py
.venv\Scripts\python.exe verify_v19_ux_and_perf.py

:: 단일 EXE 패키징 (_legacy_archive 제외)
build_exe.bat
```

---
trigger: always_on
---

# Gemini / Antigravity 역할 분담

- **사전 공지 필수:** 분석·설계·코드 작업을 시작하기 전에 `graphify` 직접 처리인지 `gemini-cli` MCP 위임인지 사용자에게 한 줄로 먼저 알린 뒤 진행한다. (예: `[진행 방식: graphify 직접 처리]` 또는 `[진행 방식: gemini-cli MCP 위임]`)
- **직접 처리 (Antigravity + `graphify`):** 파일 1~2개 확인, 단일 심볼 조회, 코드 수정·빌드·`verify_*.py` 실행은 Antigravity가 직접 수행한다. (MCP 1회 고정비 ~12K 회피)
- **MCP 위임 (`gemini-cli` `ask-gemini`):** 파일 3개 이상 통합 설계·계획 수립, 구조 리뷰, 긴 검증 로그 해석은 관련 파일과 질문을 한 번에 묶어 `ask-gemini`에 맡긴다.
- 큰 파일(`main.py`, `index.html` 등)은 전체 첨부 대신 `@경로:시작-끝` 줄 범위 문법을 우선 사용한다.
- **모델 고정:** `ask-gemini` 호출 시 Gemini 모델은 항상 `gemini-4-carbon-medium` (Carbon Normal)으로 고정한다.
- **에이전트 프롬프트 자동 적용:** `ask-gemini` 호출 시 `C:\Users\naoma\.gemini\config\gemini_ask_agent_prompt.md`의 멀티 에이전트·직접 웹 검색·5단 PASS 검수 프롬프트가 자동으로 주입된다.
- **장시간 분석 무제한 대기:** `ask-gemini` 응답이 `[PENDING_JOB:<id>]`로 시작하면 3분 RPC 제한을 넘기기 위한 분할 대기 상태이므로, 완료 결과가 나올 때까지 즉시 `prompt="__WAIT__:<id>"`로 이어서 호출한다.
- Gemini에게는 읽기 전용 분석만 요청한다. 파일 수정·삭제·실행 지시는 하지 않는다. `sandbox-test` 툴은 쓰지 않는다.
- Gemini 응답은 제안으로만 취급한다. 코드 반영 전에 실제 소스를 읽어 사실 여부를 확인한다.
- `gemini-cli` MCP가 연결되지 않았거나 응답이 없으면 사용자에게 알리고, 임의로 분석을 대신하지 않고 진행 방식을 묻는다.
- 코드와 설계 내용이 Google 서버로 전송되므로 비밀키·개인정보 파일(`pet_config.json`의 키 등)은 `@`로 첨부하지 않는다.

---
trigger: always_on
description: Every response must end with an estimated token usage summary for the current task.
---

모든 작업 응답의 맨 마지막 줄에 아래 형식의 토큰 소모 추정 리포트를 반드시 추가하라. 부가 설명은 쓰지 말고 한 줄 요약만 출력하라.

- 계산 기준: 영문/기호 약 4자당 1토큰, 한글 약 1.5~2자당 1토큰, 읽거나 수정한 코드 100줄당 약 600토큰으로 합산 추정.
- 출력 형식:
  `📊 [Token Est.] 입력(탐색·컨텍스트): ~{N} tok | 출력(응답·코드): ~{M} tok | 합계: ~{N+M} tok`

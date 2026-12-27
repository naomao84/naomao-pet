# Post-work EXE build

앱 코드나 에셋(`*.py`, `*.js`, `*.html`, `*.qss`, `assets/*`, `Minipet.spec`) 수정 및 검증이 끝나면 최종 보고 전에 단일 EXE 빌드를 반드시 실행한다.

## 실행 절차
1. 실행 중인 프로세스 잠금 해제: `Stop-Process -Name Minipet -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1`
2. 비대화형 빌드 실행: `.venv\Scripts\python.exe -m PyInstaller Minipet.spec --noconfirm --clean`
   - (`build_exe.bat`과 동일한 `datas`·`_legacy_archive` 제외 설정을 사용하며 `pause` 대기를 피한다.)
3. 산출물 확인: `dist\Minipet.exe` 존재 여부, 종료 코드(`0`), 파일 크기(MB), 수정 시각을 확인해 최종 응답에 포함한다.

## 예외
- 문서(`.md`), 규칙(`.agents/rules/*`), 테스트(`verify_*.py`)만 수정하고 앱 런타임 파일은 바꾸지 않았거나 사용자가 빌드를 생략하라고 명시한 경우에만 건너뛴다.

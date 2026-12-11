# 작업 기준

- 대상은 2017년 1월 1일~2026년 11월 30일 게재된 국토교통부 공공주택 건설사업계획 관련 고시예요. 지구별 승인 이력 연결은 마쳤고, 지금은 그 결과를 보여 주는 사이트를 다듬는 단계예요. [README.md](README.md)를 따릅니다.
- 화면 데이터는 `pipeline/`의 스크립트로만 만듭니다. 저장소 루트에서 `pipeline/gazette_project_end.py` → `pipeline/export_web.py` 순서로 실행해요. 지구 수, 행 수, 상태별 수가 `approval_links_all.csv`와 다르면 내보내기가 멈춥니다.
- 연결 근거(`.baze-files/outputs/history_2017_2026/`, `data/`)와 원본 표는 보존합니다. 값을 고칠 때는 고시 원문과 대조하고, 파서 후보나 행 수 일치만으로 확정하지 않아요. 블록 식별번호를 보존하고 비슷한 지구명은 따로 둡니다.
- 지난 단계의 스크립트·지시서는 `backup/`에 있어요(git에 올리지 않음). 이전 작업을 되살려야 할 때만 엽니다.
- 화면 디자인 규칙은 [.interface-design/system.md](.interface-design/system.md)를 따릅니다.

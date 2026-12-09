# Codex 인계 지시서 (2026-12-09 작성)

작업 폴더: /Users/jinji/Coding/Workspace/tkdjqtmddls (브랜치 text-first)
먼저 /Users/jinji/Coding/AGENTS.md, 이 폴더의 AGENTS.md, MANUAL_EXTRACT_AGENT.md 를 끝까지 읽고 따르세요.
Python 은 /Users/jinji/Coding/.venv/bin/python 만 사용합니다(-B 옵션 사용). 웹은 열지 않고, 로컬 본문만 읽습니다.
경로 약어: W = .baze-files/outputs/history_2017_2026/workflow

## 배경
- 국토교통부 공공주택 건설사업계획 고시 2,365건의 본문 텍스트를 모두 확보했습니다.
- 자동 추출(gazette_extract.py)과 수동 정리(W/extraction_manual/<콘텐츠ID>.json, 284건 완료)를 gazette_merge.py 로 합쳐 W/extraction_final.csv 를 만들었습니다. 2,365건, 2,762행이며 기존 CSV와 행 수가 같습니다.
- 병합 점검에서, 자동 추출이 ok 로 처리했지만 변경 후 세대수·면적이 빈 고시 84건이 나왔습니다. 이 84건을 본문으로 직접 읽어 정리해야 합니다.

## 할 일
1. W/manual_batches/batch-01.json ~ batch-08.json 이 이 84건의 배정 목록입니다(예전 목록과 다른, 새로 만든 파일입니다).
   각 고시의 본문 구간과 메타는 W/notice_text/<ID>.txt 와 <ID>.meta.json 입니다.
2. 먼저 `gazette_manual_validate.py` 를 인자 없이 실행해 현재 상태를 확인하세요.
   중단된 작업이 쓴 W/extraction_manual/<ID>.json 이 일부 있을 수 있습니다.
   그 파일들을 검증하고, 오류가 있으면 본문과 대조해 고치세요.
3. 아직 결과 JSON 이 없는 고시는 MANUAL_EXTRACT_AGENT.md 의 JSON 형식대로 고시마다 하나씩 W/extraction_manual/<ID>.json 에 쓰세요.
   - 변경 칸이 '좌동'이면 before=after 로 적고 notes 에 이유를 적습니다.
   - 값마다 lines(줄 번호)와 quote(원문 인용)를 붙이고, 본문에 없는 값은 비우고 missing 에 사유를 적습니다. 추측하지 않습니다.
   - 지구명은 원문 표기 그대로 두고, 통일하지 않습니다.
4. 배치마다 `gazette_manual_validate.py --batch batch-NN` 을 실행해 오류 0건으로 만드세요.
5. 모두 끝나면 `gazette_manual_validate.py` 를 인자 없이 다시 실행하고, 이어서 `gazette_merge.py` 를 실행하세요.
   W/extraction_final_report.json 에서 rows_missing_units_after 가 줄었는지 확인합니다(작성 시점 359).
6. 무작위 15건을 골라 본문과 직접 대조하세요.
7. 공공주택_사업대상_정리_2026-12-09.md 에 결과를 반영하고 text-first 브랜치에 커밋하세요.

## 지켜야 할 것
- 기존 원본 표, 운영 데이터, 승인순서 자료, 사이트 파일은 수정하지 않습니다.
- git status 에 보이는 기존 삭제 1,534건(.baze-files/outputs/ 아래)은 의도적으로 커밋하지 않습니다.
- 푸시는 하지 않습니다.
- 커밋 메시지 끝에 Codex 에 맞는 공동작성자 줄을 넣으세요.

## 끝나면 보고
처리한 고시 수, 검증 결과, 병합 후 빈 값 행 수, 남은 needs_followup 고시와 사유, 15건 대조 결과를 알려주세요.

## 참고
- 본문 누락이던 12건은 일자별 관보 PDF에서 본문을 새로 받아 data/pdf_text_supplement/ 에 저장했고, 정리까지 끝났습니다.
- 평택고덕 2025-567호의 연면적은 원문 자체가 "98.447.44"로 적혀 있어 값을 비우고 원문 표기를 raw_text 에 보존했습니다.
- gazette_manual_prepare.py 는 콘텐츠 ID 를 인자로 주면 해당 고시를 강제로 배정 대상에 넣습니다.

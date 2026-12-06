# 공공주택 승인 이력 관리

검토 범위는 **2017년 1월 1일부터 게재된 고시**입니다. 고시번호의 연도가 달라도 게재일을 기준으로 범위를 정합니다.

| 진행 현황 | 고시 수 |
| --- | ---: |
| 전체 | 2,365건 |
| 처리 완료 | 2,253건 |
| 남은 대기 | 112건 |

처리 완료는 본문 검토 결과를 저장했거나 지구명·세대수를 확보한 고시를 중복 없이 센 수입니다. 별도 본문 검토 DB에는 1,364건이 있고, 그중 20건은 후속 검토 상태입니다. 최신 수치는 `python3 -B gazette_text_review_save.py status`로 확인합니다.

| 경로 | 용도 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | 작업 기준 |
| [DISTRICT_BLOCK_LUNA_AGENT.md](DISTRICT_BLOCK_LUNA_AGENT.md) | 본문 검토와 저장 절차 |
| [전체 고시 목록](.baze-files/outputs/history_2017_2026/gazette_notices.csv) | 게재일, 고시번호, 제목, 원문 경로 |
| [전체 분류 목록](.baze-files/outputs/history_2017_2026/notice_review_sections.jsonl) | 고시별 검토 상태와 근거 |
| `.baze-files/outputs/history_2017_2026/` | 현재 검토 DB와 배정 자료 |
| `data/pdf_text/` | 보유 관보 본문 |

1. 보유 본문에서 지구와 블록이 각각 하나로 명확하고 값의 귀속이 분명한 고시부터 Luna에 배정합니다.
2. 복수 대상이나 귀속이 불명확한 고시는 후속 검토로 분류합니다.
3. 결과는 별도 본문 검토 DB에 저장하고 고시별로 재조회합니다.

## 대기 고시 추가 분류

[Luna 확인 대상 737건](.baze-files/outputs/history_2017_2026/luna_recheck_737.jsonl)은 기존 467건과 지구·블록 근거 추가 확인 그룹에서 제목으로 대상을 식별한 270건을 합친 배정 목록입니다. 해당 고시의 지구와 블록이 각각 하나이고 값의 귀속이 명확하면 저장합니다. 오류가 있거나 복수 대상이 확인되면 후속 검토로 남깁니다.

[부속 표·도면에 블록 표기가 있는 80건](.baze-files/outputs/history_2017_2026/annex_block_recheck.jsonl)은 제목에 지구나 대상 지역이 명시된 79건과 지구를 별도로 식별해야 하는 1건으로 나눕니다. 제목에 지구가 있는 건은 부속 자료에서 블록과 승인 대상의 관계를 확인합니다.

[같은 고시번호가 머리글에 두 번 나온 10건](.baze-files/outputs/history_2017_2026/duplicate_header_clear_targets.jsonl)은 사용자 확인에 따라 명확한 대상으로 분류합니다. 저장 전 본문 시작 줄을 확인합니다. 머리글을 찾지 못한 4건 중 [2020-1093호](.baze-files/outputs/history_2017_2026/manual_header_clear_targets.jsonl)는 본문 35~62행에서 경산대임지구 B-1BL을 확인해 명확한 대상으로 분류했습니다. 나머지 3건은 본문을 대조해 검토 DB에 1차 완료로 저장했습니다.

제목에서 지구를 확인한 고시는 [부속 표·도면 대조 대상 79건 목록](.baze-files/outputs/history_2017_2026/annex_block_79_list.md)에서 고시번호와 제목을 확인할 수 있습니다.


| 남은 대기 섹션 | 고시 수 |
| --- | ---: |
| Luna 확인 대상 중 본문 범위 수동 확인 | 11 |
| 복수 대상 또는 사업별 표 확인 | 85 |
| 제목에서 대상 식별 후속 검토 | 8 |
| 보유 본문 파일 없음 | 8 |
| 전체 대기 | 112 |

[별도 검토 101건 상세 분류](.baze-files/outputs/history_2017_2026/separate_review_101.md)에서 고시번호와 제목을 섹션별로 확인할 수 있습니다.

737건의 전자관보 원문 검토 실행 폴더는 `.baze-files/outputs/history_2017_2026/luna_parallel_737/`입니다. 전자관보 원문 사전 확인을 통과한 뒤 Luna 3개에 배정합니다. 현재 브라우저 시작·연결 오류로 원문 열기를 확인하지 못해 배정 전 대기 중입니다.

사용자 요청으로 기존 본문에서 고시 범위를 바로 찾을 수 있는 726건의 검토를 먼저 진행합니다. 이 실행의 배정·결과 경로는 `.baze-files/outputs/history_2017_2026/luna_parallel_local_726/`입니다. 상태는 `python3 -B scripts/luna_parallel.py report --run-dir .baze-files/outputs/history_2017_2026/luna_parallel_local_726`로 확인합니다.

726건 기존 본문 검토 전건 저장·재조회 완료(1차 완료 709건, 후속 검토 17건, 세대수 확인 612건), 미저장 0건입니다. [후속 검토 17건](.baze-files/outputs/history_2017_2026/luna_parallel_local_726/followup_17.md)의 사유를 확인할 수 있습니다.

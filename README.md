# 공공주택 승인 이력 관리

검토 범위는 **2017년 1월 1일~2026년 11월 30일 게재된 국토교통부 공공주택 건설사업계획 관련 고시 2,365건**입니다. 고시번호의 연도가 달라도 게재일을 기준으로 합니다.

| 순서 | 명령 | 산출물과 완료 기준 |
| --- | --- | --- |
| 1. 고시 선별 | `inventory` | `01-notices.jsonl` · 콘텐츠 ID별 고시 목록과 원문 링크, 선별 근거 |
| 2. 원문 검토 | `review` | `02-reviews.jsonl` · 모든 고시에 공식 원문과 근거 있는 완료 또는 대상 없음 판정 |
| 3. 사업 대상 취합 | `collect` | `03-occurrences.jsonl` · 각 고시의 원문 대상 수와 취합 행 수가 일치 |
| 4. 승인 이력 연결 | `link` | `04-history.jsonl` · 사업 대상마다 선행 대상과 연결 근거 또는 보류 사유 |

저장소 루트에서 `/Users/jinji/Coding/.venv/bin/python -B gazette_workflow.py status`로 현재 상태를 봅니다. `status` 자리에 표의 명령을 넣어 순서대로 실행합니다. 기본 작업 경로는 `.baze-files/outputs/history_2017_2026/workflow/`이며 `--workspace`로 바꿀 수 있습니다. 기존 DB와 사이트 데이터는 읽기 전용 입력입니다. 기준 목록 변경 근거는 다음 버전에 반영합니다.

## 현재 상태 (2026-12-11)

지구별 승인 이력 연결을 마쳤고, 그 결과를 보여 주는 웹페이지를 만들었습니다. 아직 배포하지 않았습니다.

| 항목 | 값 |
| --- | ---: |
| 지구 | 509개 (17개 시도) |
| 사업(블록) | 1,232개 |
| 고시 | 2,516건 (2017년 이전 선행 고시 포함) |
| 사업 대상 행 | 2,949행 |
| 연결 | 1,618행 |
| 이력 시작 | 1,102행 |
| 범위 밖 선행 고시 | 229행 (인용 번호 있음 15, 없음 214) |

- 연결 결과는 `workflow/approval_links_all.csv`에 모여 있습니다. 지구 509개 모두 `verify()`를 통과합니다. 원문 증빙 DB 두 개(`approval-link`, `approval-link-pilot`)를 합쳐서 확인합니다.
- 범위 밖 선행 고시 214행(인용 번호 없음)은 현재 결과로 마감했습니다(2026-12-11 사용자 결정). 2005~2016년 사업계획 고시 2,342건의 본문 검색 결과를 행마다 `reason`에 적었습니다. 행별 검색 기록은 `workflow/pre2017/body_search_2005_2016.csv`에 있습니다. 갱신 명령은 `gazette_pre2017_outside_reason.py`입니다.
- 사업기간 종료월: 고시 원문에서 읽어 `workflow/project_end.csv`에 저장했습니다(`gazette_project_end.py`). 유효 사업 1,098개 중 1,089개의 종료월을 확인했습니다. 기존 3기 신도시 6개 지구 값 154건과 모두 일치합니다.
- 남은 일: 블록 미기재 행(810행) 통일, `review_flag` 행 표본 점검.

## 웹페이지

React + Vite + Tailwind 화면과 Cloudflare Worker(`/api`)로 되어 있습니다. 모든 화면 왼쪽에 지역 탭(전국 + 17개 시도)이 있습니다. 모바일에서는 위쪽 가로 탭입니다. 화면 구성은 다음과 같습니다.

| 주소 | 화면 |
| --- | --- |
| `/` (전국 탭) | 전국 지도(시도별 지구 수)와 **6개월 안에 사업기간이 끝나는 블록** 목록. 목록은 시도별로 묶고 종료가 빠른 순으로 정렬합니다. 기간은 화면을 연 날의 달부터 6개월 뒤까지입니다. |
| `/r/<시도>` (예: `/r/경기`) | 그 시도 전체의 **블록별 승인 흐름 표**. 행은 지구·블록(재승인 회차는 따로)이고, 열은 세대수, 사업기간 종료, 최초승인, 변경 1~N차, 정정·경미한 변경, 승인취소, 현재입니다. 시군구 칩, 지구·블록·고시번호 거르기, 6개월 안 종료만, 취소 숨기기, 최종 변경만 보기를 제공합니다. |
| `/d/<지구>` (예: `/d/고양지축`) | 한 지구의 같은 흐름 표와 지구 요약 |

- 표의 각 칸에는 고시날짜와 고시번호를 적습니다. 칸을 누르면 그 고시의 전자관보 원문이 새 창으로 열립니다. 표는 `src/components/HistoryTable.tsx` 하나를 시도 화면과 지구 화면이 함께 씁니다.

- **검색창**(모든 화면 위쪽): 지구명, 다른 이름, 블록(예: `왕숙 A-13`), 고시번호(예: `2015-667`)로 찾습니다.
- **사업승인 상담**(모든 화면 오른쪽 아래): 전국 509개 지구 자료로 한국어로 답합니다. 질문에서 지구·시도·시군구·블록·고시번호를 찾아 그 범위의 블록 표(최대 200개)만 AI에 넘깁니다. 범위를 적지 않은 후속 질문("그중 취소된 것은?")은 앞 질문의 범위를 이어 씁니다. 사업기간 종료월은 전 지구에 있고, 사업비 전후 자료는 3기 신도시 6개 지구만 있습니다. 코드는 `worker/chat.ts`(AI 호출), `worker/chatData.ts`(범위 고르기, 표 만들기), `src/components/ChatWidget.tsx`(화면)입니다. 배포 환경의 `BAZE_API_KEY`, `BAZE_API_BASE`가 필요합니다.

### 데이터 갱신

연결 결과나 사업 대상(`extraction_final.csv`)이 바뀌면 다음 명령으로 종료월과 화면 자료를 다시 만듭니다.

```bash
/Users/jinji/Coding/.venv/bin/python -B gazette_project_end.py   # 사업기간 종료월 → workflow/project_end.csv
/Users/jinji/Coding/.venv/bin/python -B export_web.py
```

- `gazette_project_end.py`는 각 고시 구간(`extraction/<content_id>.json`의 `section_lines`)에서 `사업(시행)기간` 항목의 `~ YYYY. MM` 값을 읽습니다. 변경 고시는 `(변경)`·`변경 후` 뒤 값이나 표의 마지막(변경) 열 값을 씁니다. 여러 사업을 한 표에 담은 고시는 사업명 줄마다 가장 가까운 기간 칸을 짝지어 읽습니다. 행마다 방법(`method`), 원문 줄, 발췌를 남깁니다. 블록의 현재 종료월은 마지막 회차에서 종료월이 적힌 가장 최근 고시의 값입니다.
- 출력은 `public/data/index.json`(시도 요약, 지구 목록, 검색 색인), `public/data/sido/<시도>.json`(지구별 블록 이력), `public/data/ending.json`(종료월이 자료 기준월 이후인 유효 블록, 메인 목록용)입니다. 지구 수, 행 수, 상태별 수가 `approval_links_all.csv`와 다르면 멈춥니다.
- 시도는 사업 위치의 앞부분으로 정합니다. 위치로 정할 수 없는 지구는 `src/data/web_sido_overrides.json`에 적습니다. 시군구를 정할 수 없는 지구는 같은 파일의 `_sigungu`에 적습니다.
- 기존 3기 신도시 화면의 사업기간 종료월(`src/data/districts.json`)과 사업비(`src/data/project_costs.json`)는 지구·고시번호로 맞춰 합칩니다. 종료월은 기존 값이 우선이며, 원문 추출값과 다르면 내보내기 출력에 표시합니다(현재 0건).
- 지도 경계(`src/data/sido-paths.json`)는 통계청 2018 시도 경계(southkorea-maps)를 `scripts/build_korea_map.py`로 단순화한 것입니다.

### 실행과 확인

```bash
npm ci            # 처음 한 번
npm run dev       # 화면(5173)과 API(8787)를 함께 띄웁니다
npm run build     # 타입 검사와 배포용 빌드
```

화면만 볼 때는 `npx vite`로 충분합니다. 상담 기능은 API(wrangler)와 AI 키가 있어야 답합니다.

## 이전 단계 기록

아래는 원문 검토와 1차 연결 단계의 기준과 기록입니다.

**2단계 원문 대조 당시 기준:** 우선 확인 목록은 기존 후속 검토 20건과 대기 112건이었습니다. 나머지 기존 기록도 공식 원문 범위 및 사업별 값의 귀속을 대조한 뒤 완료 처리합니다. 취합 및 연결 명령은 미완료 고시가 하나라도 있으면 중단합니다.

원문 검토 결과는 작업 경로 아래 `reviews/<콘텐츠ID>.json`에 한 건씩 저장합니다. [기존 검토 JSON과 공식 원문 증빙 형식](DISTRICT_BLOCK_LUNA_AGENT.md)을 사용하면서 다음 필드를 추가합니다.

- `status`는 `1차 완료`, `대상 없음`, `검토 대기` 중 하나입니다. 대기와 대상 없음에는 `reason`을 기록합니다. 완료와 대상 없음에는 유효한 `official_source`, 본문 및 부속 자료를 모두 확인했다는 `scope_checked: true`, 원문에서 센 `target_count`가 필요합니다. 대상 없음은 `targets: []`와 판정 근거 `lines`를 기록합니다.
- `targets`에는 사업마다 지구·블록과 원문 근거, `event_type`을 보관합니다. 같은 지구·블록 안에 별도 사업이 있으면 `project_discriminator`와 `project_discriminator_reason`을 기록합니다. 블록 미기재 사업도 한 행으로 셉니다. 서로 다른 고시에 나온 같은 사업은 고시마다 한 행입니다.
- 대상별 `facts`에는 사업명·사업위치·세대수·사업면적·대지면적·연면적의 값 또는 원문 미기재 판정을 적고, 추가 항목도 같은 형식으로 기록합니다. 변경 전후와 단위를 구분합니다. 고시별 합계처럼 대상에 배분할 수 없는 값은 고시의 `common_facts`에만 적습니다.
- 원문에 선행 고시가 명시되면 `prior_notice_no`를 적습니다. 선행 고시가 범위 밖임을 확인한 경우 `prior_outside_scope: true`와 `prior_scope_reason`도 적습니다. 자동 연결 조건으로 부족한 경우 작업 경로의 `links.json`에 사업 대상 ID를 키로 두고 `predecessor_id`와 `reason`을 기록합니다. 선행 대상이 불확실하면 `predecessor_id: null`과 보류 사유를 기록합니다. 대상 ID는 최신 취합표와 대조합니다.

## 승인 이력 1차 연결

기존 DB 대조는 전체 2,365건을 대상으로 실행합니다. 먼저 기존 검토 목록 2,253건의 판정을 계산하며 선행 후보는 처음부터 전체 목록에서 조회합니다. `notice_assignment`은 고시마다 복수 고시 지구, 단일 고시 지구, 지구 미확인·귀속 불명 중 한 분류를 저장합니다. 단일 고시 여부는 전체 목록의 지구별 콘텐츠 ID 수로 판정합니다. `batch_checkpoint`는 지구 묶음별 판정 수와 재검토 대상 수를 집계하며 `history_review_queue`에는 다음 확인 자료를 남깁니다. DB 대조를 마친 고시 수와 보류 없이 판정한 고시 수는 별도로 집계합니다.

지구명이 달라도 위치와 블록이 일치하는 후보를 후속 목록에서 확인할 수 있습니다. 변경 고시의 기정 세대수·면적은 선행 고시의 기재값과 항목·단위별로 대조합니다. 후보별 비교 결과와 값의 출처는 `history`에 저장됩니다. 공식 원문 근거로 비교한 기정값이 선행 고시 값과 충돌하면 보류합니다.

사용자 지정 목표는 **기존 처리 완료 고시 2,253건의 승인 이력 판정 완료**입니다. 고정 목록은 `workflow/history-first-pass/processed-2253.jsonl`이며, 고시 수와 사업 대상 행 수를 따로 셉니다. `gazette_history_first_pass.py` 실행 뒤 `/Users/jinji/Coding/.venv/bin/python -B gazette_history_scope.py`를 실행하면 목표 목록의 최신 집계와 `processed-2253-history.csv`가 갱신됩니다. `processed_history`와 `processed_followup` 뷰로 목표 목록만 조회할 수 있습니다. 보류·오류가 있는 고시는 목표의 완료 수에 넣지 않습니다. 연결에 필요한 선행 고시가 목표 목록 밖에 있으면 전체 기준 목록에서 대조합니다.

원문 위치가 축약됐거나 괄호·줄바꿈이 달라 같은 사업임을 별도 대조한 경우 대상의 `identity_comparison`에 선행 콘텐츠 ID, 대조 항목(`사업명` 또는 `사업위치`), 구체적인 사유와 공식 증빙 줄을 저장합니다. 이 대조는 지구·블록 일치, 원문 선행번호, 앞선 게재일 검증을 통과한 뒤 해당 항목에만 적용합니다.

보류·오류 행에는 원문 인용·수동 검토 후보 외에도 지구·블록·별도 사업 식별값이 같고 앞선 날 또는 같은 날 게재된 고시를 후보로 표시합니다. 후보의 `basis`, `identity_match`, `officially_reviewed`로 선정 근거와 원문 검토 여부를 구분합니다. 이 후보 제시는 연결 판정을 바꾸지 않으며, 블록이 미기재되거나 지구명이 미확인인 자료는 식별값 후보 검색에서 제외합니다. CSV에도 후보 고시번호·대상 행 수·다음 확인 자료를 표시합니다. `검토 대기`인 공식 검토의 이유와 증빙 경로는 `pending_review` 및 후속 목록에 보존하고 완료로 세지 않습니다.

저장소 루트에서 `/Users/jinji/Coding/.venv/bin/python -B gazette_history_first_pass.py`를 실행합니다. 결과는 `workflow/history-first-pass/history.sqlite`에 저장됩니다. `--workspace`를 지정하면 해당 작업 경로의 `reviews/`를 읽고 그 아래 결과를 저장합니다.

- `notice_reconciliation`은 콘텐츠 ID별 기존 후보, 본문 검토 DB, 추가 검토, 공식 원문 검토 사이에서 비교한 대상과 차이를 담습니다.
- `occurrences`와 `history`는 사업 대상 행과 대상 ID별 판정을 담습니다. 원문 대상 수가 확인되기 전에는 기존 후보 행과 임시 ID를 사용합니다. 공식 원문 검토를 저장하면 원문에서 확인한 대상과 취합 ID를 사용합니다.
- `followup`은 보류·오류 사유, 후보 및 다음 대조 자료를 담습니다. `followup_reasons`에서 사유별 건수를 조회하고 `summary`에서 전체 집계를 확인합니다. 후보 번호와 인용 위치는 원문 재확인에 사용합니다.

원문에서 선행 고시가 사업별로 확인되면 대상의 `prior_notice_no`와 `prior_notice_lines`에 고시번호와 증빙 파일의 줄 번호를 기록합니다. 복수 사업 고시에서는 인용을 해당 사업에 배정할 수 있는 본문 또는 표의 줄을 사용합니다. 수집 기간 밖의 선행 고시는 확인한 게재일을 `prior_published_date`에 ISO 형식으로 적고 `prior_scope_reason`에 해당 게재일의 출처를 적습니다. 공식 이력표 확정에는 위 네 단계의 완료 기준을 적용합니다.

## 기존 검토 기록

아래 수치는 기존 DB의 저장·확보 기준을 보존한 참고 수치입니다. 새 원문 검토의 완료 건수와 사업 대상 행 수는 각각 `review`와 `collect`로 집계합니다.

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

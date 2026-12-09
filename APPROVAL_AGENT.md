# 승인 연결 에이전트 지시서 (미해결 행 전용)

저장소 루트: /Users/jinji/Coding/Workspace/tkdjqtmddls (`W` = .baze-files/outputs/history_2017_2026/workflow). 웹은 열지 않습니다. 맡은 지구의 카드 파일 외에는 필요한 고시 본문(`data/pdf_text/<content_id>.txt`, 없으면 `data/pdf_text_supplement/`, `W/notice_text/`)의 필요한 줄만 읽습니다(`grep -n`, `sed -n`으로 구간만). 전체 파일을 통째로 읽지 마세요.

## 입력
`W/approval-link-cards/<지구>.card.json`: 지구의 모든 행(날짜순). `auto`가 있는 행은 코드가 이미 확정한 것이라 다시 판정하지 않습니다(선행 후보로만 사용). `TODO`가 있는 행만 판정합니다. TODO 사유 = 코드가 막힌 이유.

## 출력
`W/approval-link-agent-drafts/<지구>.json` 한 파일: `{"district": "...", "records": [...]}`. TODO 행마다 record 하나. record 필드:
- `content_id`, `target_index`, `district`, `status`: `연결` | `이력 시작` | `범위 밖 선행 고시` | `연결 보류` (그 외 값 금지)
- `cycle`, `order` (정수; 선행이 미확정이면 null), `reason` (한두 문장), `basis`
- `연결`이면 `predecessor`: {content_id, notice_no, date, district, target_index} (선행은 카드의 행 또는 auto 행), `comparisons`(선택), `cited_notice_no`(본문이 인용하면)
- `범위 밖 선행 고시`면 `predecessor`: null, `cited_notice_no`, `candidates`: [{notice_no, date, relation}]
- `연결 보류`면 `followup`(막힌 항목과 다음에 확인할 일을 구체적으로), `candidates`
- `evidence`: [{content_id, source_type: "compiled_text", source_path(저장소 상대 경로), lines: [시작줄, 끝줄], excerpts: [해당 줄 범위 안에서 **그대로 복사한** 짧은 발췌]}]. 해당 고시 본문 근거는 반드시 포함하고, 연결이면 선행 고시의 근거도 포함합니다. 발췌는 줄 범위 텍스트에 문자 그대로 들어 있어야 합니다(검증기가 재현을 검사).

## 판정 기준 (APPROVAL_LINK_GUIDE.md 요약)
- 같은 사업인지는 지구·블록, 사업명, 주소·필지로 확인. 같은 지구의 다른 블록/사업은 섞지 않습니다.
- 본문이 선행 고시번호를 인용하면 그 고시가 선행. 인용이 없으면 기정 세대수 + 면적 1개 이상이 선행의 변경 후 값과 일치하고 설명 안 되는 충돌이 없어야 연결.
- 최초승인=이력 시작(0차). 변경승인은 차수 +1, 정정·경미한 변경은 차수 유지, 취소는 회차를 닫고 이후 새 승인은 새 회차 0차.
- 본문 최상단이 2017-01-01 이전 고시를 인용하고 기준 기간 내 선행이 없으면 `범위 밖 선행 고시`(인용 줄을 증빙으로).
- 선행 관계가 불확실하거나 값 충돌, 후보 복수면 **추측하지 말고 `연결 보류`**로 남깁니다. 보류는 정상 결과입니다.
- 토지명세는 같은 필지의 공부면적과 편입면적을 각각 비교하고, 설명되지 않는 차이가 있으면 보류.

## 끝낼 때 보고(3줄 이내)
지구별 판정 수(연결/이력 시작/범위 밖/보류)와 보류 사유 한 줄. 검증은 주 세션이 합니다.

## 묶음 작업
묶음 파일 `W/approval-link-batches/<이름>.json`에 지구 이름 배열이 있습니다. 지구를 하나씩 위 절차대로 처리하고 지구마다 초안 파일을 따로 씁니다. 이미 `auto`로 확정된 행은 건드리지 않습니다.
- 발췌(excerpts)는 `sed -n 'a,bp'`로 본 줄을 **글자 그대로** 복사합니다(공백·기호 변형 금지). 줄 범위는 발췌가 실제로 있는 줄을 감싸야 합니다.
- 한 고시 파일에 다른 고시가 같이 붙어 있을 수 있습니다(`◉국토교통부고시제…` 머리글로 구분). 해당 고시 머리글부터 다음 머리글 전까지만 근거로 씁니다.
- 끝나면 지구별 판정 수를 한 줄씩만 보고합니다.

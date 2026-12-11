# 디자인 시스템: 관보 지면 (2026-12-11 선택)

## 방향
전자관보를 읽는 공무원·실무자를 위한 기록 화면. 따뜻한 관보 종이 바탕, 먹 글자, 관보 군청 강조 하나, 인주 빨강은 취소에만. 제목은 명조(Noto Serif KR), 본문·숫자는 Pretendard(tabular-nums).

## 토큰 (src/styles.css `@theme static`, hex 직접 쓰기 금지)
- 면: paper(바탕) · sheet(카드·표) · sheet-2(표 머리) · wash(hover)
- 글자 4단계: ink · ink-2 · ink-3 · ink-4
- 선: rule-soft · rule · rule-strong
- 의미색: gazette(강조·링크·변경) · seal(취소) · due/due-ink(6개월 안 종료) · memo(확인 메모) · recur(재승인 회차)
- 지도: map-1…map-5, map-line

## 구조
- 깊이: 선(border)만. 그림자는 띄우는 요소(말풍선, 상담창)만.
- 간격: 4px 단위. 컨트롤 높이 32px(h-8), 칸 여백 12px/10px, 카드 여백 20px/16px.
- 반경: 표지·칩 3px, 버튼·입력 6px, 카드 8px.
- 타입: eyebrow 11px/600/대문자 간격 · 제목 28–34px 명조 700 · 표 13px · 칸 보조 11–11.5px.

## 반복 패턴
- PageHead(eyebrow→제목→요약), Stat(라벨 위 숫자), Toolbar, Toggle, Segmented, Chip, NewTownMark: `src/components/ui.tsx`
- 고시 표지(signature): 표 칸의 고시 = 왼쪽 2px 선(최초 ink · 변경 gazette · 정정·경미 ink-4 · 취소 seal) + 날짜(13px/500) + 고시번호(11.5px ink-3), 전체가 원문 링크.
- 사업기간 종료 칸: 종료월(14px/600) + "n개월 남음"; 6개월 안이면 due 바탕.
- 메인: 6개월 안 종료 목록이 초점(큰 숫자 + 7칸 달 띠).
- 메모: Memo 말풍선(hover/탭, body에 fixed).

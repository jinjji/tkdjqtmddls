"""남은 보류 중 건별로 판단해 연결·이력 시작으로 바꾸고 `review_flag`를 단다(사용자 지시 2026-12-10: 값이 대부분 비슷하면 일단 연결하고 표시).

각 항목: (지구, 본 고시 번호 끝부분, 블록) -> ("연결", 선행 고시 번호 끝부분, 표시) | ("이력 시작", 표시) | ("범위 밖", 인용번호, 표시)
"""
import json
import sys

import gazette_approval_accept as accept
from gazette_approval_batches import WORKFLOW
from gazette_approval_startmonth_recheck import load_groups, recompute
from gazette_approval_autolink import block_key

MANUAL = {
    ("고양일산", "2021-1320호", ""): ("연결", "2021-1047호", "후보 2개(2021-1047, 2020-979) 중 최근 고시 선택, 종료월 확인 필요"),
    ("고양일산", "2025-271호", ""): ("연결", "2021-1320호", "선행 값 일치, 종료월 확인 필요"),
    ("광주효천1", "2021-866호", "A-1BL"): ("연결", "2017-952호", "일부 값 상이: 세대수 711→710, 사업면적 29,787→29,757"),
    ("남양주별내", "2022-53호", "A1-1BL"): ("연결", "2020-971호", "일부 값 상이: 세대수 576→741, 사업면적(대지면적은 일치)"),
    ("남해북변", "2020-34호", ""): ("연결", "2018-699호", "취소 고시, 후보 2개(2018-508, 2018-699) 중 최근 변경승인 선택"),
    ("부산과학1", "2021-931호", ""): ("연결", "2017-584호", "세대·면적 일치, 선행 사이 중간 고시 여부 확인 필요"),
    ("서울잠실", "2020-410호", ""): ("연결", "2018-714호", "일부 값 상이: 세대수 40→50, 후보 2개 중 최근 고시 선택"),
    ("서울잠실", "2021-1169호", ""): ("연결", "2020-410호", "정정 고시, 정정 대상이 명시되지 않아 최근 고시로 연결, 세대수·연면적 상이"),
    ("세종서창", "2018-263호", ""): ("연결", "2018-243호", "일부 값 상이: 사업면적 16,313→14,117(대지면적 일치)"),
    ("의정부우정", "2025-361호", "A-2BL"): ("연결", "2021-1545호", "일부 값 상이: 연면적 62,592.99→62,593.89"),
    ("진천광혜원2", "2021-866호", "1BL"): ("연결", "2021-715호", "일부 값 상이: 대지면적 22,972.7→22,999, 세대수 비교 불가"),
    ("양주옥정", "2023-765호", "A-22BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 1,278→1,126 등 크게 달라 재승인으로 판단"),
    ("충북혁신", "2022-894호", "B5BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 913→934 등 달라 재승인으로 판단"),
    ("평택고덕", "2019-3호", "A-1BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 384→383 등 달라 재승인으로 판단"),
    ("평택고덕", "2020-1098호", "A-3BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 351→496 등 달라 재승인으로 판단"),
    ("행정중심복합도시 4-2생활권", "2019-721호", "M3BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 918→597 등 달라 재승인으로 판단"),
    ("화성남양뉴타운", "2019-711호", "B-10BL"): ("이력 시작", "최초승인이나 앞선 회차가 열려 있음: 세대수 1,207→1,778 등 달라 재승인으로 판단"),
    ("인천논현4", "2021-697호", ""): ("연결", "2020-581호", "정정이 인용한 2020-829호는 게재일이 더 늦어 순서상 직전 고시 2020-581로 연결(16BL), 확인 필요"),
    ("제주혁신", "2018-649호", ""): ("연결", "2017-74호", "일부 값 상이: 사업·대지면적 7,696→7,096(오기 추정), 연면적 10,004.66 일치"),
    ("통영안정", "2020-275호", ""): ("연결", "2017-654호", "정정 고시이며 대상이 명시되지 않아 같은 지구의 승인(2017-654)에 연결, 같은 날 취소 2017-653 존재"),
    ("대구연경", "2018-621호", "S-1BL"): ("범위 밖", None, "선행 승인 고시 미확인: 기정 1,754세대·104,533㎡의 승인이 목록·2014~2016 API 구간에 없음(2014-736호의 S-1BL은 다른 사업)"),
    ("평택고덕", "2021-931호", "Aa-6BL"): ("범위 밖", None, "선행 승인 미확인: 같은 블록이 2019-230호로 취소된 뒤의 변경승인이라 이어질 승인이 목록에 없음(기정 1,600세대·39,006.5㎡)"),
    ("양주덕정2", "2017-489호", "5BL"): ("범위 밖", "2015-958", "본문이 범위 밖 2015-958 승인을 인용하는 지형도면 고시"),
}


def main():
    groups = load_groups()
    by_d = {}
    for (d, no, blk), v in MANUAL.items():
        by_d.setdefault(d, []).append((no, blk, v))
    for d, items in by_d.items():
        g = groups[d]
        path = WORKFLOW / "approval-link-agent-drafts" / f"{d}.json"
        before = path.read_text(encoding="utf-8")
        draft = json.loads(before)
        notices = {n["content_id"]: n for n in g["notices"]}
        for no, blk, v in items:
            rec = next((r for r in draft["records"] if r["status"] == "연결 보류"
                        and notices[r["content_id"]]["notice_no"].endswith(no)
                        and block_key(notices[r["content_id"]]["targets"][r["target_index"]]["block"]) == block_key(blk)), None)
            if not rec:
                print("없음", d, no, blk)
                continue
            n = notices[rec["content_id"]]
            rec.update(notice_no=n["notice_no"], date=n["date"], event_type=n["targets"][rec["target_index"]]["event_type"])
            rec["prior_hold_reason"], rec["prior_hold_followup"] = rec.get("reason"), rec.get("followup")
            rec.update(followup=None, candidates=[], cycle=None, order=None, review_flag=v[-1],
                       basis="건별 판단(값이 대부분 비슷하면 연결·표시, 사용자 지시)")
            if v[0] == "연결":
                pn = next(x for x in g["notices"] if x["notice_no"].endswith(v[1]) and x["date"] < n["date"] + "~")
                cands = [i for i, t in enumerate(pn["targets"]) if block_key(t["block"]) == block_key(blk)]
                pi = cands[0] if cands else 0
                rec.update(status="연결", predecessor={"content_id": pn["content_id"], "notice_no": pn["notice_no"],
                           "date": pn["date"], "district": d, "target_index": pi},
                           reason=f"직전 후보 {pn['notice_no']}와 연결한다. {v[-1]}")
            elif v[0] == "이력 시작":
                rec.update(status="이력 시작", predecessor=None, cycle=None, order=0,
                           reason=f"새 회차의 시작으로 본다. {v[-1]}")
            else:
                rec["project_id"] = f"{d}|{blk or rec['content_id'][-8:]}"
                rec.update(status="범위 밖 선행 고시", predecessor=None, cited_notice_no=v[1], cycle=1, order=0,
                           reason=(f"본문이 기준 기간 이전 고시 {v[1]}호를 인용한다. {v[-1]}" if v[1] else f"기준 기간 이전 승인으로 보이나 고시번호는 확인하지 못했다. {v[-1]}"))
        path.write_text(json.dumps(draft, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            print(d, accept.accept(d))
        except Exception as exc:  # noqa: BLE001
            path.write_text(before, encoding="utf-8")
            print("FAIL", d, str(exc)[:150])


if __name__ == "__main__":
    main()

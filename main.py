# -*- coding: utf-8 -*-
"""기록 CSV 를 읽어 분류별로 묶어 보는 프로그램.

실행
    python3 main.py

운동기록의 시간 표기를 분으로 통일한 뒤 집계합니다.
"""
import argparse
import csv
from decimal import Decimal, DecimalException

import config


def 읽기(경로):
    """CSV 파일을 읽어 각 행을 딕셔너리로 담은 목록을 반환한다."""
    행들 = []
    with open(경로, encoding="utf-8", newline="") as 파일:
        for 행 in csv.DictReader(파일):
            행들.append(행)
    return 행들


def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        분류 = 행[설정["분류열"]]
        원값 = 행[설정["수치열"]]

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        시간표기 = 원값.strip()
        try:
            if 설정["이름"] == "운동기록" and 시간표기.endswith("시간"):
                분 = Decimal(시간표기[:-2]) * 60
                if not 분.is_finite() or 분 != 분.to_integral_value():
                    raise ValueError("정수 분으로 변환할 수 없는 시간")
                값 = int(분)
            elif 설정["이름"] == "운동기록" and 시간표기.endswith("분"):
                값 = int(시간표기[:-1])
            else:
                값 = int(원값)
        except (ValueError, DecimalException):
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 분류별_집계(남김):
    """종목별 합계, 건수, 최댓값을 한 번에 계산한다."""
    통계 = {}

    for 날짜, 분류, 값 in 남김:
        if 분류 not in 통계:
            통계[분류] = {"합계": 0, "건수": 0, "최댓값": 값}

        통계[분류]["합계"] += 값
        통계[분류]["건수"] += 1
        통계[분류]["최댓값"] = max(통계[분류]["최댓값"], 값)

    return 통계


def 분석하고_출력하기(남김, 설정):
    """분류별 합계, 건수, 최댓값과 전체 평균을 화면에 출력한다."""
    통계 = 분류별_집계(남김)
    단위 = 설정["단위"]

    for 항목, 표시단위 in [("합계", 단위), ("건수", "건"), ("최댓값", 단위)]:
        print()
        print(f"[분류별 {항목}]")
        for 분류 in sorted(통계, key=lambda 이름: -통계[이름][항목]):
            값 = 통계[분류][항목]
            print("  %-12s %10s %s" % (분류, format(값, ","), 표시단위))

    print()
    if len(남김) > 0:
        전체합 = 0
        for 날짜, 분류, 값 in 남김:
            전체합 = 전체합 + 값
        print("전체 평균: %.1f %s" % (전체합 / len(남김), 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")



def 종목_찾기(남김, 종목):
    """입력한 종목의 운동 기록을 원래 순서대로 찾는다."""
    찾은_기록 = []

    for 날짜, 분류, 값 in 남김:
        if 분류 == 종목.strip():
            찾은_기록.append((날짜, 분류, 값))

    return 찾은_기록


def 결과_내보내기(남김, 경로):
    """종목별 합계, 건수, 최댓값을 CSV로 저장한다."""
    통계 = 분류별_집계(남김)

    with open(경로, "w", encoding="utf-8-sig", newline="") as 파일:
        쓰기 = csv.writer(파일)
        쓰기.writerow(["종목", "합계(분)", "건수", "최댓값(분)"])

        for 종목 in sorted(통계, key=lambda 이름: -통계[이름]["합계"]):
            값 = 통계[종목]
            쓰기.writerow([종목, 값["합계"], 값["건수"], 값["최댓값"]])



def main():
    인자 = argparse.ArgumentParser(description="운동기록 통계를 확인합니다.")
    인자.add_argument("--종목", help="입력한 종목의 기록과 통계를 표시합니다.")
    인자.add_argument("--내보내기", action="store_true", help="통계를 CSV로 저장합니다.")
    옵션 = 인자.parse_args()

    설정 = config.설정()
    print("=== %s 분석 ===" % 설정["이름"])

    행들 = 읽기(설정["파일"])
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    결과 = 남김
    if 옵션.종목 is not None:
        결과 = 종목_찾기(남김, 옵션.종목)
        print(f"\n[종목 찾기] {옵션.종목.strip()} · {len(결과)}건")
        if not 결과:
            print("일치하는 기록이 없습니다.")
        for 날짜, 종목, 값 in 결과:
            print(f"{날짜}  {종목}  {값} {설정['단위']}")

    분석하고_출력하기(결과, 설정)

    if 옵션.내보내기:
        결과_내보내기(결과, "운동통계.csv")
        print("저장 완료: 운동통계.csv")


if __name__ == "__main__":
    main()
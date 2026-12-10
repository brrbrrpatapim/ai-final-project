"""저장소 최상위에서 python -m pytest -q 로 실행한다."""
import csv
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import config
import main


설정 = config.DOMAINS["운동기록"]


def 정제해보기(*시간들):
    행들 = [{"날짜": "2026-04-11", "종목": "요가", "시간": 시간} for 시간 in 시간들]
    return main.정제(행들, 설정)


class 운동기록테스트(unittest.TestCase):
    def test_01_기본_분과_단위(self):
        남김, _ = 정제해보기("68", " 55분 ", "1.7시간", "0.3시간")
        self.assertEqual([행[2] for 행 in 남김], [68, 55, 102, 18])

    def test_02_상한과_하한_포함(self):
        남김, _ = 정제해보기("0", "300", "300분", "5시간")
        self.assertEqual([행[2] for 행 in 남김], [0, 300, 300, 300])

    def test_03_범위_밖(self):
        남김, 버림 = 정제해보기("-1", "301분", "5.1시간", "-0.1시간")
        self.assertEqual(남김, [])
        self.assertEqual(버림["범위 밖"], 4)

    def test_04_빈칸(self):
        남김, 버림 = 정제해보기(None, "", "    ")
        self.assertEqual(남김, [])
        self.assertEqual(버림["수치가 비어 있음"], 3)

    def test_05_잘못된_표기(self):
        남김, 버림 = 정제해보기("삼십분", "10초", "30분분", "NaN시간", "시간", "1/2시간")
        self.assertEqual(남김, [])
        self.assertEqual(버림["숫자가 아님"], 6)

    def test_06_분_정밀도(self):
        남김, 버림 = 정제해보기("0.05시간", "0.01시간", "2.5분")
        self.assertEqual([행[2] for 행 in 남김], [3])
        self.assertEqual(버림["숫자가 아님"], 2)

    def test_07_파일_없음(self):
        with TemporaryDirectory() as 폴더:
            with self.assertRaises(FileNotFoundError):
                main.읽기(Path(폴더) / "없는파일.csv")

    def test_08_제목만_있는_CSV(self):
        with TemporaryDirectory() as 폴더:
            경로 = Path(폴더) / "빈.csv"
            경로.write_text("날짜,종목,시간\n", encoding="utf-8")
            self.assertEqual(main.읽기(경로), [])

    def test_09_빈_평균(self):
        화면 = io.StringIO()
        with redirect_stdout(화면):
            main.분석하고_출력하기([], 설정)
        self.assertIn("전체 평균: 분석할 행이 없습니다", 화면.getvalue())

    def test_10_다른_도메인_동작(self):
        행들 = [{"날짜": "2026-04-11", "과목": "역학", "시간": "55분"}]
        남김, 버림 = main.정제(행들, config.DOMAINS["공부시간"])
        self.assertEqual(남김, [])
        self.assertEqual(버림["숫자가 아님"], 1)

    def test_11_원본_CSV_행수와_총분(self):
        행들 = main.읽기(설정["파일"])
        남김, 버림 = main.정제(행들, 설정)
        self.assertEqual(len(행들), 98)
        self.assertEqual(len(남김), 94)
        self.assertEqual(sum(행[2] for 행 in 남김), 7004)
        self.assertEqual(버림, {"수치가 비어 있음": 4, "숫자가 아님": 0, "범위 밖": 0})

    def test_12_세_표와_평균(self):
        남김 = [("4월 1일", "헬스", 20), ("4월 2일", "헬스", 30), ("4월 2일", "수영", 40)]
        화면 = io.StringIO()
        with redirect_stdout(화면):
            main.분석하고_출력하기(남김, 설정)
        # 터미널 표의 간격을 지우고, 값과 순서를 함께 검사한다.
        실제 = [" ".join(줄.split()) for 줄 in 화면.getvalue().splitlines() if 줄.strip()]
        기대 = [
            "[분류별 합계]", "헬스 50 분", "수영 40 분",
            "[분류별 건수]", "헬스 2 건", "수영 1 건",
            "[분류별 최댓값]", "수영 40 분", "헬스 30 분", "전체 평균: 30.0 분",
        ]
        self.assertEqual(실제, 기대)

    def test_13_종목_일치와_순서(self):
        남김 = [("3월 1일", "헬스", 55), ("3월 2일", "수영", 90), ("3월 2일", "헬스", 60)]
        self.assertEqual(main.종목_찾기(남김, " 헬스 "), [남김[0], 남김[2]])

    def test_14_종목_없음(self):
        self.assertEqual(main.종목_찾기([("3월 1일", "헬스", 55)], "배구"), [])

    def test_15_집계를_CSV로_저장(self):
        남김 = [("3월 1일", "헬스", 55), ("3월 2일", "수영", 90), ("3월 3일", "헬스", 60)]
        with TemporaryDirectory() as 폴더:
            경로 = Path(폴더) / "운동통계.csv"
            main.결과_내보내기(남김, 경로)
            with 경로.open(encoding="utf-8-sig", newline="") as 파일:
                표 = list(csv.reader(파일))
        self.assertEqual(표, [
            ["종목", "합계(분)", "건수", "최댓값(분)"],
            ["헬스", "115", "2", "60"],
            ["수영", "90", "1", "90"],
        ])

    def test_16_빈_결과_내보내기(self):
        with TemporaryDirectory() as 폴더:
            경로 = Path(폴더) / "운동통계.csv"
            main.결과_내보내기([], 경로)
            with 경로.open(encoding="utf-8-sig", newline="") as 파일:
                self.assertEqual(list(csv.reader(파일)), [["종목", "합계(분)", "건수", "최댓값(분)"]])

import csv
import io
import json

import pytest

from hireburn.cli import main


def test_demo_runs(capsys, example, tmp_path):
    assert main(["demo", "--data", str(example), "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC" in out and "show-up rate" in out and "Human-pace queue" in out
    assert (tmp_path / "candidate-page.html").exists()


def test_funnel_json(capsys, example):
    assert main(["funnel", str(example / "funnel.csv"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert round(data["show_up_rate"], 3) == 0.818


def test_disclosure_strict(example):
    assert main(["disclosure", str(example / "disclosure.yaml"), "--strict"]) == 2


def test_bad_input_returns_1(tmp_path):
    f = tmp_path / "f.csv"
    f.write_text("stage,count\na,notanumber\n")
    assert main(["funnel", str(f)]) == 1


def test_outreach_pipeline(tmp_path, example, capsys):
    d, q = tmp_path / "d.json", tmp_path / "q.json"
    assert main(["outreach", "draft", str(example / "outreach.csv"), "--templates", str(example / "templates.yaml"), "-o", str(d)]) == 0
    assert main(["outreach", "plan", str(d), "--start", "2026-01-05T09:00", "--seed", "1", "-o", str(q)]) == 0
    assert len(json.loads(q.read_text())) == 8
    st = tmp_path / "state"
    assert main(["outreach", "stop", "--reason", "captcha", "--state", str(st)]) == 0
    assert main(["outreach", "run", str(q), "--drafts", str(d), "--state", str(st), "--no-wait"]) == 3


def test_funnel_csv_matches_json(capsys, example):
    path = str(example / "funnel.csv")
    assert main(["funnel", path, "--json"]) == 0
    stages = json.loads(capsys.readouterr().out)["stages"]
    assert main(["funnel", path, "--csv"]) == 0
    reader = csv.reader(io.StringIO(capsys.readouterr().out))
    columns = ["stage", "kind", "count", "compared_with", "conversion", "lost", "share_of_first"]
    assert next(reader) == columns
    expected = [
        ["" if stage[column] is None else str(stage[column]) for column in columns]
        for stage in stages
    ]
    assert any("" in row for row in expected)
    assert list(reader) == expected


def test_funnel_csv_quotes_stage(capsys, tmp_path):
    path = tmp_path / "funnel.csv"
    path.write_text(
        'stage,count,parent,role\n"Screen, ""round 1""",100,,\nnext,50,,\n',
        encoding="utf-8",
    )
    assert main(["funnel", str(path), "--csv"]) == 0
    output = capsys.readouterr().out
    assert '"Screen, ""round 1"""' in output
    rows = list(csv.DictReader(io.StringIO(output)))
    assert rows[0]["stage"] == 'Screen, "round 1"'
    assert rows[1]["stage"] == "next"


def test_funnel_csv_preserves_line_breaks(capsysbinary, tmp_path):
    path = tmp_path / "funnel.csv"
    path.write_bytes('stage,count\r\n"Entretien\r\nvidéo",10\r\n'.encode("utf-8"))
    assert main(["funnel", str(path), "--csv"]) == 0
    header, row = capsysbinary.readouterr().out.decode("utf-8").split("\r\n", 1)
    assert header.endswith("share_of_first")
    assert row == '"Entretien\r\nvidéo",main,10,,,,1.0\r\n'


def test_funnel_csv_and_json_are_mutually_exclusive(capsys, example):
    with pytest.raises(SystemExit) as exc:
        main(["funnel", str(example / "funnel.csv"), "--csv", "--json"])
    assert exc.value.code == 2
    assert capsys.readouterr().err

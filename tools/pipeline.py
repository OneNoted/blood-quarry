import csv
import io
import json
import subprocess
import tempfile
from pathlib import Path


def run(*args, data=b"", status=0):
    proc = subprocess.run(
        ["transfusion", "run", "--", *args],
        input=data,
        capture_output=True,
        timeout=15,
    )
    if proc.returncode != status or (status and (not proc.stderr or proc.stdout)):
        raise AssertionError((args, status, proc.returncode, proc.stderr[:150]))
    return proc.stdout


def main():
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["id", "note", "units"])
    writer.writerow([1, 'a,"quoted"\nline', None])
    writer.writerow([2, "Å" * 40000, -5])
    data = stream.getvalue().encode()
    expected = [
        {"id": 1, "note": 'a,"quoted"\nline', "units": None},
        {"id": 2, "note": "Å" * 40000, "units": -5},
    ]
    sql = "select * from t"
    actual = run("--json", sql, "-", data=data)
    lines = run("--jsonl", sql, "-", data=data)
    if json.loads(actual) != expected or [json.loads(line) for line in lines.splitlines()] != expected:
        raise AssertionError("typed pipeline lost a cell")
    run("--json", "select id,id from t", "-", data=data, status=2)
    run("normalize", "-", data=b"bad,utf-8\xff", status=2)
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "pipeline.qdb"
        run("import", path, "t", "-", data=data)
        run("file", path, "-", data=b"create index idx on t(id)")
        if run("json", path, sql) != actual:
            raise AssertionError("stored and streaming JSON differ")
        bad = "x'); delete from t; --"
        run("--params", f"{bad},2", "db", path, "update t set note=? where id=?")
        result = run("--params", "2", "json", path, "select note from t where id=?")
        if json.loads(result) != [{"note": bad}]:
            raise AssertionError("parameter changed")
        run("--params", "2", "db", path, "delete from t", status=2)
        if run("read", path, "select count(*) as n from t") != b"n\n2\n":
            raise AssertionError("failed command committed")
        sql = "update t set units=7 where id=2;select units from t"
        with open("/dev/full", "wb") as target:
            proc = subprocess.run(
                ["transfusion", "run", "--", "db", path, sql],
                stdout=target,
                stderr=subprocess.PIPE,
                timeout=15,
            )
        if proc.returncode != 1 or b"stdout write failed" not in proc.stderr:
            raise AssertionError(("stdout error lost", proc))
        if run("read", path, "select units from t where id=2") != b"units\n7\n":
            raise AssertionError("post-commit stdout failure changed the outcome")
    print("Verified multi-buffer UTF-8 input, JSON formats, argument binding and rejected writes")


if __name__ == "__main__":
    main()

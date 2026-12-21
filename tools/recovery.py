import csv
import errno
import fcntl
import os
import resource
import signal
import subprocess
import tempfile
import time
import zlib
from pathlib import Path


def command(*args):
    return ["transfusion", "run", "--", *args]


def run(*args):
    return subprocess.check_output(command(*args), timeout=10)


def connect_fifo(path, process):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            return os.open(path, os.O_WRONLY | os.O_NONBLOCK)
        except OSError as exc:
            if exc.errno != errno.ENXIO or process.poll() is not None:
                raise
            time.sleep(0.01)
    raise TimeoutError("writer did not open import stream")


def expect_blocked(process):
    try:
        process.wait(timeout=0.15)
    except subprocess.TimeoutExpired:
        return
    raise AssertionError("a second writer bypassed the held lock")


def concurrent(path, interrupt):
    fifo = path.with_suffix(".fifo")
    os.mkfifo(fifo)
    first = subprocess.Popen(command("import", path, "t", fifo), stdout=subprocess.PIPE)
    second = None
    stream = None
    try:
        stream = connect_fifo(fifo, first)
        os.write(stream, b"id,n\n2,10\n")
        with open(f"{path}.lock", "rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                raise AssertionError("no kernel lock while importing")
        if run("read", path, "select * from t") != b"id,n\n1,0\n":
            raise AssertionError("reader saw uncommitted changes")
        second = subprocess.Popen(command("db", path, "update t set n=n+1"))
        expect_blocked(second)
        if interrupt:
            first.kill()
            first.wait(timeout=5)
        else:
            os.close(stream)
            stream = None
            if first.wait(timeout=5) != 0:
                raise AssertionError("first writer failed")
        if second.wait(timeout=5) != 0:
            raise AssertionError("waiting writer failed")
        expected = b"id,n\n1,1\n" + (b"" if interrupt else b"2,11\n")
        if run("read", path, "select * from t") != expected:
            raise AssertionError("lost update or partial publication")
    finally:
        if stream is not None:
            os.close(stream)
        for process in [first, second]:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)


def cap_output_size():
    resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))


def partial_write(path):
    before = path.read_bytes()
    source = path.with_suffix(".csv")
    source.write_text("id,n\n2," + "x" * 32768 + "\n")
    proc = subprocess.run(
        command("import", path, "t", source),
        preexec_fn=cap_output_size,
        timeout=10,
        capture_output=True,
    )
    fragments = list(path.parent.glob(f"{path.name}.pending.*"))
    if proc.returncode != -signal.SIGXFSZ or [p.stat().st_size for p in fragments] != [4096]:
        raise AssertionError(("stage was not interrupted at 4096 bytes", proc))
    if path.read_bytes() != before:
        raise AssertionError("partial stage replaced committed data")
    run("db", path, "insert into t values(2,42)")
    if run("read", path, "select * from t where id=2") != b"id,n\n2,42\n":
        raise AssertionError("reopen after short write failed")


def verify_pages(root):
    path = root / "large.qdb"
    source = root / "large.csv"
    with source.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["id", "body"])
        writer.writerow([1, 'a,å"\n' * 12000])
    run("import", path, "notes", source)
    data = path.read_bytes()
    header, payload = data.split(b"\n", 1)
    format_name, version, page_size, size, *checksums = header.split(b",")
    if (format_name, version, page_size, int(size)) != (b"quarry-pages", b"1", b"4096", len(payload)):
        raise AssertionError("invalid page manifest")
    pages = list(csv.DictReader(run("pages", path).decode().splitlines()))
    if len(pages) != len(checksums) or len(pages) < 16:
        raise AssertionError("unexpected page count")
    for number, (page, checksum) in enumerate(zip(pages, checksums), 1):
        start = int(page["file_offset"])
        block = data[start:start + int(page["bytes"])]
        if zlib.adler32(block) != int(checksum) or int(checksum) != int(page["adler32"]):
            raise AssertionError(("incorrect checksum", number))
    for page in [pages[0], pages[len(pages) // 2], pages[-1]]:
        offset = int(page["file_offset"]) + int(page["bytes"]) - 1
        damaged = bytearray(data)
        damaged[offset] ^= 1
        path.write_bytes(damaged)
        result = subprocess.run(command("integrity", path), capture_output=True, timeout=10)
        if result.returncode != 2 or f"page {page['page']}".encode() not in result.stderr:
            raise AssertionError(("wrong damage location", page, result))
    path.write_bytes(payload)
    run("upgrade", path)
    if path.read_bytes() != data or Path(f"{path}.legacy").read_bytes() != payload:
        raise AssertionError("upgrade failed to preserve the original")
    print(f"Verified {len(pages)} pages, corruption detection and upgrade")


def main():
    with tempfile.TemporaryDirectory() as root:
        verify_pages(Path(root))
        for name in ["serialize", "interrupt", "partial"]:
            path = Path(root) / f"{name}.qdb"
            run("db", path, "create table t(id integer primary key,n any);insert into t values(1,0)")
            if name == "partial":
                partial_write(path)
            else:
                concurrent(path, name == "interrupt")
            print(f"Passed {name}")


if __name__ == "__main__":
    main()

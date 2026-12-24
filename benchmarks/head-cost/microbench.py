"""Time synthetic BF16 transfer only. No model, Metal dispatch or MLX."""

import json
import os
from pathlib import Path
import stat
import statistics
import tempfile
from time import perf_counter_ns as clock


def trial(path, data, chunk):
    start = clock()
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600), "rb"
    ) as src:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                info = os.fstat(fd)
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.geteuid()
                    or info.st_nlink != 1
                    or info.st_mode & 0o077
                    or info.st_size
                ):
                    raise RuntimeError("invalid file")
                view = memoryview(data)
                for offset in range(0, len(view), chunk):
                    part = view[offset : offset + chunk]
                    if os.pwrite(fd, part, offset) != len(part):
                        raise RuntimeError("short write")
            finally:
                os.close(fd)
            written = clock()
            raw = src.read()
            read = clock()
        finally:
            path.unlink()
    end = clock()
    if raw != data:
        raise RuntimeError("transfer mismatch")
    return [(written - start) / 1e6, (read - written) / 1e6, (end - start) / 1e6]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for n in (128, 512, 1024, 4096):
            data = b"\x80\x3f" * (n * 2048)
            for rows in (n, 1):
                path = Path(tmp) / "capture"
                trial(path, data, rows * 4096)
                runs = [trial(path, data, rows * 4096) for _ in range(11)]
                print(
                    json.dumps(
                        dict(
                            tokens=n,
                            rows_per_write=rows,
                            median_ms=list(map(statistics.median, zip(*runs))),
                            samples_ms=runs,
                        )
                    )
                )

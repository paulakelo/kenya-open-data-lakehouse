import os
import shutil
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def staged_dir(final_dir: Path) -> Iterator[Path]:
    """Yield a temp directory; publish it at final_dir only if the block succeeds.

    The temp dir lives next to final_dir (same filesystem), so os.rename is atomic:
    readers see either no run directory or a complete one, never a partial one.
    """
    final_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = final_dir.parent / f".tmp-{uuid.uuid4().hex}"
    tmp.mkdir()
    try:
        yield tmp
        for path in tmp.iterdir():  # flush file contents to disk before publishing
            with path.open("rb") as fh:
                os.fsync(fh.fileno())
        os.rename(tmp, final_dir)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise

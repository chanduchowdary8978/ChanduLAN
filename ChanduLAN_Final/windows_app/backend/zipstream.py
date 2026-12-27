import os, zipfile
from pathlib import Path
from urllib.parse import quote
from starlette.concurrency import iterate_in_threadpool
from starlette.responses import Response
from .discovery import is_link
from .logs import log


class _Sink:
    """Unseekable target: zipfile then writes sizes after each entry."""
    def __init__(self):
        self.buffer = bytearray()

    def write(self, data):
        self.buffer += data
        return len(data)

    def flush(self):
        pass

    def take(self):
        data = bytes(self.buffer)
        self.buffer.clear()
        return data


def zip_chunks(config, sid, rel):
    root = config.resolve(sid)
    folder = config.resolve(sid, rel)
    sink = _Sink()
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_STORED) as archive:
        for base, dirs, names in os.walk(folder):
            dirs[:] = [d for d in dirs if not is_link(os.path.join(base, d))]
            for name in names:
                full = Path(base) / name
                try:
                    safe = config.resolve(sid, str(full.relative_to(root)))
                    info = zipfile.ZipInfo.from_file(
                        safe, full.relative_to(folder), strict_timestamps=False)
                    source = open(safe, "rb")
                except OSError:
                    log.warning("ZIP skipped an unreadable or restricted file")
                    continue
                with source, archive.open(info, "w", force_zip64=True) as target:
                    while chunk := source.read(256 * 1024):
                        target.write(chunk)
                        yield sink.take()
                yield sink.take()
    yield sink.take()


class ZipResponse(Response):
    def __init__(self, chunks, filename):
        self.chunks, self.status_code, self.background = chunks, 200, None
        self.raw_headers = [
            (b"content-type", b"application/zip"),
            (b"content-disposition", f"attachment; filename*=UTF-8''{quote(filename)}".encode())]

    async def __call__(self, scope, receive, send):
        try:
            await send({"type": "http.response.start", "status": 200, "headers": self.raw_headers})
            async for chunk in iterate_in_threadpool(self.chunks):
                if chunk:
                    await send({"type": "http.response.body", "body": chunk, "more_body": True})
            await send({"type": "http.response.body", "body": b"", "more_body": False})
        finally:
            try:
                self.chunks.close()
            except (OSError, ValueError, RuntimeError):
                pass

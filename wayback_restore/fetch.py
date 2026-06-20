"""Build raw-snapshot URLs and fetch them politely with retry."""
import time

RETRY_STATUS = {429, 503}


def wayback_raw_url(timestamp, original):
    return f"https://web.archive.org/web/{timestamp}id_/{original}"


def fetch(url, session, delay=0.75, max_retries=5, sleep=time.sleep):
    backoff = delay if delay > 0 else 0.1
    last = None
    for _ in range(max_retries):
        resp = session.get(url, timeout=120)
        last = resp
        if resp.status_code in RETRY_STATUS:
            sleep(backoff)
            backoff *= 2
            continue
        resp.raise_for_status()
        sleep(delay)
        return resp.content
    raise RuntimeError(
        f"exhausted {max_retries} retries for {url} (last status: {last.status_code})")

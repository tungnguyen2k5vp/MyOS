"""Bounded federation and request generations; no search content is retained."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
import threading
import time


def search_filters(values):
    allowed = {"project_id", "entity_type", "source", "tag", "status", "after", "before"}
    if set(values) - allowed or any(not isinstance(v, str) or len(v) > 100 for v in values.values()):
        raise ValueError("Bộ lọc tìm kiếm không hợp lệ.")
    result = {k: v for k, v in values.items() if v}
    if result.get("source", "core") not in {"core", "knowledge", "career"}:
        raise ValueError("Nguồn tìm kiếm không được hỗ trợ.")
    if result.get("entity_type") and result["entity_type"] not in {"project", "productivity", "note", "project_note", "todo", "bookmark", "prompt", "snippet", "run", "repository", "education_source", "document", "job", "profile", "history"}:
        raise ValueError("Loại đối tượng không được hỗ trợ.")
    for key in ("after", "before"):
        if key in result:
            result[key] = date.fromisoformat(result[key]).isoformat()
    if result.get("after", "0001-01-01") > result.get("before", "9999-12-31"):
        raise ValueError("Khoảng ngày không hợp lệ.")
    return result


def matches(item, filters):
    for key in ("project_id", "status", "source"):
        if filters.get(key) and item.get(key, "core" if key == "source" else None) != filters[key]:
            return False
    if filters.get("entity_type") and filters["entity_type"] not in {item["kind"], item.get("entity_type")}:
        return False
    if filters.get("tag") and filters["tag"].casefold() not in {str(t).casefold() for t in item.get("tags", [])}:
        return False
    stamp = (item.get("updated_at") or item.get("created_at") or "")[:10]
    if filters.get("after") and stamp < filters["after"] or filters.get("before") and (not stamp or stamp > filters["before"]):
        return False
    return True


class SearchControl:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="federated-search")
        self.slots = threading.BoundedSemaphore(2)
        self.lock = threading.Lock()

    def begin(self, session, channel, generation):
        if channel not in {"global", "palette"} or type(generation) is not int or not 0 <= generation <= 2**53:
            raise ValueError("Search channel/generation không hợp lệ.")
        with self.lock:
            state = session.setdefault("search_generations", {})
            previous = state.get(channel)
            if previous and generation <= previous[0]:
                stale = threading.Event()
                stale.set()
                return stale
            if previous:
                previous[1].set()
            event = threading.Event()
            state[channel] = (generation, event)
            return event

    def federate(self, items, query, adapter, cancelled):
        futures, responses = {}, []
        for item in items:
            if cancelled.is_set():
                break
            if not self.slots.acquire(blocking=False):
                responses.append((item, {"state": "BUSY", "data": None, "error": "Nguồn đang xử lý truy vấn trước. Thử lại sau vài giây."}))
                continue
            def work(source=item):
                try:
                    if cancelled.is_set():
                        return {"state": "CANCELLED", "data": None, "error": None}
                    return adapter.search(source["id"], query, 10, cancelled=cancelled)
                finally:
                    self.slots.release()
            try:
                futures[self.pool.submit(work)] = item
            except RuntimeError:
                self.slots.release()
        deadline = time.monotonic() + 7
        pending = set(futures)
        while pending and not cancelled.is_set() and time.monotonic() < deadline:
            done, pending = wait(pending, timeout=.05)
            for future in done:
                try:
                    result = future.result()
                except Exception:
                    result = {"state": "UNAVAILABLE", "data": None, "error": "Nguồn chưa phản hồi đúng contract."}
                responses.append((futures[future], result))
        for future in pending:
            responses.append((futures[future], {"state": "CANCELLED" if cancelled.is_set() else "TIMEOUT", "data": None, "error": "Kết quả nguồn cũ đã được bỏ qua."}))
        return [] if cancelled.is_set() else responses

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

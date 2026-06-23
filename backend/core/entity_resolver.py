import difflib
import time
from typing import Optional, Dict, List, Tuple

from backend.models.schemas import SessionLocal, College, Major, Batch

# ── Category normalization ──

CATEGORY_MAP = {
    "文史": "文史", "历史类": "文史", "历史": "文史", "文科": "文史",
    "理工": "理工", "物理类": "理工", "物理": "理工", "理科": "理工",
    "体育": "体育", "体育类": "体育",
    "艺术": "艺术", "艺术类": "艺术", "美术": "艺术", "美术类": "艺术",
    "综合": "综合", "综合类": "综合", "不分文理": "综合", "3+3": "综合",
}

def normalize_category(raw: str) -> str:
    return CATEGORY_MAP.get(raw.strip(), raw.strip())


# ── LRU cache helpers ──

class _TimedCache:
    def __init__(self, ttl: int = 300):
        self._ttl = ttl
        self._data: dict = {}
        self._ts: dict = {}

    def get(self, key):
        ts = self._ts.get(key)
        if ts is not None and time.monotonic() - ts < self._ttl:
            return self._data.get(key)
        return None

    def set(self, key, value):
        self._data[key] = value
        self._ts[key] = time.monotonic()

    def clear(self):
        self._data.clear()
        self._ts.clear()


# ── Fuzzy match helper ──

def _best_match(name: str, candidates: Dict[str, int]) -> Optional[Tuple[str, int]]:
    if not candidates:
        return None
    name_lower = name.strip().lower()
    exact = candidates.get(name.strip())
    if exact is not None:
        return (name.strip(), exact)
    for candidate, cid in candidates.items():
        if candidate.lower() == name_lower:
            return (candidate, cid)
    matched = difflib.get_close_matches(name_lower, [k.lower() for k in candidates], n=1, cutoff=0.6)
    if matched:
        for candidate, cid in candidates.items():
            if candidate.lower() == matched[0]:
                return (candidate, cid)
    for candidate, cid in candidates.items():
        cl = candidate.lower()
        if len(name_lower) >= 4 and (cl.startswith(name_lower) or name_lower.startswith(cl)):
            return (candidate, cid)
    return None


class EntityResolver:
    def __init__(self, ttl: int = 300):
        self._colleges_cache = _TimedCache(ttl)
        self._majors_cache = _TimedCache(ttl)
        self._batches_cache = _TimedCache(ttl)

    def _load_colleges(self) -> Dict[str, int]:
        cached = self._colleges_cache.get("all")
        if cached is not None:
            return cached
        db = SessionLocal()
        try:
            rows = db.query(College).all()
            result = {r.name: r.id for r in rows}
            for r in rows:
                if r.code:
                    result[r.code] = r.id
            self._colleges_cache.set("all", result)
            return result
        finally:
            db.close()

    def _load_majors(self) -> Dict[str, int]:
        cached = self._majors_cache.get("all")
        if cached is not None:
            return cached
        db = SessionLocal()
        try:
            rows = db.query(Major).all()
            result = {r.name: r.id for r in rows}
            for r in rows:
                if r.code:
                    result[r.code] = r.id
            self._majors_cache.set("all", result)
            return result
        finally:
            db.close()

    def _load_batches(self) -> Dict[str, int]:
        cached = self._batches_cache.get("all")
        if cached is not None:
            return cached
        db = SessionLocal()
        try:
            rows = db.query(Batch).all()
            result = {r.name: r.id for r in rows}
            for r in rows:
                if r.code:
                    result[r.code] = r.id
            self._batches_cache.set("all", result)
            return result
        finally:
            db.close()

    def resolve_college(self, name: str) -> Optional[int]:
        candidates = self._load_colleges()
        match = _best_match(name, candidates)
        return match[1] if match else None

    def resolve_major(self, name: str) -> Optional[int]:
        candidates = self._load_majors()
        match = _best_match(name, candidates)
        return match[1] if match else None

    def resolve_batch(self, name: str) -> Optional[int]:
        candidates = self._load_batches()
        match = _best_match(name, candidates)
        return match[1] if match else None

    def resolve_college_multi(self, *names: str) -> Dict[str, Optional[int]]:
        candidates = self._load_colleges()
        return {n: (m[1] if (m := _best_match(n, candidates)) else None) for n in names}

    def resolve_major_multi(self, *names: str) -> Dict[str, Optional[int]]:
        candidates = self._load_majors()
        return {n: (m[1] if (m := _best_match(n, candidates)) else None) for n in names}

    def resolve_batch_multi(self, *names: str) -> Dict[str, Optional[int]]:
        candidates = self._load_batches()
        return {n: (m[1] if (m := _best_match(n, candidates)) else None) for n in names}

    def clear_cache(self):
        self._colleges_cache.clear()
        self._majors_cache.clear()
        self._batches_cache.clear()


_global_resolver: Optional[EntityResolver] = None

def get_resolver() -> EntityResolver:
    global _global_resolver
    if _global_resolver is None:
        _global_resolver = EntityResolver()
    return _global_resolver

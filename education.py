"""Read-only education inventory; counts describe files, never publication readiness."""
import json
import stat
from pathlib import Path


def _file(workspace: Path, relative: str) -> Path:
    root = workspace.resolve(strict=True)
    candidate = root / relative
    candidate.relative_to(root)
    for part in candidate.relative_to(root).parts:
        root = root / part
        info = root.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Không đọc symlink/junction")
    if not candidate.is_file() or candidate.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Tệp không hợp lệ hoặc vượt 16 MiB")
    return candidate


def overview(workspace: Path) -> dict:
    workspace = Path(workspace).resolve(strict=True)
    result = {"apps": [], "sources": [], "warnings": []}
    for name, evidence, capabilities in (
        ("EnglishFlow", "src/model.ts", ["open-app", "static-learning-content"]),
        ("HocTiengTrungApp", "src/db/schema.ts", ["open-app", "local-first-vocabulary"]),
        ("LuyenThiHSK", "shared/hsk-bank.mjs", ["open-app", "HSK_SERVER_V1-import-review"]),
    ):
        try:
            source = _file(workspace, name + "/" + evidence)
            result["apps"].append({"name": name, "root": str(workspace / name),
                                   "capabilities": capabilities, "source_ref": str(source)})
        except (OSError, ValueError) as error:
            result["warnings"].append(f"{name}: {error}")
    for name, relative, key, rights in (
        ("EnglishFlow IELTS", "EnglishFlow/public/content/ielts-tests.json", "tests", "CC BY 4.0 theo nguồn; audio có ghi công riêng"),
        ("EnglishFlow từ vựng", "EnglishFlow/public/content/vocabulary-expansion.json", "words", "CC BY-SA 4.0 và nội dung tự biên soạn; xem metadata từng mục"),
        ("4Chinese từ vựng", "HocTiengTrungApp/src/data/hsk-vocabulary.json", None, "MIT + CC BY-SA 4.0; DATA_LICENSES.md"),
        ("HSK từ vựng", "LuyenThiHSK/public/data/fourchinese/words.json", None, "Xem notices nguồn; chưa kiểm quyền từng mục"),
        ("MandarinZone danh mục", "HSK4-MandarinZone-Data/data/index.json", None, "CC BY-NC-SA 4.0; không qua gate commercialAllowed"),
    ):
        try:
            source = _file(workspace, relative)
            value = json.loads(source.read_text(encoding="utf-8-sig"))
            entries = value[key] if key else value
            if not isinstance(entries, list):
                raise ValueError("Schema nguồn không phải danh sách")
            result["sources"].append({"name": name, "path": str(source), "format": "json",
                                      "count": len(entries), "rights": rights})
        except (OSError, ValueError, KeyError, TypeError) as error:
            result["warnings"].append(f"{name}: {error}")
    result["warnings"].append("Số lượng phần tử tệp, không phải số đã duyệt. API/app cần kiểm tra riêng; không đọc DB người học.")
    return result


from education_store import Education


if __name__ == "__main__":
    # Retained runnable check on known source schemas; no fixture writes or cleanup.
    result = overview(Path(__file__).resolve().parent.parent)
    assert all(isinstance(source["count"], int) and source["count"] >= 0 for source in result["sources"])
    assert len({app["root"] for app in result["apps"]}) == len(result["apps"])
    print(json.dumps(result, ensure_ascii=False, indent=2))

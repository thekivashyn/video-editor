"""Select Studio Originals first, then verified CC0 effects and graphics."""
import argparse
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "assets" / "studio"


@lru_cache(maxsize=1)
def _catalog():
    import library

    data = library.catalog_data(ROOT)
    items = {item["id"]: item for item in data["entries"]}
    for key, item in library.catalog().items():
        if item["kind"] in ("sfx", "ambience", "graphic") and library.state(item) == "cc0":
            items.setdefault(key, {**item, "channels": []})
    return items


def _resolved(item):
    if "path" in item:
        import library
        library.asset(item["id"], (item["kind"],))
        return item
    path = ROOT / item["file"]
    if not path.is_file():
        raise ValueError(f"Thiếu asset trong kho studio: {path}")
    return {**item, "path": path}


def get_asset(asset_id):
    """Return one exact asset, or None for an unknown id."""
    item = _catalog().get(asset_id)
    return _resolved(item) if item else None


def select_asset(kind, tags, *, channel=None, purpose=None, exclude=(), variant=None):
    """Prefer tag count, then channel. An optional stable key breaks equal-score ties."""
    if not isinstance(tags, (list, tuple, set)) or not tags or any(
            not isinstance(tag,str) or not tag.strip() for tag in tags):
        raise ValueError("asset_tags cần danh sách tag có nội dung.")
    wanted = {tag.strip().casefold() for tag in tags}
    if variant is not None and (not isinstance(variant, str) or not variant.strip()):
        raise ValueError("variant cần tên tập hoặc cảnh có nội dung.")
    best, best_score = None, ()
    for item in _catalog().values():
        if item["kind"] != kind or item["id"] in exclude:
            continue
        if purpose and purpose not in item.get("purposes", []):
            continue
        matches = wanted.intersection(item["tags"])
        if matches:
            score = ("path" not in item, len(matches), int(channel in item["channels"]))
            if variant is not None:
                digest = sha256(f"{variant}\0{item['id']}".encode()).digest()
                score += (digest,)
            if score > best_score:
                best, best_score = item, score
    return _resolved(best) if best else None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tìm asset có sẵn trong workspace theo tag.")
    parser.add_argument("kind", choices=["music","sfx","ambience","graphic","texture"])
    parser.add_argument("tags", nargs="+")
    parser.add_argument("--channel")
    parser.add_argument("--purpose", choices=["detail","reveal","transition"])
    parser.add_argument("--variant", help="Tên tập hoặc cảnh để chọn ổn định khi nhiều asset cùng điểm.")
    args = parser.parse_args()
    match = select_asset(args.kind, args.tags, channel=args.channel, purpose=args.purpose, variant=args.variant)
    if match:
        print(match["path"])
        print(match["use"])
    else:
        parser.exit(1,"Không có asset phù hợp với tag và mục đích này.\n")

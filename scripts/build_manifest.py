#!/usr/bin/env python3
"""Scan posts/ directory and build manifest.json for Jotpress."""

import json
import os
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"
CATEGORIES_FILE = POSTS_DIR / "categories.json"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
DEFAULT_CATEGORY_LABELS = {
    "01-parenting": "育兒筆記",
    "02-meetings": "會議紀錄",
    "03-notes": "知識整理",
}


class PostMetaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title_parts = []
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower == "title":
            self.in_title = True
        elif tag_lower == "meta":
            attr_dict = {k.lower(): v for k, v in attrs if k}
            name = (attr_dict.get("name") or "").strip().lower()
            content = (attr_dict.get("content") or "").strip()
            if name.startswith("post:") and content:
                self.meta[name[5:]] = content

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self):
        return "".join(self.title_parts).strip()


def load_category_labels() -> dict:
    labels = dict(DEFAULT_CATEGORY_LABELS)
    if CATEGORIES_FILE.is_file():
        try:
            data = json.loads(CATEGORIES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(k, str) and isinstance(v, str) and v.strip():
                        labels[k.strip()] = v.strip()
        except Exception:
            pass
    return labels


def clean_category_slug(folder_name: str) -> str:
    return re.sub(r"^\d+[-_\s]*", "", folder_name).strip().lower() or folder_name.lower()


def resolve_category_name(folder_name: str, labels: dict) -> str:
    if folder_name in labels:
        return labels[folder_name]
    slug = clean_category_slug(folder_name)
    if slug in labels:
        return labels[slug]
    return re.sub(r"^\d+[-_\s]*", "", folder_name).strip() or folder_name


def extract_date_from_folder(folder_name: str) -> str:
    m = re.match(r"^(\d{8})(?:[-_\s]|$)", folder_name)
    if m:
        return m.group(1)
    m_dash = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[-_\s]|$)", folder_name)
    if m_dash:
        return "".join(m_dash.groups())
    return ""


def normalize_date(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    return digits[:8] if len(digits) >= 8 else ""


def clean_card_title(filename: str) -> str:
    stem = Path(filename).stem
    return re.sub(r"[_]+", " ", stem).strip()


def encode_rel_path(rel_posix: str) -> str:
    return "/".join(quote(part, safe="") for part in rel_posix.split("/"))


def build_manifest(output_path: Path):
    categories = []
    posts = []
    all_cards = []
    category_labels = load_category_labels()

    if POSTS_DIR.exists():
        cat_dirs = sorted(
            [p for p in POSTS_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")],
            key=lambda p: p.name,
        )

        for cat_dir in cat_dirs:
            cat_id = cat_dir.name
            cat_slug = clean_category_slug(cat_dir.name)
            cat_name = resolve_category_name(cat_dir.name, category_labels)
            cat_post_count = 0

            post_dirs = sorted(
                [p for p in cat_dir.iterdir() if p.is_dir() and not p.name.startswith(".")],
                key=lambda p: p.name,
                reverse=True,
            )

            for post_dir in post_dirs:
                index_file = post_dir / "index.html"
                if not index_file.is_file():
                    continue

                html_text = index_file.read_text(encoding="utf-8", errors="replace")
                parser = PostMetaParser()
                parser.feed(html_text)

                date_str = normalize_date(parser.meta.get("date", "")) or extract_date_from_folder(post_dir.name)
                title = parser.title or re.sub(r"^\d{8}[-_\s]*", "", post_dir.name) or post_dir.name
                summary = parser.meta.get("summary", "")
                post_type = parser.meta.get("type", "筆記")
                tags = [t.strip() for t in re.split(r"[,，、]", parser.meta.get("tags", "")) if t.strip()]

                rel_dir = f"posts/{cat_dir.name}/{post_dir.name}"
                rel_html = f"{rel_dir}/index.html"
                route = f"{cat_slug}/{post_dir.name}"

                # Scan cards/ subfolder
                cards = []
                cards_dir = post_dir / "cards"
                if cards_dir.is_dir():
                    card_files = sorted(
                        [
                            c for c in cards_dir.iterdir()
                            if c.is_file() and c.suffix.lower() in IMAGE_EXTS and not c.name.startswith(".")
                        ],
                        key=lambda c: c.name,
                    )
                    for idx, card_file in enumerate(card_files, start=1):
                        card_rel = f"{rel_dir}/cards/{card_file.name}"
                        card_item = {
                            "index": idx,
                            "filename": card_file.name,
                            "title": clean_card_title(card_file.name),
                            "path": card_rel,
                            "url": encode_rel_path(card_rel),
                            "postId": rel_dir,
                            "postRoute": route,
                            "postTitle": title,
                            "categoryId": cat_id,
                            "categorySlug": cat_slug,
                            "category": cat_name,
                            "date": date_str,
                            "tags": tags,
                        }
                        cards.append(card_item)
                        all_cards.append(card_item)

                post_item = {
                    "id": rel_dir,
                    "route": route,
                    "slug": post_dir.name,
                    "categoryId": cat_id,
                    "categorySlug": cat_slug,
                    "category": cat_name,
                    "title": title,
                    "date": date_str,
                    "summary": summary,
                    "tags": tags,
                    "type": post_type,
                    "path": rel_html,
                    "url": encode_rel_path(rel_html),
                    "cardCount": len(cards),
                    "cards": cards,
                }
                posts.append(post_item)
                cat_post_count += 1

            categories.append({
                "id": cat_id,
                "slug": cat_slug,
                "name": cat_name,
                "count": cat_post_count,
            })

    # Sort posts newest first by date, then folder slug
    posts.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    all_cards.sort(key=lambda x: (x["date"], x["postId"], x["index"]), reverse=True)

    manifest = {
        "siteTitle": "Jotpress",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {
            "categories": len(categories),
            "posts": len(posts),
            "cards": len(all_cards),
        },
        "categories": categories,
        "posts": posts,
        "cards": all_cards,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {output_path}: {len(categories)} categories, {len(posts)} posts, {len(all_cards)} cards.")


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "manifest.json"
    build_manifest(out)

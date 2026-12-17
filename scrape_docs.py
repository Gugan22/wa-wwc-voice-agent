"""Scrape and download core WA Working with Children Check resources from wa.gov.au.

Downloads PDF and DOCX files from the four core sections:
  1. Application process factsheets, guides and forms
  2. Categories of child-related work factsheets
  3. Exemption factsheets
  4. Sector factsheets

Also writes a full `catalog.json` containing metadata and official download URLs
for all resources listed on the page so the voice agent can cite and link any document.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from config import settings

BASE_ORIGIN = "https://www.wa.gov.au"

CORE_SECTIONS = {
    "Application process factsheets, guides and forms",
    "Categories of child-related work factsheets",
    "Exemption factsheets",
    "Sector factsheets",
}

ALL_DOC_SECTIONS = CORE_SECTIONS | {
    "Compliance factsheets",
    "Organisation resources and templates",
    "Policies, strategies and frameworks",
    "Screening process factsheets",
    "WWC Check bulletins",
}

CODE_PATTERN = re.compile(r"\b((?:APP|CAT|CRW|COM|ORG|OFF|NEG|GEN)\s*\d{2})\b", re.IGNORECASE)
SIZE_SUFFIX_PATTERN = re.compile(r"\s*\((?:PDF|DOCX|XLSX|DOC|XLS)[^)]*\)\s*$", re.IGNORECASE)


def extract_doc_code(title: str) -> str:
    match = CODE_PATTERN.search(title)
    if match:
        return re.sub(r"\s+", "", match.group(1).upper())
    return ""


def clean_title(raw_title: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw_title).strip()
    return SIZE_SUFFIX_PATTERN.sub("", cleaned).strip()


def sanitize_filename(url: str) -> str:
    name = Path(urlparse(url).path).name
    return re.sub(r"[^a-zA-Z0-9._-]", "_", name)


def parse_resource_page(html: str) -> list[dict]:
    """Parse WA.gov.au WWC resources page into structured document entries."""
    soup = BeautifulSoup(html, "html.parser")
    entries: list[dict] = []
    seen_urls: set[str] = set()
    current_section: str | None = None

    for el in soup.find_all(["h2", "a"]):
        if el.name == "h2":
            heading_text = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
            current_section = heading_text if heading_text in ALL_DOC_SECTIONS else None
            continue

        if not current_section or not el.has_attr("href"):
            continue

        href = el["href"].strip()
        full_url = urljoin(BASE_ORIGIN, href)
        lower_path = urlparse(full_url).path.lower()
        if not (
            lower_path.endswith(".pdf")
            or lower_path.endswith(".docx")
            or lower_path.endswith(".xlsx")
        ):
            continue
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        raw_label = el.get_text(" ", strip=True)
        title = clean_title(raw_label)
        ext = Path(lower_path).suffix.lstrip(".")
        filename = sanitize_filename(full_url)
        is_core = current_section in CORE_SECTIONS and ext in {"pdf", "docx"}

        entries.append(
            {
                "code": extract_doc_code(title),
                "title": title,
                "section": current_section,
                "file_type": ext,
                "filename": filename,
                "url": full_url,
                "is_core": is_core,
                "downloaded": False,
            }
        )

    return entries


async def download_file(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    entry: dict,
    docs_dir: Path,
) -> bool:
    target = docs_dir / entry["filename"]
    if target.exists() and target.stat().st_size > 0:
        entry["downloaded"] = True
        return True

    async with sem:
        try:
            resp = await client.get(entry["url"], follow_redirects=True, timeout=40.0)
            resp.raise_for_status()
            target.write_bytes(resp.content)
            entry["downloaded"] = True
            return True
        except Exception as exc:
            print(f"[WARN] Failed to download {entry['title']} ({entry['url']}): {exc}")
            return False


async def run_scrape(include_all: bool = False) -> list[dict]:
    docs_dir = Path(settings.docs_dir)
    docs_dir.mkdir(parents=True, exist_ok=True)

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
    }

    async with httpx.AsyncClient(headers=headers) as client:
        print(f"Fetching resource index: {settings.source_url}")
        resp = await client.get(settings.source_url, follow_redirects=True, timeout=30.0)
        resp.raise_for_status()

        entries = parse_resource_page(resp.text)
        to_download = [
            e for e in entries if (include_all and e["file_type"] in {"pdf", "docx"}) or e["is_core"]
        ]
        print(
            f"Discovered {len(entries)} total resources across all sections; "
            f"downloading {len(to_download)} core PDF/DOCX documents..."
        )

        sem = asyncio.Semaphore(6)
        results = await asyncio.gather(
            *(download_file(client, sem, entry, docs_dir) for entry in to_download)
        )
        ok_count = sum(1 for r in results if r)
        print(f"[OK] Downloaded {ok_count}/{len(to_download)} documents to {docs_dir}")

    catalog_path = Path(settings.catalog_path)
    catalog_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"[OK] Saved resource catalog to {catalog_path}")
    return entries


def main() -> None:
    asyncio.run(run_scrape(include_all=False))


if __name__ == "__main__":
    main()

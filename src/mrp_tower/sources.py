"""Official Taiwanese MOEA open datasets used to anchor the demand and inventory cycle."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER_AGENT = "Mozilla/5.0 (taiwan-electronics-mrp-control-tower)"

# name -> (data.gov.tw dataset id, publisher, direct download URL, English description)
SOURCES: dict[str, tuple[int, str, str, str]] = {
    "export_orders_ict": (
        16361,
        "Ministry of Economic Affairs (Department of Statistics)",
        "https://service.moea.gov.tw/EE520/opendata/經濟部統計處_外銷訂單_資訊通訊產品.csv",
        "Monthly Taiwan export orders — ICT products (USD millions)",
    ),
    "export_orders_electronics": (
        16362,
        "Ministry of Economic Affairs (Department of Statistics)",
        "https://service.moea.gov.tw/EE520/opendata/經濟部統計處_外銷訂單_電子產品.csv",
        "Monthly Taiwan export orders — Electronic products (USD millions)",
    ),
    "mfg_prod_index": (
        16367,
        "Ministry of Economic Affairs (Department of Statistics)",
        "https://service.moea.gov.tw/EE520/opendata/經濟部統計處_製造業季節調整後生產量指數.csv",
        "Monthly seasonally adjusted manufacturing production index by industry (2021=100)",
    ),
    "mfg_inventory_ratio": (
        16368,
        "Ministry of Economic Affairs (Department of Statistics)",
        "https://service.moea.gov.tw/EE520/opendata/經濟部統計處_製造業存貨率.csv",
        "Monthly manufacturing inventory ratio (%) by industry",
    ),
}


def encode_url(url: str) -> str:
    """Percent-encode non-ASCII path segments while preserving URL structure."""
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            urllib.parse.quote(parts.path, safe="/%"),
            parts.query,
            parts.fragment,
        )
    )


def _get(url: str, retries: int = 3) -> bytes:
    request = urllib.request.Request(encode_url(url), headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("unreachable")


def resolve_url(dataset_id: int) -> str:
    """Ask data.gov.tw API v2 for the current CSV download URL of a dataset."""
    meta = json.loads(_get(f"https://data.gov.tw/api/v2/rest/dataset/{dataset_id}"))["result"]
    for resource in meta.get("distribution", []):
        if resource.get("resourceFormat") == "CSV" and resource.get("resourceDownloadUrl"):
            return resource["resourceDownloadUrl"]
    raise ValueError(f"No CSV resource found for data.gov.tw dataset {dataset_id}")


def download_all(raw_dir: str | Path) -> dict[str, str]:
    """Download all MOEA CSV snapshots and write an auditable SHA-256 manifest.

    A file is replaced only if the new payload is non-empty and looks like CSV,
    so transient upstream outages never corrupt the last verified snapshot.
    Returns {source_name: error_message} for any failures.
    """
    raw_path = Path(raw_dir)
    raw_path.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_path / "manifest.json"
    manifest: dict[str, dict] = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    failures: dict[str, str] = {}
    for name, (dataset_id, publisher, direct_url, description) in SOURCES.items():
        try:
            try:
                payload = _get(direct_url)
                resolved_url = direct_url
            except OSError:
                resolved_url = resolve_url(dataset_id)
                payload = _get(resolved_url)

            if len(payload) < 500 or b"," not in payload[:500]:
                raise ValueError(f"Unexpected payload ({len(payload)} bytes)")

            target = raw_path / f"{name}.csv"
            target.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            manifest[name] = {
                "dataset_id": dataset_id,
                "publisher": publisher,
                "description": description,
                "url": resolved_url,
                "bytes": len(payload),
                "sha256": digest,
                "downloaded_utc": datetime.now(timezone.utc).isoformat(),
            }
            print(f"{name:<28} {len(payload):>10,} bytes  sha256={digest[:12]}")
        except Exception as exc:
            failures[name] = f"{type(exc).__name__}: {exc}"
            print(f"{name:<28} FAILED  {failures[name]}")

    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return failures

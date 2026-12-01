#!/usr/bin/env python3
"""Generate architecture-specific Sparkle feeds from signed release metadata."""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import re
import sys
import subprocess
import tempfile
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote
import xml.etree.ElementTree as ET

SPARKLE_NS = "http://www.andymatuschak.org/xml-namespaces/sparkle"
SUPPORTED_ARCHES = {"arm64", "x86_64"}


def load_metadata(root: Path, public_key_path: Path) -> dict[str, dict[str, object]]:
    if not public_key_path.is_file():
        raise ValueError(f"Sparkle public key does not exist: {public_key_path}")
    found: dict[str, dict[str, object]] = {}
    for metadata_path in sorted(root.rglob("sparkle-update.json")):
        data = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{metadata_path}: metadata must be a JSON object")
        arch = data.get("architecture")
        if arch not in SUPPORTED_ARCHES:
            raise ValueError(f"{metadata_path}: unsupported architecture {arch!r}")
        if arch in found:
            raise ValueError(f"duplicate Sparkle metadata for {arch}")
        for field in ("asset_name", "asset_size", "signature", "bundle_version", "short_version", "minimum_system_version"):
            if not data.get(field):
                raise ValueError(f"{metadata_path}: missing {field}")
        if Path(str(data["asset_name"])).name != data["asset_name"]:
            raise ValueError(f"{metadata_path}: asset_name must be a basename")
        if not isinstance(data["asset_size"], int) or data["asset_size"] <= 0:
            raise ValueError(f"{metadata_path}: asset_size must be a positive integer")
        asset_candidates = [candidate for candidate in root.rglob(str(data["asset_name"])) if candidate.is_file()]
        if len(asset_candidates) != 1:
            raise ValueError(f"{metadata_path}: expected exactly one downloaded asset named {data['asset_name']}")
        if asset_candidates[0].stat().st_size != data["asset_size"]:
            raise ValueError(f"{metadata_path}: asset_size does not match the downloaded archive")
        try:
            signature = base64.b64decode(str(data["signature"]), validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError(f"{metadata_path}: invalid base64 signature") from error
        if len(signature) != 64:
            raise ValueError(f"{metadata_path}: Ed25519 signatures must be 64 bytes")
        with tempfile.NamedTemporaryFile(prefix="realms-sparkle-signature-", suffix=".bin") as signature_file:
            signature_file.write(signature)
            signature_file.flush()
            verification = subprocess.run(
                [
                    "openssl", "pkeyutl", "-verify", "-rawin", "-pubin",
                    "-inkey", str(public_key_path),
                    "-in", str(asset_candidates[0]),
                    "-sigfile", signature_file.name,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        if verification.returncode != 0:
            detail = verification.stderr.strip() or verification.stdout.strip()
            raise ValueError(f"{metadata_path}: Ed25519 signature verification failed: {detail}")
        version_pattern = r"[0-9]+(?:\.[0-9]+){0,2}"
        for field in ("bundle_version", "short_version", "minimum_system_version"):
            if not re.fullmatch(version_pattern, str(data[field])):
                raise ValueError(f"{metadata_path}: invalid numeric {field}")
        found[arch] = data
    missing = SUPPORTED_ARCHES - found.keys()
    if missing:
        raise ValueError(f"missing Sparkle metadata for: {', '.join(sorted(missing))}")
    return found


def build_feed(arch: str, metadata: dict[str, object], repository: str, tag: str) -> ET.Element:
    ET.register_namespace("sparkle", SPARKLE_NS)
    root = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(root, "channel")
    release_url = f"https://github.com/{repository}/releases/tag/{quote(tag, safe='')}"
    asset_url = (
        f"https://github.com/{repository}/releases/download/"
        f"{quote(tag, safe='')}/{quote(str(metadata['asset_name']), safe='')}"
    )

    ET.SubElement(channel, "title").text = "RealmsLauncher Updates"
    ET.SubElement(channel, "link").text = f"https://github.com/{repository}/releases"
    ET.SubElement(channel, "description").text = f"RealmsLauncher {arch} updates"
    ET.SubElement(channel, "language").text = "en"

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"RealmsLauncher {metadata['short_version']}"
    ET.SubElement(item, "link").text = release_url
    ET.SubElement(item, "pubDate").text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(item, f"{{{SPARKLE_NS}}}releaseNotesLink").text = release_url
    ET.SubElement(item, f"{{{SPARKLE_NS}}}version").text = str(metadata["bundle_version"])
    ET.SubElement(item, f"{{{SPARKLE_NS}}}shortVersionString").text = str(metadata["short_version"])
    ET.SubElement(item, "description").text = f"RealmsLauncher {metadata['short_version']}"

    ET.SubElement(
        item,
        "enclosure",
        {
            "url": asset_url,
            "length": str(metadata["asset_size"]),
            "type": "application/octet-stream",
            f"{{{SPARKLE_NS}}}edSignature": str(metadata["signature"]),
        },
    )
    ET.SubElement(item, f"{{{SPARKLE_NS}}}minimumSystemVersion").text = str(metadata["minimum_system_version"])
    return root


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata-root", type=Path, required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    if "/" not in args.repository or not args.tag:
        parser.error("repository must be owner/name and tag must be non-empty")

    try:
        metadata = load_metadata(args.metadata_root, args.public_key)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for arch in sorted(SUPPORTED_ARCHES):
            root = build_feed(arch, metadata[arch], args.repository, args.tag)
            output = args.output_dir / f"appcast-macos-{arch}.xml"
            ET.indent(root, space="  ")
            ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)
            print(f"Generated {output}")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

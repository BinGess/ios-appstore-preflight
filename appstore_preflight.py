#!/usr/bin/env python3
"""
appstore_preflight.py — iOS App Store Pre-Flight Linter & Validator
Part of "Ship to App Store: Indie iOS Launch, ASO & Review-Proof Kit"

Zero third-party dependencies (Python 3.8+ standard library only).
Checks:
  1. Fastlane / App Store Connect metadata character limits per locale
  2. Keyword field hygiene (100-char limit, spaces after commas, title/subtitle duplicates, Apple stopwords)
  3. Screenshot pixel dimensions against Apple App Store Connect required display sizes
  4. Info.plist missing usage descriptions & PrivacyInfo.xcprivacy required-reason API declarations

Usage:
  python3 appstore_preflight.py --metadata ./templates/metadata
  python3 appstore_preflight.py --metadata ./fastlane/metadata --screenshots ./screenshots --xcode-dir ./MyApp
  python3 appstore_preflight.py --metadata ./templates/metadata --format markdown > preflight-report.md
"""

import argparse
import json
import os
import plistlib
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Official App Store Connect metadata character limits
FIELD_LIMITS = {
    "name.txt": ("App Name", 30, True),
    "subtitle.txt": ("Subtitle", 30, False),
    "keywords.txt": ("Keywords", 100, True),
    "promotional_text.txt": ("Promotional Text", 170, False),
    "description.txt": ("Description", 4000, True),
    "release_notes.txt": ("What's New / Release Notes", 4000, False),
}

# Words Apple automatically indexes or ignores in English App Store search
APPLE_FREE_OR_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "app", "apps", "are", "as", "at", "be", "because", "been", "before",
    "being", "below", "between", "both", "but", "by", "can", "did", "do", "does",
    "doing", "down", "during", "each", "few", "for", "free", "from", "further",
    "had", "has", "have", "having", "he", "her", "here", "hers", "herself", "him",
    "himself", "his", "how", "i", "if", "in", "into", "iphone", "ipad", "is", "it",
    "its", "itself", "me", "more", "most", "my", "myself", "no", "nor", "not",
    "of", "off", "on", "once", "only", "or", "other", "our", "ours", "ourselves",
    "out", "over", "own", "same", "she", "should", "so", "some", "such", "than",
    "that", "the", "their", "theirs", "them", "themselves", "then", "there",
    "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "with", "you", "your", "yours", "yourself", "yourselves",
}

# Apple App Store Connect accepted screenshot sizes (width, height) portrait & landscape
VALID_SCREENSHOT_SIZES = {
    # iPhone 6.9" (Required primary iPhone set)
    (1320, 2868): 'iPhone 6.9" Portrait',
    (2868, 1320): 'iPhone 6.9" Landscape',
    (1290, 2796): 'iPhone 6.9"/6.7" Portrait',
    (2796, 1290): 'iPhone 6.9"/6.7" Landscape',
    # iPhone 6.5" (Fallback primary iPhone set)
    (1284, 2778): 'iPhone 6.5" Portrait',
    (2778, 1284): 'iPhone 6.5" Landscape',
    (1242, 2688): 'iPhone 6.5" Portrait (Legacy)',
    (2688, 1242): 'iPhone 6.5" Landscape (Legacy)',
    # iPad 13" (Required if app supports iPad)
    (2064, 2752): 'iPad 13" Portrait',
    (2752, 2064): 'iPad 13" Landscape',
    (2048, 2732): 'iPad 12.9"/13" Portrait',
    (2732, 2048): 'iPad 12.9"/13" Landscape',
}

# Common code patterns requiring Info.plist usage descriptions
USAGE_DESCRIPTION_CHECKS = [
    (r"AVCaptureDevice|UIImagePickerController|PHPickerViewController", "NSCameraUsageDescription", "Camera usage detected"),
    (r"PHPhotoLibrary|UIImageWriteToSavedPhotosAlbum", "NSPhotoLibraryUsageDescription", "Photo Library usage detected"),
    (r"CLLocationManager", "NSLocationWhenInUseUsageDescription", "CoreLocation usage detected"),
    (r"AVAudioSession|SFSpeechRecognizer", "NSMicrophoneUsageDescription", "Microphone/Audio usage detected"),
    (r"LAContext", "NSFaceIDUsageDescription", "Face ID / LocalAuthentication usage detected"),
    (r"ATTrackingManager", "NSUserTrackingUsageDescription", "App Tracking Transparency (ATT) usage detected"),
    (r"UNUserNotificationCenter", None, "Push/Local Notifications detected (ensure permission is requested in context, not cold launch)"),
]

# Required Reason APIs enforced by Apple PrivacyInfo.xcprivacy
REQUIRED_REASON_APIS = [
    (r"\bUserDefaults\b|NSUserDefaults", "NSPrivacyAccessedAPICategoryUserDefaults", "UserDefaults API"),
    (r"creationDate|modificationDate|fileModificationDate|contentModificationDateKey", "NSPrivacyAccessedAPICategoryFileTimestamp", "File Timestamp API"),
    (r"systemUptime|mach_absolute_time|ProcessInfo.processInfo.systemUptime", "NSPrivacyAccessedAPICategorySystemBootTime", "System Boot Time API"),
    (r"volumeAvailableCapacity|systemFreeSize|volumeTotalCapacity", "NSPrivacyAccessedAPICategoryDiskSpace", "Disk Space API"),
]


class CheckResult:
    def __init__(self, category: str, status: str, message: str, detail: str = ""):
        self.category = category
        self.status = status  # PASS, WARN, FAIL
        self.message = message
        self.detail = detail

    def to_dict(self) -> Dict[str, str]:
        return {
            "category": self.category,
            "status": self.status,
            "message": self.message,
            "detail": self.detail,
        }


def tokenize_words(text: str) -> List[str]:
    return [w.lower() for w in re.findall(r"[A-Za-z0-9]+", text)]


def read_image_size(path: Path) -> Optional[Tuple[int, int]]:
    """Read PNG or JPEG dimensions using stdlib only."""
    try:
        with open(path, "rb") as f:
            head = f.read(32)
            # PNG
            if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
                w, h = struct.unpack(">II", head[16:24])
                return (w, h)
            # JPEG
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    byte = f.read(1)
                    if not byte:
                        break
                    while byte == b"\xff":
                        byte = f.read(1)
                    marker = byte[0]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return (w, h)
                    length_bytes = f.read(2)
                    if len(length_bytes) < 2:
                        break
                    length = struct.unpack(">H", length_bytes)[0]
                    f.seek(length - 2, os.SEEK_CUR)
    except Exception:
        return None
    return None


def check_metadata(metadata_dir: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not metadata_dir.exists():
        results.append(CheckResult("Metadata", "FAIL", f"Metadata directory not found: {metadata_dir}"))
        return results

    locale_dirs = sorted([p for p in metadata_dir.iterdir() if p.is_dir() and not p.name.startswith(".")])
    if not locale_dirs:
        # Allow pointing directly to a single locale folder
        if any((metadata_dir / fname).exists() for fname in FIELD_LIMITS):
            locale_dirs = [metadata_dir]
        else:
            results.append(CheckResult("Metadata", "FAIL", f"No locale subdirectories found in {metadata_dir}"))
            return results

    for locale_dir in locale_dirs:
        locale = locale_dir.name
        name_text = ""
        subtitle_text = ""

        for fname, (label, limit, required) in FIELD_LIMITS.items():
            fpath = locale_dir / fname
            if not fpath.exists():
                if required:
                    results.append(CheckResult(f"Metadata/{locale}", "FAIL", f"Missing required file: {fname} ({label})"))
                else:
                    results.append(CheckResult(f"Metadata/{locale}", "WARN", f"Optional file missing: {fname} ({label})"))
                continue

            content = fpath.read_text(encoding="utf-8").strip()
            length = len(content)
            if fname == "name.txt":
                name_text = content
            elif fname == "subtitle.txt":
                subtitle_text = content

            if length == 0 and required:
                results.append(CheckResult(f"Metadata/{locale}", "FAIL", f"{label} ({fname}) is empty"))
            elif length > limit:
                results.append(
                    CheckResult(
                        f"Metadata/{locale}",
                        "FAIL",
                        f"{label} exceeds Apple limit: {length}/{limit} chars (+{length - limit} over)",
                    )
                )
            else:
                pct = int((length / limit) * 100) if limit else 0
                status = "PASS"
                note = f"{length}/{limit} chars ({pct}% used)"
                if fname == "keywords.txt" and length < 75:
                    status = "WARN"
                    note += " — under-utilized keyword budget"
                results.append(CheckResult(f"Metadata/{locale}", status, f"{label}: {note}"))

        # Keyword hygiene checks
        kw_path = locale_dir / "keywords.txt"
        if kw_path.exists():
            kw_raw = kw_path.read_text(encoding="utf-8").strip()
            if ", " in kw_raw:
                wasted = kw_raw.count(", ")
                results.append(
                    CheckResult(
                        f"ASO/{locale}",
                        "WARN",
                        f"Found {wasted} space(s) after commas in keywords.txt — wastes {wasted} chars",
                        "Use 'word1,word2,word3' with no spaces after commas.",
                    )
                )
            kw_tokens = [k.strip().lower() for k in kw_raw.split(",") if k.strip()]
            seen = set()
            internal_dups = []
            for tok in kw_tokens:
                if tok in seen:
                    internal_dups.append(tok)
                seen.add(tok)
            if internal_dups:
                results.append(
                    CheckResult(f"ASO/{locale}", "WARN", f"Duplicate entries inside keywords.txt: {', '.join(sorted(set(internal_dups)))}")
                )

            title_sub_words = set(tokenize_words(name_text + " " + subtitle_text))
            kw_words = set(tokenize_words(kw_raw))
            overlap = sorted(title_sub_words.intersection(kw_words))
            if overlap:
                results.append(
                    CheckResult(
                        f"ASO/{locale}",
                        "WARN",
                        f"Keywords repeat words already in Title/Subtitle: {', '.join(overlap)}",
                        "Apple indexes Title + Subtitle + Keywords together. Remove duplicates to free slots.",
                    )
                )

            if locale.lower().startswith("en"):
                stop_hits = sorted(kw_words.intersection(APPLE_FREE_OR_STOPWORDS))
                if stop_hits:
                    results.append(
                        CheckResult(
                            f"ASO/{locale}",
                            "WARN",
                            f"Stopwords/free words in keywords.txt: {', '.join(stop_hits)}",
                            "Apple automatically ignores stopwords and 'app'/'free'/'iphone'.",
                        )
                    )

        # Reviewer notes check
        if not (locale_dir / "review_notes.txt").exists():
            results.append(
                CheckResult(
                    f"Review/{locale}",
                    "WARN",
                    "Missing review_notes.txt — include demo account & test steps to avoid Guideline 2.1 rejection",
                )
            )
        else:
            rn = (locale_dir / "review_notes.txt").read_text(encoding="utf-8").strip()
            if len(rn) < 40:
                results.append(CheckResult(f"Review/{locale}", "WARN", "review_notes.txt looks very short (<40 chars)"))
            else:
                results.append(CheckResult(f"Review/{locale}", "PASS", f"review_notes.txt present ({len(rn)} chars)"))

    return results


def check_screenshots(screenshots_dir: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not screenshots_dir.exists():
        results.append(CheckResult("Screenshots", "FAIL", f"Screenshots directory not found: {screenshots_dir}"))
        return results

    images = [p for p in screenshots_dir.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg")]
    if not images:
        results.append(CheckResult("Screenshots", "WARN", f"No PNG/JPG screenshots found in {screenshots_dir}"))
        return results

    found_iphone_primary = False
    for img in sorted(images):
        size = read_image_size(img)
        if not size:
            results.append(CheckResult("Screenshots", "FAIL", f"Could not read dimensions: {img.name}"))
            continue
        if size in VALID_SCREENSHOT_SIZES:
            label = VALID_SCREENSHOT_SIZES[size]
            if "iPhone 6.9" in label or "iPhone 6.5" in label:
                found_iphone_primary = True
            results.append(CheckResult("Screenshots", "PASS", f"{img.name}: {size[0]}x{size[1]} ({label})"))
        else:
            results.append(
                CheckResult(
                    "Screenshots",
                    "FAIL",
                    f"{img.name}: {size[0]}x{size[1]} is NOT a standard App Store Connect size",
                    "Required primary iPhone size: 1320x2868 (6.9-inch) or 1290x2796 or 1284x2778 (6.5-inch).",
                )
            )

    if not found_iphone_primary:
        results.append(
            CheckResult("Screenshots", "WARN", 'No primary iPhone 6.9" (1320x2868 / 1290x2796) or 6.5" screenshot detected')
        )
    return results


def check_xcode_project(xcode_dir: Path) -> List[CheckResult]:
    results: List[CheckResult] = []
    if not xcode_dir.exists():
        results.append(CheckResult("Xcode", "FAIL", f"Xcode directory not found: {xcode_dir}"))
        return results

    # Scan Swift / Obj-C sources
    source_files = [
        p for p in xcode_dir.rglob("*")
        if p.suffix in (".swift", ".m", ".mm") and ".build" not in p.parts and "Pods" not in p.parts
    ]
    combined_source = ""
    for sf in source_files:
        try:
            combined_source += "\n" + sf.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            pass

    # Find Info.plist
    info_plists = [p for p in xcode_dir.rglob("Info.plist") if ".build" not in p.parts and "Pods" not in p.parts]
    plist_keys = set()
    for ip in info_plists:
        try:
            with open(ip, "rb") as f:
                data = plistlib.load(f)
                if isinstance(data, dict):
                    plist_keys.update(data.keys())
        except Exception:
            pass

    for pattern, required_key, desc in USAGE_DESCRIPTION_CHECKS:
        if re.search(pattern, combined_source):
            if required_key is None:
                results.append(CheckResult("Xcode/Privacy", "WARN", desc))
            elif required_key in plist_keys:
                results.append(CheckResult("Xcode/Privacy", "PASS", f"{desc} -> {required_key} found in Info.plist"))
            else:
                results.append(
                    CheckResult(
                        "Xcode/Privacy",
                        "FAIL",
                        f"{desc}, but {required_key} is missing from Info.plist",
                        "Apple will auto-reject the binary without a clear purpose string.",
                    )
                )

    # Check PrivacyInfo.xcprivacy
    manifests = [p for p in xcode_dir.rglob("PrivacyInfo.xcprivacy") if ".build" not in p.parts and "Pods" not in p.parts]
    declared_apis = set()
    if not manifests:
        results.append(
            CheckResult(
                "PrivacyManifest",
                "FAIL",
                "No PrivacyInfo.xcprivacy found in project",
                "Apple requires PrivacyInfo.xcprivacy for apps using UserDefaults, FileTimestamp, BootTime, or DiskSpace APIs.",
            )
        )
    else:
        for mf in manifests:
            try:
                with open(mf, "rb") as f:
                    mdata = plistlib.load(f)
                    for entry in mdata.get("NSPrivacyAccessedAPITypes", []):
                        api_type = entry.get("NSPrivacyAccessedAPIType")
                        if api_type:
                            declared_apis.add(api_type)
                results.append(CheckResult("PrivacyManifest", "PASS", f"Found {mf.name} with {len(declared_apis)} declared API category(ies)"))
            except Exception as e:
                results.append(CheckResult("PrivacyManifest", "FAIL", f"Invalid plist in {mf}: {e}"))

    for pattern, category_key, label in REQUIRED_REASON_APIS:
        if re.search(pattern, combined_source):
            if category_key in declared_apis:
                results.append(CheckResult("PrivacyManifest", "PASS", f"{label} declared ({category_key})"))
            else:
                results.append(
                    CheckResult(
                        "PrivacyManifest",
                        "FAIL",
                        f"{label} detected in code, but {category_key} not declared in PrivacyInfo.xcprivacy",
                    )
                )

    return results


def render_text(results: List[CheckResult]) -> str:
    lines = ["=" * 68, "  iOS APP STORE PRE-FLIGHT REPORT", "=" * 68]
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
        icon = {"PASS": "[PASS]", "WARN": "[WARN]", "FAIL": "[FAIL]"}[r.status]
        lines.append(f"{icon} [{r.category}] {r.message}")
        if r.detail:
            lines.append(f"       -> {r.detail}")
    lines.append("-" * 68)
    lines.append(f"SUMMARY: {counts['PASS']} PASS | {counts['WARN']} WARN | {counts['FAIL']} FAIL")
    lines.append("VERDICT: " + ("READY FOR SUBMISSION" if counts["FAIL"] == 0 else "BLOCKED — FIX FAILURES BEFORE UPLOADING"))
    lines.append("=" * 68)
    return "\n".join(lines)


def render_markdown(results: List[CheckResult]) -> str:
    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    lines = ["# iOS App Store Pre-Flight Report", "", "| Status | Category | Finding | Guidance |", "| --- | --- | --- | --- |"]
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
        lines.append(f"| **{r.status}** | {r.category} | {r.message} | {r.detail or '—'} |")
    lines.append("")
    lines.append(f"**Summary:** {counts['PASS']} PASS · {counts['WARN']} WARN · {counts['FAIL']} FAIL")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate iOS App Store metadata, ASO keywords, screenshots & privacy manifest.")
    parser.add_argument("--metadata", type=Path, help="Path to fastlane/metadata directory (or single locale directory)")
    parser.add_argument("--screenshots", type=Path, help="Path to screenshots directory")
    parser.add_argument("--xcode-dir", type=Path, help="Path to Xcode project root (scans Swift/Obj-C, Info.plist, PrivacyInfo.xcprivacy)")
    parser.add_argument("--format", choices=["text", "markdown", "json"], default="text", help="Output format")
    args = parser.parse_args()

    if not any([args.metadata, args.screenshots, args.xcode_dir]):
        parser.print_help()
        return 2

    results: List[CheckResult] = []
    if args.metadata:
        results.extend(check_metadata(args.metadata))
    if args.screenshots:
        results.extend(check_screenshots(args.screenshots))
    if args.xcode_dir:
        results.extend(check_xcode_project(args.xcode_dir))

    if args.format == "json":
        print(json.dumps([r.to_dict() for r in results], indent=2))
    elif args.format == "markdown":
        print(render_markdown(results))
    else:
        print(render_text(results))

    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

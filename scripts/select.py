#!/usr/bin/env python3
"""Fetch the upstream CN IPTV playlist, test every stream, and keep only the
fastest working source per channel name.

Pure standard library so it can run anywhere (locally or in GitHub Actions).
Usage: python3 scripts/select.py [--source URL] [--output FILE] [--workers N]
"""
import argparse, json, re, sys, time
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
DEFAULT_SOURCE = "https://raw.githubusercontent.com/best-fan/iptv-sources/refs/heads/main/cn_all.m3u8"

def fetch_bytes(url, timeout):
    req = urllib.request.Request(url, headers=UA)
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), time.time() - t0

def fetch_text(url, timeout=10):
    data, _ = fetch_bytes(url, timeout)
    return data.decode("utf-8", errors="replace")

def test_segment(url, budget=6.0, cap=3_000_000):
    """Download the start of one segment; return (bytes, seconds)."""
    req = urllib.request.Request(url, headers=UA)
    t0 = time.time()
    total = 0
    with urllib.request.urlopen(req, timeout=budget + 4) as resp:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total >= cap or time.time() - t0 >= budget:
                break
    return total, max(time.time() - t0, 0.01)

def test_entry(entry):
    url = entry["url"]
    try:
        t0 = time.time()
        body = fetch_text(url, timeout=10)
        ttfb = time.time() - t0
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        if any(l.startswith("#EXT-X-STREAM-INF") for l in lines):
            variant = None
            for i, l in enumerate(lines):
                if l.startswith("#EXT-X-STREAM-INF"):
                    for l2 in lines[i + 1:]:
                        if not l2.startswith("#"):
                            variant = l2
                            break
                    break
            if variant:
                url = urljoin(url, variant)
                body = fetch_text(url, timeout=10)
                lines = [l.strip() for l in body.splitlines() if l.strip()]
        segs = [l for l in lines if not l.startswith("#")]
        if not segs:
            return {**entry, "ok": False, "stage": "noseg"}
        nbytes, secs = test_segment(urljoin(url, segs[0]))
        if nbytes == 0:
            return {**entry, "ok": False, "stage": "segment-empty"}
        return {**entry, "ok": True, "ttfb": ttfb, "speed_Bps": nbytes / secs}
    except Exception as exc:  # dead / slow / blocked source
        return {**entry, "ok": False, "stage": "error", "info": str(exc)[:80]}

def parse_playlist(text):
    entries, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("#EXTINF"):
            cur = {"name": ln.rsplit(",", 1)[-1].strip(), "extinf": ln}
        elif ln and not ln.startswith("#") and cur:
            cur["url"] = ln.strip()
            entries.append(cur)
            cur = None
    return entries

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=DEFAULT_SOURCE)
    ap.add_argument("--output", default="cn_dedup.m3u8")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    entries = parse_playlist(fetch_text(args.source, timeout=30))
    print(f"upstream entries: {len(entries)}", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(test_entry, entries))
    ok = sum(1 for r in results if r["ok"])
    print(f"tested {len(results)}: ok={ok} dead={len(results) - ok}", file=sys.stderr)

    by_name = {}
    for e, r in zip(entries, results):
        e["test"] = r
        by_name.setdefault(e["name"], []).append(e)
    kept, unverified = [], []
    for name, lst in by_name.items():
        oks = [e for e in lst if e["test"].get("ok")]
        if oks:
            kept.append(max(oks, key=lambda e: (e["test"]["speed_Bps"], -e["test"]["ttfb"])))
        else:
            kept.append(lst[0])
            unverified.append(name)
    kept.sort(key=lambda e: entries.index(e))

    out = ['#EXTM3U x-tvg-url="https://epg.zsdc.eu.org/t.xml.gz"']
    for e in kept:
        out.append(e["extinf"])
        out.append(e["url"])
    with open(args.output, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print(f"kept {len(kept)} channels; no working source found for: {unverified}", file=sys.stderr)

if __name__ == "__main__":
    main()

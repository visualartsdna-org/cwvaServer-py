#!/usr/bin/env python3
"""Nightly metrics compiler — downloads GCP snapshots, merges periods,
generates Chart.js dashboard HTML, uploads to GCP bucket.

Standalone — no imports from server codebase. Lives in the server repository's
tools/ from cwva-py 5.1.8 (it was kept on the production host only before).
Reads ~/.secrets.rson for the /cmd phrase: /metrics needs a token.
Invocation, from the repository directory:
    python tools/metricsCompiler.py --cfg config/serverCwva.rson
    python tools/metricsCompiler.py -H http://192.168.1.71 -p 8081 --bucket my-bucket

Cron (2am daily), with the repository at ~/cwva-py/main:
    0 2 * * * cd ~/cwva-py/main && python3 tools/metricsCompiler.py --cfg config/serverCwva.rson >> ~/cwva-py/metrics/compiler.log 2>&1
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests
from google.cloud import storage


# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(description="CWVA metrics compiler")
    parser.add_argument("--cfg", default=os.environ.get("CWVA_CFG"),
                        help="path to server rson config (optional)")
    parser.add_argument("-H", "--host", help="server host URL")
    parser.add_argument("-p", "--port", type=int, help="server port")
    parser.add_argument("--bucket", help="GCP bucket name (overrides GCP_BUCKET env var)")
    parser.add_argument("--metrics-dir", default=str(Path.home() / "cwva/metrics"),
                        help="local cache folder for downloaded snapshots")
    parser.add_argument("--test", action="store_true",
                        help="write chart.html to --metrics-dir instead of uploading to GCP")
    return parser.parse_args()


# ---------------------------------------------------------------------------
# RSON loader (inline — strips # comments, parses as JSON)
# ---------------------------------------------------------------------------

def _strip_comments(text: str) -> str:
    """Remove `#` comments outside strings; same rule as util/rson.py (5.1.9)."""
    out = []
    for line in text.splitlines():
        in_str = esc = False
        for i, ch in enumerate(line):
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "#":
                line = line[:i].rstrip()
                break
        out.append(line)
    return "\n".join(out)


def rson_load(path: str) -> dict:
    return json.loads(_strip_comments(Path(path).read_text(encoding="utf-8")))


# ---------------------------------------------------------------------------
# Token generation — Java hashCode * time_ms, mirrors util/token.py exactly
# ---------------------------------------------------------------------------

def _java_hashcode(s: str) -> int:
    h = 0
    for ch in s:
        h = (31 * h + ord(ch)) & 0xFFFFFFFF
    if h >= 0x80000000:
        h -= 0x100000000
    return h


def _load_phrase() -> str:
    secrets_path = Path.home() / ".secrets.rson"
    if secrets_path.exists():
        try:
            cfg = rson_load(str(secrets_path))
            return cfg.get("secrets", {}).get("phrase", "")
        except Exception:
            pass
    return ""


def get_token() -> str:
    phrase = _load_phrase()
    now_ms = int(datetime.now().timestamp() * 1000)
    return str(_java_hashcode(phrase) * now_ms)


# ---------------------------------------------------------------------------
# Host resolution — explicit args → cfg file → CWVA_CFG env → localhost
# ---------------------------------------------------------------------------

def resolve_host(args) -> str:
    if args.host:
        host = args.host.rstrip("/")
        if args.port:
            host = f"{host}:{args.port}"
        return host
    for cfg_path in filter(None, [args.cfg, os.environ.get("CWVA_CFG")]):
        try:
            cfg = rson_load(cfg_path)
            h = cfg.get("host", "").rstrip("/")
            if h:
                return h
        except Exception:
            pass
    port = args.port or 80
    return f"http://localhost:{port}"


# ---------------------------------------------------------------------------
# GCP helpers
# ---------------------------------------------------------------------------

def _get_project() -> str | None:
    """Return GCP project ID from env vars or ADC credentials file."""
    project = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("GCLOUD_PROJECT")
    if project:
        return project
    adc = Path.home() / ".config" / "gcloud" / "application_default_credentials.json"
    if adc.exists():
        data = json.loads(adc.read_text(encoding="utf-8"))
        return data.get("quota_project_id")
    return None


def _storage_client() -> storage.Client:
    return storage.Client(project=_get_project())


# ---------------------------------------------------------------------------
# Step 1 — Download new snapshots from GCP bucket (permanent local cache)
# ---------------------------------------------------------------------------

def sync_snapshots(bucket_name: str, metrics_dir: Path):
    client = _storage_client()
    bucket = client.bucket(bucket_name)
    blobs = bucket.list_blobs(prefix="stats/metrics-")
    for blob in blobs:
        filename = Path(blob.name).name
        if not filename.endswith(".json"):
            continue
        local_path = metrics_dir / filename
        if not local_path.exists():
            # Download to a temp file and rename atomically so a failed or
            # interrupted download never leaves a partial file in the cache.
            tmp_path = local_path.with_suffix(".tmp")
            try:
                blob.download_to_filename(str(tmp_path))
                tmp_path.rename(local_path)
                print(f"Downloaded {filename}")
            except Exception as e:
                tmp_path.unlink(missing_ok=True)
                print(f"WARNING: failed to download {filename}: {e}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Step 2 — Fetch current session metrics from live server
# ---------------------------------------------------------------------------

def fetch_live_metrics(host: str) -> dict:
    # /metrics needs a token (cwva-py 5.1.8), in the X-CWVA-Token header (5.2.0).
    url = f"{host}/metrics"
    resp = requests.get(url, timeout=30,
                        headers={"User-Agent": "cwva-metrics-compiler",
                                 "X-CWVA-Token": get_token()})
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Step 3 — Load and merge all periods
# ---------------------------------------------------------------------------

def load_snapshot(path: Path) -> dict:
    """Return raw metrics dict regardless of file format.

    New format: {"started": ..., "stopped": ..., "metrics": {...}}
    Old format: raw metrics dict with date-string top-level keys
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if "metrics" in data:
        return data["metrics"]
    return data


def merge_metrics(all_periods: list) -> dict:
    """Merge a list of raw metrics dicts, summing counts for overlapping dates."""
    merged = {}
    for period in all_periods:
        for date, date_data in period.items():
            if not isinstance(date_data, dict):
                continue
            if date not in merged:
                merged[date] = {"count": 0}
            merged[date]["count"] += date_data.get("count", 0)
            for k, v in date_data.items():
                if k == "count":
                    continue
                if k not in merged[date]:
                    merged[date][k] = {}
                if isinstance(v, dict):
                    for k2, v2 in v.items():
                        if k2 == "count":
                            merged[date][k]["count"] = (
                                merged[date][k].get("count", 0) + v2)
                        elif isinstance(v2, dict):
                            cnt = v2.get("count", 0)
                            if k2.startswith("/"):
                                # Max across periods — same path hit may appear in
                                # multiple snapshots if server cycled mid-day.
                                existing = merged[date][k].get(k2, {}).get("count", 0)
                                merged[date][k][k2] = {"count": max(existing, cnt)}
                            else:
                                if k2 not in merged[date][k]:
                                    merged[date][k][k2] = {"count": 0}
                                merged[date][k][k2]["count"] += cnt
    return merged


# ---------------------------------------------------------------------------
# Step 4 — 125-day rolling window, exclude today (incomplete)
# ---------------------------------------------------------------------------

def date_filter(data: dict) -> dict:
    cutoff = (datetime.now() - timedelta(days=125)).strftime("%Y-%m-%d")
    today  = datetime.now().strftime("%Y-%m-%d")
    return {k: v for k, v in data.items() if cutoff < k < today}


# ---------------------------------------------------------------------------
# Step 5 — Compute all 18 charts directly from merged metrics
# ---------------------------------------------------------------------------

# UA classes considered human browsers (not bots) — matches metricsSummary.sparql filter
BROWSER_CLASSES = {
    "chrome", "other-browser", "safari-mobile",
    "edge", "firefox", "chrome-mobile", "safari",
}
# Queries 17-18 only count from this date forward (hardcoded in metricsSummary.sparql)
UA_START = "2026-02-04"


def sorted_rows(d: dict) -> list:
    """Convert {date: value} to [{dt, scnt}] sorted by date."""
    return [{"dt": k, "scnt": str(v)} for k, v in sorted(d.items())]


def build_all_charts(filtered: dict) -> dict:
    """Return {chart_label: rows} for all 18 charts.

    Pre-builds a per-date/per-IP structure once, then each chart is a simple
    pass over that structure.  Replaces the TTL→RDFLib→SPARQL pipeline entirely.
    metricsSummary.sparql is retained in the repo as documentation of query intent.
    """
    # Pre-build: {date: {ip: {count, has_unknown, links, ua_classes}}}
    daily = {}
    for date, date_data in filtered.items():
        daily[date] = {}
        for ip, ip_data in date_data.items():
            if ip == "count" or not isinstance(ip_data, dict):
                continue
            entry = {
                "count":       ip_data.get("count", 0),
                "has_unknown": "unknownPath" in ip_data,
                "links":       set(),
                "ua_classes":  set(),
            }
            for k in ip_data:
                if k.startswith("/"):
                    entry["links"].add(k)
                elif k.startswith("u="):
                    entry["ua_classes"].add(k[2:])
            daily[date][ip] = entry

    results = {}

    # 1. counts of ip by date
    results["counts of ip by date"] = sorted_rows(
        {d: len(ips) for d, ips in daily.items()})

    # 2. hits by date
    results["hits by date"] = sorted_rows(
        {d: sum(e["count"] for e in ips.values()) for d, ips in daily.items()})

    # 3. counts of ip for known requests by date
    results["counts of ip for known requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values() if not e["has_unknown"])
         for d, ips in daily.items()})

    # 4. hits for known requests by date
    results["hits for known requests by date"] = sorted_rows(
        {d: sum(e["count"] for e in ips.values() if not e["has_unknown"])
         for d, ips in daily.items()})

    # 5. counts of ip for unknown requests by date
    results["counts of ip for unknown requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values() if e["has_unknown"])
         for d, ips in daily.items()})

    # 6. hits for unknown requests by date
    results["hits for unknown requests by date"] = sorted_rows(
        {d: sum(e["count"] for e in ips.values() if e["has_unknown"])
         for d, ips in daily.items()})

    # 7. counts of ip for index page requests by date
    results["counts of ip for index page requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values() if "/" in e["links"])
         for d, ips in daily.items()})

    # 8. counts of ip for about page requests by date
    results["counts of ip for about page requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values() if "/about" in e["links"])
         for d, ips in daily.items()})

    # 9. counts of ip for explore page requests by date
    # Old server: /otherStuff  New server: /explore — both counted for continuity
    results["counts of ip for explore page requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values()
                if "/otherStuff" in e["links"] or "/explore" in e["links"])
         for d, ips in daily.items()})

    # 10. counts of ip for concepts page requests by date
    results["counts of ip for concepts page requests by date"] = sorted_rows(
        {d: sum(1 for e in ips.values() if "/vocabTree" in e["links"])
         for d, ips in daily.items()})

    def _ip_with_pattern(pat):
        rx = re.compile(pat)
        return sorted_rows(
            {d: sum(1 for e in ips.values() if any(rx.search(lnk) for lnk in e["links"]))
             for d, ips in daily.items()})

    def _hits_with_pattern(pat):
        rx = re.compile(pat)
        d = {}
        for date, ips in daily.items():
            cnt = 0
            for ip, e in ips.items():
                ip_raw = filtered[date].get(ip, {})
                for k, v in ip_raw.items():
                    if k.startswith("/") and rx.search(k):
                        cnt += v.get("count", 0) if isinstance(v, dict) else 0
            d[date] = cnt
        return sorted_rows(d)

    # 11. counts of ip for modelviewer page requests by date
    results["counts of ip for modelviewer page requests by date"] = \
        _ip_with_pattern(r"/modelviewer")

    # 12. hits for modelviewer by date
    results["hits for modelviewer by date"] = _hits_with_pattern(r"/modelviewer")

    # 13. counts of ip for work requests by date
    results["counts of ip for work requests by date"] = _ip_with_pattern(r"work")

    # 14. hits for work by date
    results["hits for work by date"] = _hits_with_pattern(r"work")

    # 15. counts of ip for thesaurus requests by date
    results["counts of ip for thesaurus requests by date"] = _ip_with_pattern(r"thesaurus")

    # 16. hits for thesaurus by date
    results["hits for thesaurus by date"] = _hits_with_pattern(r"thesaurus")

    # 17. pct agent-class browser (not bots) by distinct IP
    d17 = {}
    for date, ips in daily.items():
        if date < UA_START or not ips:
            continue
        total = len(ips)
        browser = sum(1 for e in ips.values() if e["ua_classes"] & BROWSER_CLASSES)
        d17[date] = round(browser / total * 100)
    results["pct agent-class browser (not bots) by distinct IP"] = sorted_rows(d17)

    # 18. pct agent-class browser (not bots) by hits
    # Denominator counts total link entries (matches SPARQL COUNT(?u)), not e["count"]
    d18 = {}
    for date, ips in daily.items():
        if date < UA_START:
            continue
        total_links = sum(len(e["links"]) for e in ips.values())
        if not total_links:
            continue
        browser_links = sum(len(e["links"]) for e in ips.values()
                            if e["ua_classes"] & BROWSER_CLASSES)
        d18[date] = round(browser_links / total_links * 100)
    results["pct agent-class browser (not bots) by hits"] = sorted_rows(d18)

    return results


# ---------------------------------------------------------------------------
# Step 7 — Generate chart HTML (Chart.js 2.9.4)
# ---------------------------------------------------------------------------

def sma_calc(values: list, n: int) -> float:
    window = values[-n:] if len(values) >= n else values
    return sum(window) / len(window) if window else 0


def format_chart(rows: list, canvas_id: int, label: str) -> str:
    x_vals, y_vals, sma_vals = [], [], []
    running = []
    for row in rows:
        x_vals.append(row.get("dt", ""))
        cnt = int(row.get("scnt", 0))
        y_vals.append(cnt)
        running.append(cnt)
        sma_vals.append(round(sma_calc(running, 10), 2))
    max_y = max(y_vals) if y_vals else 10
    return f"""
const xValues{canvas_id} = {json.dumps(x_vals)};
new Chart("myChart{canvas_id}", {{
  type: "line",
  data: {{
    labels: xValues{canvas_id},
    datasets: [{{
      label: "{label}",
      fill: false,
      lineTension: 0,
      backgroundColor: "rgba(0,0,255,1.0)",
      borderColor: "lightBlue",
      pointRadius: "0",
      data: {json.dumps(y_vals)}
    }},{{
      label: "SMA(10)",
      fill: false,
      lineTension: 0,
      backgroundColor: "rgba(0,0,255,1.0)",
      borderColor: "grey",
      pointRadius: "0",
      data: {json.dumps(sma_vals)}
    }}]
  }},
  options: {{
    legend: {{display: true, position: "bottom", align: "rgt"}},
    scales: {{yAxes: [{{ticks: {{min: 1, max: {max_y + 50}}}}}]}}
  }}
}});"""


def build_html(chart_data: dict, generated: str) -> str:
    html = f"""<!DOCTYPE html>
<html>
<head>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/2.9.4/Chart.js"></script>
</head>
<body>
<br><h3>Activity Metrics</h3>
{generated}<br><br>
"""
    canvas = 0
    for label, rows in chart_data.items():
        chart_label = label.split(" ")[0]
        html += f"""
{label}<br>
<canvas id="myChart{canvas}" style="width:100%;max-width:600px"></canvas>
<script>
{format_chart(rows, canvas, chart_label)}
</script><br>
"""
        canvas += 1
    html += "</body></html>"
    return html


# ---------------------------------------------------------------------------
# Step 8 — Upload chart.html to GCP bucket
# ---------------------------------------------------------------------------

def push_chart(html: str, bucket_name: str):
    client = _storage_client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob("stats/chart.html")
    blob.upload_from_string(html, content_type="text/html")
    print(f"chart.html uploaded to gs://{bucket_name}/stats/chart.html")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()
    metrics_dir = Path(args.metrics_dir)
    metrics_dir.mkdir(parents=True, exist_ok=True)

    host   = resolve_host(args)
    bucket = args.bucket or os.environ.get("GCP_BUCKET")
    if not bucket:
        print("ERROR: bucket required (--bucket or GCP_BUCKET env var)", file=sys.stderr)
        sys.exit(1)

    print(f"start: {datetime.now()}")

    # 1. Sync snapshots from bucket
    sync_snapshots(bucket, metrics_dir)

    # 2. Fetch live session metrics
    live = None
    try:
        live = fetch_live_metrics(host)
        print(f"Live metrics fetched from {host}")
    except Exception as e:
        print(f"WARNING: could not fetch live metrics from {host}: {e}", file=sys.stderr)

    # 3. Load and merge all periods
    periods = []
    for f in sorted(metrics_dir.glob("metrics-*.json")):
        try:
            periods.append(load_snapshot(f))
        except Exception as e:
            print(f"WARNING: deleting corrupt snapshot {f.name} ({e}) — will re-download next run",
                  file=sys.stderr)
            f.unlink(missing_ok=True)
    if live:
        periods.append(live)
    merged = merge_metrics(periods)

    # 4. Apply 125-day rolling window
    filtered = date_filter(merged)
    print(f"Merged {len(filtered)} days of metrics")

    # 5. Compute all 18 charts
    chart_data = build_all_charts(filtered)
    print(f"Built {len(chart_data)} charts")

    # 6. Generate chart HTML
    html = build_html(chart_data, str(datetime.now()))

    # 8. Upload to bucket (or write locally in test mode)
    if args.test:
        out = metrics_dir / "chart.html"
        out.write_text(html, encoding="utf-8")
        print(f"TEST MODE: chart.html written to {out}")
    else:
        push_chart(html, bucket)

    print(f"done: {datetime.now()}")


if __name__ == "__main__":
    main()

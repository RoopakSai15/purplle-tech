"""
Script to ingest events.jsonl into the running Store Intelligence API.
Usage: python pipeline/ingest_events.py --file events.jsonl --store STORE_MUM_001
"""

import json
import requests
import argparse

parser = argparse.ArgumentParser(
    description="Ingest events.jsonl into the Store Intelligence API"
)
parser.add_argument("--file", required=True, help="Path to events.jsonl file")
parser.add_argument("--store", default="STORE_MUM_001", help="Store ID")
parser.add_argument("--url", default="http://localhost:8000", help="API base URL")
args = parser.parse_args()

with open(args.file) as f:
    events = [json.loads(line) for line in f if line.strip()]

print(f"Loaded {len(events)} events from {args.file}")

batch_size = 500
total_accepted = 0
total_duplicates = 0
total_errors = 0

for i in range(0, len(events), batch_size):
    batch = events[i : i + batch_size]
    try:
        r = requests.post(
            f"{args.url}/events/ingest", json={"events": batch}, timeout=30
        )
        result = r.json()
        total_accepted += result.get("accepted", 0)
        total_duplicates += result.get("duplicates", 0)
        total_errors += result.get("errors", 0)
        print(
            f"Batch {i // batch_size + 1}: accepted={result.get('accepted')} "
            f"duplicates={result.get('duplicates')} errors={result.get('errors')}"
        )
        if result.get("error_details"):
            for err in result["error_details"][:3]:
                print(f"  ERROR: {err}")
    except Exception as e:
        print(f"Batch {i // batch_size + 1} failed: {e}")

print(
    f"\nDone. Total accepted={total_accepted}, duplicates={total_duplicates}, errors={total_errors}"
)
print(f"Check metrics at: {args.url}/stores/{args.store}/metrics")

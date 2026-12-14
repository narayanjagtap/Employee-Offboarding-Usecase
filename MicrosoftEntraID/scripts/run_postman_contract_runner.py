"""Execute all Postman v2.1.0 collections against a running Entra Simulator via HTTPX fallback."""

import argparse
import json
from pathlib import Path
import re
import sys

import httpx

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / "postman" / "Entra_Simulator_Environment.json"
COLLECTIONS = [
    ROOT / "postman" / "Entra_Authentication_Collection.json",
    ROOT / "postman" / "Entra_EndToEnd_Offboarding_Collection.json",
    ROOT / "postman" / "Entra_Negative_Security_Tests.json",
    ROOT / "postman" / "Entra_Simulator_Collection.json",
]
EXTENDED_COLLECTIONS = [
    ROOT / "postman" / "Entra_Extended_Admin_And_BFF_Collection.json",
]

_VAR_RE = re.compile(r"\{\{([A-Za-z0-9_]+)\}\}")


def _sub(text: str, env: dict[str, str]) -> str:
    return _VAR_RE.sub(lambda m: env.get(m.group(1), m.group(0)), text)


def _iter_requests(items: list[dict]):
    for entry in items:
        if "request" in entry:
            yield entry
        elif "item" in entry:
            yield from _iter_requests(entry["item"])


def _extract_expected_status(item: dict) -> int:
    name = item.get("name", "")
    m = re.search(r"\((\d{3})[^)]*\)", name)
    if m:
        return int(m.group(1))
    scripts = "\n".join(
        line
        for ev in item.get("event", [])
        if ev.get("listen") == "test"
        for line in ev.get("script", {}).get("exec", [])
    )
    m2 = re.search(r"to\.have\.status\((\d{3})\)", scripts)
    return int(m2.group(1)) if m2 else 200


def run_collections(base_url: str, include_extended: bool = False) -> int:
    env_data = json.loads(ENV_PATH.read_text(encoding="utf-8"))
    env = {v["key"]: v["value"] for v in env_data["values"] if v.get("enabled", True)}
    env["baseUrl"] = base_url.rstrip("/")

    target_collections = list(COLLECTIONS)
    if include_extended:
        target_collections.extend(EXTENDED_COLLECTIONS)

    total = 0
    with httpx.Client(timeout=15.0) as client:
        for coll_path in target_collections:
            coll = json.loads(coll_path.read_text(encoding="utf-8"))
            print(f"=== Running {coll['info']['name']} ===")
            for item in _iter_requests(coll["item"]):
                total += 1
                req = item["request"]
                method = req["method"].upper()
                url = _sub(req["url"], env)
                headers = {h["key"]: _sub(h["value"], env) for h in req.get("header", [])}
                body = req.get("body", {})
                kwargs: dict = {"headers": headers}
                if body.get("mode") == "urlencoded":
                    kwargs["data"] = {kv["key"]: _sub(kv["value"], env) for kv in body.get("urlencoded", [])}
                elif body.get("mode") == "raw":
                    raw_text = _sub(body.get("raw", ""), env)
                    kwargs["content"] = raw_text.encode("utf-8")
                    if "Content-Type" not in headers:
                        kwargs["headers"]["Content-Type"] = "application/json"

                resp = client.request(method, url, **kwargs)
                expected_status = _extract_expected_status(item)
                if resp.status_code != expected_status:
                    print(f"FAIL [{coll_path.name}] {item['name']}: got {resp.status_code}, expected {expected_status} -> {resp.text}")
                    return 1
                if "/v1/oauth/token" in url and resp.status_code == 200:
                    env["accessToken"] = resp.json()["access_token"]
                elif "/disable" in url and resp.status_code == 200:
                    env["lastOperationId"] = resp.json().get("operation_id", "")
                print(f"PASS [{resp.status_code}] {item['name']}")
    print(f"ALL_POSTMAN_CONTRACTS_PASSED total_requests={total}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8030")
    parser.add_argument("--include-extended", action="store_true")
    args = parser.parse_args()
    sys.exit(run_collections(args.base_url, include_extended=args.include_extended))

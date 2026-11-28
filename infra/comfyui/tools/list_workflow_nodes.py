"""Inspect node IDs and input keys in an exported ComfyUI API workflow JSON."""
import json
import sys
from pathlib import Path


def main() -> None:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "workflows" / "catvton_api.json")
    data = json.loads(target.read_text(encoding="utf-8"))
    for node_id, node in data.items():
        if not isinstance(node, dict) or "inputs" not in node:
            continue
        print(f"\nNODE {node_id} | class_type={node.get('class_type')}")
        for key, value in node.get("inputs", {}).items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Validate sharded childcare data files (data/index.json, policies, institutions, penalties)."""

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent / "posts" / "01-parenting" / "20261221-wenshan-childcare"
VALID_STAGES = {"infant", "kinder"}
VALID_CATS = {
    "public-infant", "home-infant", "quasi-infant", "priv-infant",
    "public-kinder", "nonprofit-kinder", "quasi-kinder", "priv-kinder",
}
VALID_PEN_LEVELS = {"severe", "quality", "admin"}
FORBIDDEN_POLICY_TERMS = ("文山區", "興泰里", "愛兒福", "和楓園", "何嘉仁", "靜心", "育德", "嘉樂")


def load_json(path: Path):
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def main() -> int:
    errors = []
    index_path = BASE_DIR / "data" / "index.json"
    idx = load_json(index_path)

    def_loc = idx.get("defaultLocation", {})
    for k in ("city", "district", "village"):
        if not def_loc.get(k):
            errors.append(f"index.json defaultLocation missing '{k}'")
    if "lat" in def_loc or "lng" in def_loc:
        errors.append("index.json defaultLocation must not hardcode exact lat/lng (use village centroid)")
    disp = str(def_loc.get("displayLabel", ""))
    if any(ch in disp for ch in ("巷", "弄", "號")):
        errors.append(f"index.json defaultLocation displayLabel exposes street address: '{disp}'")

    total_inst = 0
    total_villages = 0
    total_aliases = 0
    total_penalties = 0

    for city_id, city_cfg in idx.get("cities", {}).items():
        pol_path = (BASE_DIR / city_cfg["policyFile"]).resolve()
        try:
            pol = load_json(pol_path)
            for req_key in ("calculator", "feeDefaults", "subsidyTable", "checklistPhases", "presets", "roadmapSteps"):
                if req_key not in pol:
                    errors.append(f"{pol_path.name} missing '{req_key}'")
            for cat in VALID_CATS:
                if cat not in pol.get("feeDefaults", {}):
                    errors.append(f"{pol_path.name} feeDefaults missing '{cat}'")
            pol_blob = json.dumps(pol, ensure_ascii=False)
            for bad in FORBIDDEN_POLICY_TERMS:
                if bad in pol_blob:
                    errors.append(f"{pol_path.name} leaks district/institution-specific term '{bad}'")
        except Exception as e:
            errors.append(str(e))

        for dist_id, dist_cfg in city_cfg.get("districts", {}).items():
            villages = dist_cfg.get("villages", [])
            total_villages += len(villages)
            vil_names = set()
            for v in villages:
                if not v.get("name") or "lat" not in v or "lng" not in v:
                    errors.append(f"{city_id}/{dist_id} invalid village entry: {v}")
                elif v["name"] in vil_names:
                    errors.append(f"{city_id}/{dist_id} duplicate village: {v['name']}")
                vil_names.add(v["name"])
                if "aliases" in v:
                    if not isinstance(v["aliases"], list) or any(not isinstance(a, str) or not a.strip() for a in v["aliases"]):
                        errors.append(f"{city_id}/{dist_id} invalid aliases in village '{v.get('name')}'")
                    else:
                        total_aliases += len(v["aliases"])

            if city_id == def_loc.get("city") and dist_id == def_loc.get("district"):
                if def_loc.get("village") not in vil_names:
                    errors.append(f"defaultLocation village '{def_loc.get('village')}' not found in {city_id}/{dist_id}")

            inst_path = (BASE_DIR / dist_cfg["institutionsFile"]).resolve()
            pen_path = (BASE_DIR / dist_cfg["penaltiesFile"]).resolve()
            inst_ids = set()
            try:
                inst_doc = load_json(inst_path)
                for row in inst_doc.get("institutions", []):
                    total_inst += 1
                    iid = row.get("id")
                    if not iid or iid in inst_ids:
                        errors.append(f"{inst_path.name}: duplicate or missing id '{iid}'")
                    inst_ids.add(iid)
                    if row.get("stage") not in VALID_STAGES:
                        errors.append(f"{iid}: invalid stage '{row.get('stage')}'")
                    if row.get("cat") not in VALID_CATS:
                        errors.append(f"{iid}: invalid cat '{row.get('cat')}'")
                    for fk in ("name", "address", "phone", "lat", "lng", "city", "district", "village"):
                        if not row.get(fk):
                            errors.append(f"{iid}: missing '{fk}'")
                    if "core" in row:
                        errors.append(f"{iid}: deprecated hardcoded 'core' found (should be computed dynamically)")
            except Exception as e:
                errors.append(str(e))

            try:
                pen_doc = load_json(pen_path)
                if not pen_doc.get("auditDate"):
                    errors.append(f"{pen_path.name}: missing 'auditDate'")
                for pid, pinfo in pen_doc.get("records", {}).items():
                    total_penalties += 1
                    if pid not in inst_ids:
                        errors.append(f"{pen_path.name}: penalty id '{pid}' not found in {inst_path.name}")
                    if pinfo.get("level") not in VALID_PEN_LEVELS:
                        errors.append(f"{pen_path.name}: invalid level for '{pid}'")
                    if not pinfo.get("records"):
                        errors.append(f"{pen_path.name}: empty records for '{pid}'")
            except Exception as e:
                errors.append(str(e))

    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(
        f"OK: schema & policy isolation valid | {total_inst} institutions | {total_villages} villages "
        f"({total_aliases} landmark aliases) | {total_penalties} penalized records | 0 errors"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

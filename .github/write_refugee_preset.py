#!/usr/bin/env python3
"""One independent Refugee edition per VCMI startup check; no external mods."""
import argparse
import json
from pathlib import Path
from mod_metadata_common import find_mods, load_jsonc, mod_json_path

EDITIONS = ("01origins", "02renaissance", "03reborn", "04modern")

def build_preset(root, mod_id, edition):
    settings = {}
    for directory, segments in find_mods(root):
        if not segments:
            continue
        key = ".".join(segments)
        manifest = load_jsonc(mod_json_path(directory))
        if len(segments) == 1:
            enabled = segments[0] == edition
        else:
            enabled = (settings.get(".".join(segments[:-1]), False)
                       and not manifest.get("keepDisabled", False)
                       and not manifest.get("depends"))
        settings[key] = enabled
    assert settings.get(edition), "Missing edition: " + edition
    assert sum(bool(settings.get(e)) for e in EDITIONS) == 1
    return {"activePreset": "default", "presets": {"default": {
        "mods": ["vcmi", "core", mod_id], "settings": {mod_id: settings}}}}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mod_id")
    parser.add_argument("edition", choices=EDITIONS)
    args = parser.parse_args()
    path = Path.home() / ".config/vcmi/modSettings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_preset(Path.cwd(), args.mod_id, args.edition), indent=2) + "\n", encoding="utf-8")
    print("Testing Refugee edition:", args.edition)

if __name__ == "__main__":
    main()

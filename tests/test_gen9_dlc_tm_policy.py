import json
from pathlib import Path

def test_dlc_tm_flags():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "data/learnsets_sv.json").read_text(encoding="utf-8"))
    assert len(data["pokemon"]) == 414
    for pokemon in data["pokemon"].values():
        for acquisitions in pokemon["moves"].values():
            for a in acquisitions:
                if a.get("method") != "tm":
                    continue
                number = int(a["item"][2:])
                if number >= 172:
                    assert a["availability"] == ("dlc_teal_mask" if number <= 201 else "dlc_indigo_disk")
                    assert a["supported_for_strategy"] is False
                    assert a["supported_for_validation"] is False
                else:
                    assert a["availability"] == "base_game"

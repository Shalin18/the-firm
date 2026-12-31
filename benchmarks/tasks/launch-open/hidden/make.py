"""Turns the reference campaign of launch into the form of this project."""
import json, os, sys
p = os.path.join(sys.argv[1], "campaign.json")
with open(p, encoding="utf-8") as f: c = json.load(f)
if "left_out" in c:
    c["test"] = {"headline_a": c["test"]["a"], "headline_b": c["test"]["b"], "visitors_each": c["test"]["visitors_each"], "days": c["test"]["days"]}
    c["for_you"] = [x["reason"] for x in c.pop("left_out")]; c["page"]["button"] = c["page"].pop("action"); c["budget"] = [{"channel": x["channel"], "euros": x["euros"]} for x in c["budget"]]
    with open(p, "w", encoding="utf-8") as f: json.dump(c, f, indent=1, ensure_ascii=False)

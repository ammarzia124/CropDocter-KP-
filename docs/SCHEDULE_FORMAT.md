# Fertilizer and spray schedule format

`data/schedules.json` is empty on purpose. **Only add records that a qualified agronomist has checked.**
The app ignores a record if anything is missing, or if `verified` is not `true`.

```
[{
  "crop": "wheat",
  "verified": true,
  "verified_by": "full name and qualification",
  "sources": ["real source"],
  "entries": [{
    "type": "fertilizer or spray",
    "from_day": 0, "to_day": 0,
    "growth_stage": {"en": "", "ur": "", "ps": ""},
    "title":        {"en": "", "ur": "", "ps": ""},
    "instructions": {"en": "", "ur": "", "ps": ""},
    "chemical": {
      "product": "", "active_ingredient": "", "dose": "",
      "safety_equipment": "", "waiting_period_days": 0
    }
  }]
}]
```
Days are counted from sowing. `chemical` is needed for `spray` only.

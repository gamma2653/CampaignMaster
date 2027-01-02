---
"campaign-master": patch
---

Desktop app: fix saves that failed or changed what was entered.

- Imported campaigns can be saved, and exported files keep the links between their objects.
- Text keeps its line breaks, a story point keeps its objective, a segment can have no start or end, and attributes and skills can be negative.
- The app asks before it drops unsaved changes.
- Refine Notes, Auto-populate Entity Notes, and Add for prerequisites, storylines, inventory and neighboring locations work.
- Agent settings keep the changes to every agent until you save.
- Text dropped or pasted into a text area while an AI suggestion is shown is no longer removed with the suggestion, and a suggestion is no longer saved before you accept it.
- A point created for one end of a segment can be chosen for the other end at once.
- An agent without a known provider is shown without one, and choosing one is saved.

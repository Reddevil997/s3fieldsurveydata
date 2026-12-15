# Questionnaire definition format (v1)

Stored as JSON in `questionnaire_versions.definition`. The backend validates it
(`app/modules/questionnaires/domain.py`) and re-validates every submitted survey against it.
The web app only interprets it to decide which question to show next.

```json
{
  "schema": 1,
  "languages": ["en", "te", "hi"],
  "sections": [
    {
      "key": "intro",
      "title": {"en": "About you", "te": "మీ గురించి", "hi": "आपके बारे में"},
      "questions": [
        {
          "key": "uses_product",
          "type": "single_choice",
          "text": {"en": "Do you use X?", "te": "...", "hi": "..."},
          "required": true,
          "options": [
            {"value": "yes", "label": {"en": "Yes", "te": "అవును", "hi": "हाँ"}},
            {"value": "no", "label": {"en": "No", "te": "కాదు", "hi": "नहीं"}}
          ]
        },
        {
          "key": "how_often",
          "type": "single_choice",
          "text": {"en": "How often?"},
          "required": true,
          "options": [{"value": "daily", "label": {"en": "Daily"}}, {"value": "weekly", "label": {"en": "Weekly"}}],
          "show_if": {"question": "uses_product", "op": "equals", "value": "yes"}
        }
      ]
    }
  ]
}
```

- `type`: `single_choice` | `multi_choice` | `rating` | `short_text` | `long_text` | `number`.
- `rating` has `min`, `max` (integers, default 1..5). `number` may have `min`, `max`.
- `multi_choice` may have `max_selected`.
- `show_if`: `{question, op, value}` with `op` in `equals`, `not_equals`, `in` (value is a list),
  `includes` (for multi_choice answers), `gt`, `lt`. Hidden questions must not be answered;
  required applies only when shown.
- Keys are unique across the whole definition, `^[a-z][a-z0-9_]{0,63}$`.
- `text`/`label`/`title` need at least `en`.
- Answer values: single_choice → option value (str); multi_choice → list of option values;
  rating/number → number; text → string.

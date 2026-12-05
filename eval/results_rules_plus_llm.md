# Results: Rules + LLM

| Set | Cases | Precision | Recall | F1 | FP rate | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|---|
| easy | 40 | 1.00 | 0.93 | 0.96 | 0.00 | 13 | 0 | 1 | 26 |
| hard | 25 | 1.00 | 0.25 | 0.40 | 0.00 | 3 | 0 | 9 | 13 |
| all | 65 | 1.00 | 0.62 | 0.76 | 0.00 | 16 | 0 | 10 | 39 |

## Wrong predictions

- id 16 (false negative): hard for rules: serializer touches FK, view queryset not shown
- id 41 (false negative): related object copied to a variable first, then read
- id 42 (false negative): loop over a helper's queryset, FK access per row
- id 43 (false negative): prefetch_related on the wrong relation, customer still lazy
- id 44 (false negative): class-based view context, FK access over object_list
- id 47 (false negative): select_related covers customer but not customer.address
- id 48 (false negative): async for with FK access
- id 49 (false negative): DRF serializer source across FK, viewset queryset has no select_related
- id 50 (false negative): admin list_display method reads FK, no list_select_related
- id 52 (false negative): query on a stored queryset variable inside the loop

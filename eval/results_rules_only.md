# Results: Rules only

| Set | Cases | Precision | Recall | F1 | FP rate | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|---|
| easy | 40 | 0.93 | 0.93 | 0.93 | 0.04 | 13 | 1 | 1 | 25 |
| hard | 25 | 0.75 | 0.25 | 0.38 | 0.08 | 3 | 1 | 9 | 12 |
| all | 65 | 0.89 | 0.62 | 0.73 | 0.05 | 16 | 2 | 10 | 37 |

## Wrong predictions

- id 16 (false negative): hard for rules: serializer touches FK, view queryset not shown
- id 36 (false positive): debatable: query in loop over 2 fixed items (bounded, 2 queries)
- id 41 (false negative): related object copied to a variable first, then read
- id 42 (false negative): loop over a helper's queryset, FK access per row
- id 43 (false negative): prefetch_related on the wrong relation, customer still lazy
- id 44 (false negative): class-based view context, FK access over object_list
- id 47 (false negative): select_related covers customer but not customer.address
- id 48 (false negative): async for with FK access
- id 49 (false negative): DRF serializer source across FK, viewset queryset has no select_related
- id 50 (false negative): admin list_display method reads FK, no list_select_related
- id 52 (false negative): query on a stored queryset variable inside the loop
- id 54 (false positive): query inside loop but runs at most once (break)

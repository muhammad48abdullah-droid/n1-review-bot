# Results: rules only

- Cases: 40
- TP 13 | FP 1 | FN 1 | TN 25
- Precision: 0.93
- Recall: 0.93
- F1: 0.93
- False-positive rate: 0.04

## Wrong predictions

- id 16 (false negative): hard for rules: serializer touches FK, view queryset not shown
- id 36 (false positive): debatable: query in loop over 2 fixed items (bounded, 2 queries)

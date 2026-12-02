# Eval v3 congelado

- UTC: `2026-12-02T07:12:56.828999+00:00`
- SHA-256 anterior v2 `golden.jsonl`: `de9476828718035e0b53d8d0d53eb3406774c9c09deba22fd1efd889d14558f6`
- SHA-256 `golden.jsonl`: `c773b5e11da2fb1de2728111eb07dd723f1ead3d1b2f4b3d935b91b120630bed`
- SHA-256 `artifacts/chunks.jsonl`: `10d6d635d1d11bd1d95d6834226dae8629a99862d2bfc68f414146ab43eb3e28`
- SHA-256 `data/corpus-manifest.json`: `d4c040132f3bb5f44a403391e273807c974bef6de552ba17d9ba864216b97089`
- Preguntas: `50` (38 contestables; 12 no contestables).
- Categorías sin cambio: `{'acl_negative': 4, 'ambiguous_underspecified': 5, 'exact_code_form_id': 6, 'long_manual_synthesis': 5, 'near_domain_out_of_corpus': 5, 'revision_addendum_confuser': 6, 'table_cell': 6, 'tenant_negative': 3, 'vocabulary_mismatch': 10}`.
- Texto de preguntas cambiado: `0`.
- Estado: FROZEN antes de la primera corrida de retrieval v3.

## Cambios v2 → v3

Los IDs content-derived se remapearon desde los 223 facts y las secciones reales. Las cinco síntesis dejaron de apuntar a identificadores inyectados `Pxx-A` y ahora exigen tres secciones nominales distantes; ninguna pregunta visible mencionaba esos IDs, por lo que no fue necesario reescribir texto ni categoría.

- `q01`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q02`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q03`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q04`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q05`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q06`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q07`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q08`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q09`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q10`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q11`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q12`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q13`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q14`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q15`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q16`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q17`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q18`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q19`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q20`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q21`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q22`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q23`: gold 5→1, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q24`: gold 5→1, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q25`: gold 10→2, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q26`: gold 5→1, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q27`: gold 5→1, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q28`: gold 5→1, required 0→0, confusers 5→1; texto/categoría sin cambio.
- `q29`: gold 3→3, required 3→3, confusers 0→0; texto/categoría sin cambio.
- `q30`: gold 3→3, required 3→3, confusers 0→0; texto/categoría sin cambio.
- `q31`: gold 3→3, required 3→3, confusers 0→0; texto/categoría sin cambio.
- `q32`: gold 3→3, required 3→3, confusers 0→0; texto/categoría sin cambio.
- `q33`: gold 3→3, required 3→3, confusers 0→0; texto/categoría sin cambio.
- `q34`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q35`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q36`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q37`: gold 5→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q38`: gold 1→1, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q39`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q40`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q41`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q42`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q43`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q44`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q45`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q46`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q47`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q48`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q49`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.
- `q50`: gold 0→0, required 0→0, confusers 0→0; texto/categoría sin cambio.

## Correcciones posteriores

Ninguna. Cualquier corrección futura debe registrar motivo, hash anterior, hash nuevo y UTC antes de volver a medir.

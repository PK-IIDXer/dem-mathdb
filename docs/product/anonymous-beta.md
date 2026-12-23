# Anonymous beta

## PostgreSQL workspace capacity

| Resource | Default limit |
| --- | ---: |
| Formulas | 100,000 |
| Theorems | 4,000 |
| Proof steps | 200,000 |
| Database size | 1 GiB |

At any limit, the anonymous beta keeps reads available and rejects writes with
HTTP 503 and the `beta.full` error code. Capacity measurements are cached for
60 seconds.

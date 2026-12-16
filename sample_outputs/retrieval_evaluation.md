# Retrieval evaluation

18 labelled questions over 82 chunks. Hit@4: correct document in the top 4. MRR: mean reciprocal rank of the correct document. Top-1 has answer: the first chunk contains the expected fact.

| Strategy | Hit@4 | MRR | Top-1 has answer |
|---|---|---|---|
| vector only | 1.00 | 1.00 | 0.94 |
| bm25 only | 0.89 | 0.82 | 0.72 |
| hybrid (RRF) | 1.00 | 0.89 | 0.78 |
| hybrid + rerank | 1.00 | 1.00 | 0.94 |

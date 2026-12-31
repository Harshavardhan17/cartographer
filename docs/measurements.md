# Measurements

Model: nvidia/nemotron-3-super-120b-a12b:free
Ratio: 2.58 characters per token
Date: 2026-10-14

| repo | commit | files | characters | estimated tokens |
|---|---|---|---|---|
| cartographer | fe80881fcf2890377abbb8e2e26d0fde2d7d1b6d | 16 | 109528 | 42470 |
| click | 8b19813f2bfca99f1018a587a8cf54fc959f2e5d | 142 | 1239879 | 480769 |

## End-to-end runs

| repo | commit | model | characters | calls | tokens in | tokens out | turns used |
|---|---|---|---|---|---|---|---|
| click | 8b19813f2bfca99f1018a587a8cf54fc959f2e5d | nvidia/nemotron-3.5-super-vl:free | 1239879 | 15 | 686761 | 5326 | 13 of 14 |
| httpx | 26d48e0634e6ee9cdc0533996db289ce4b430177 | nvidia/nemotron-3.5-super-vl:free | 774441 | 9 | 211807 | 6745 | 6 of 6 |
| click | 8b19813f2bfca99f1018a587a8cf54fc959f2e5d | nvidia/nemotron-3.5-super-vl:free (symbol) | 1239879 | 18 | 503755 | 10611 | 14 of 14 |

All runs: 31 December 2026. The first two used the `coarse` toolset. The httpx run was limited to six turns and produced no map:
the synthesis reply hit the 2048-token output cap twice, and the run was stopped before a
third attempt. Its token counts are summed from the usage field of each response.

The `symbol` run also produced no map: the synthesis reply hit the same cap three times. Its token
counts are summed the same way. The comparison is in `docs/tool-design.md`.

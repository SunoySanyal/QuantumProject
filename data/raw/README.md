# Raw third-party data (not committed)

Files here are git-ignored; only this README is tracked. `scripts/make_instances.py` converts them
into `data/instances/biqmac/*.json` (which *are* committed).

| File | Source | Published optimum (MaxCut) |
|---|---|---|
| `t2g10_5555` | https://biqmac.aau.at/library/mac/ising/t2g10_5555 | 6049461 |
| `ising2.5-100_5555` | https://biqmac.aau.at/library/mac/ising/ising2.5-100_5555 | 2460049 |

Optima are from the Biq Mac library documentation, https://biqmac.aau.at/biqmaclib.pdf (Ising
instances by F. Liers). Format: first line `n m`, then one `u v w` line per edge, 1-indexed,
integer weights.

To re-download (PowerShell):

```powershell
foreach ($f in "t2g10_5555", "ising2.5-100_5555") { Invoke-WebRequest "https://biqmac.aau.at/library/mac/ising/$f" -OutFile "data/raw/$f" }
```

# Architecture

```mermaid
flowchart LR
    bls_src(["bls.gov"])
    hmda_src(["files.ffiec.cfpb.gov"])
    cache[/".cache/"/]

    subgraph lake["lake · DuckLake (duckdata/catalog.sqlite + parquet)"]
        subgraph bls["bls"]
            bls_raw[("bls.raw<br/>oe_* · ce_* · sm_* · qcew_*")]
            bls_data[("bls.data<br/>oews_national · oews_geo")]
        end
        subgraph hmda["hmda"]
            hmda_raw[("hmda.raw<br/>lar · ts")]
        end
    end

    bls_src -- "dd-scrape" --> cache
    hmda_src -- "dd-scrape" --> cache
    cache --> bls_raw
    cache --> hmda_raw
    bls_raw -- "dd-clean" --> bls_data
```

# Architecture

## Conceptual

```mermaid
flowchart LR
    src(["source"])
    cache[/".cache/"/]

    subgraph lake["lake"]
        subgraph source["&lt;source&gt;"]
            subgraph raw["raw"]
                raw_ds[("&lt;dataset&gt;")]
            end
            subgraph data["data"]
                data_ds[("&lt;dataset&gt;")]
            end
        end
    end

    src -- "dd-scrape" --> cache
    cache --> raw_ds
    raw_ds -- "dd-clean" --> data_ds
```

## Materialized

```mermaid
flowchart LR
    bls_src(["bls.gov"])
    hmda_src(["files.ffiec.cfpb.gov"])
    cache[/".cache/"/]

    subgraph lake["lake · DuckLake (duckdata/catalog.sqlite + parquet)"]
        subgraph bls["bls"]
            subgraph bls_raw["bls.raw"]
                raw_oews[("oews<br/>oe_*")]
                raw_ces[("ces<br/>ce_*")]
                raw_sae[("sae<br/>sm_*")]
                raw_qcew[("qcew<br/>qcew_*")]
            end
            subgraph bls_data["bls.data"]
                data_oews[("oews<br/>oews_national · oews_geo")]
            end
        end
        subgraph hmda["hmda"]
            subgraph hmda_raw["hmda.raw"]
                raw_hmda[("hmda<br/>lar · ts")]
            end
        end
    end

    bls_src -- "dd-scrape" --> cache
    hmda_src -- "dd-scrape" --> cache
    cache --> raw_oews
    cache --> raw_ces
    cache --> raw_sae
    cache --> raw_qcew
    cache --> raw_hmda
    raw_oews -- "dd-clean" --> data_oews
```

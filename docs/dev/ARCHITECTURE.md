# Architecture

## Conceptual

```mermaid
flowchart LR
    src(["source<br/>one publisher, many datasets"])
    cache[/".cache/"/]

    subgraph lake["lake"]
        subgraph source["schema lake.&lt;source&gt;"]
            subgraph raw["nested schema lake.&lt;source&gt;.raw"]
                raw_a[("&lt;dataset a&gt;<br/>tables as published")]
                raw_b[("&lt;dataset b&gt;<br/>tables as published")]
                raw_n[("...")]
            end
            subgraph data["nested schema lake.&lt;source&gt;.data"]
                data_a[("&lt;dataset a&gt;<br/>analysis-ready tables")]
                data_b[("&lt;dataset b&gt;<br/>analysis-ready tables")]
                data_n[("...")]
            end
        end
    end

    src -- "dd-scrape" --> cache
    cache --> raw_a
    cache --> raw_b
    cache --> raw_n
    raw_a -- "dd-clean" --> data_a
    raw_b -- "dd-clean" --> data_b
    raw_n -- "dd-clean" --> data_n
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
                data_ces[("ces<br/>ces_monthly · ces_annual")]
                data_qcew[("qcew<br/>qcew_quarterly · qcew_annual")]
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
    raw_ces -- "dd-clean" --> data_ces
    raw_qcew -- "dd-clean" --> data_qcew
```

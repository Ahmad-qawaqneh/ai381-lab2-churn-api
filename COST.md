# Lab 5 — Monthly Azure deployment cost

Estimate date: 2026-12-18. Region: East US. Currency: USD. Pay-as-you-go, no reservation or negotiated discount. Estimates are for a small experimental deployment, before taxes. Source: [Azure Pricing Calculator](https://azure.microsoft.com/en-us/pricing/calculator/).

| Component | AKS (monthly) | Azure Container Apps (monthly) |
|---|---:|---:|
| Cluster management, No SLA (free, non-production) | $0.00 | Included |
| Two Linux D4as v5 nodes, 4 vCPUs and 16 GB each, 730 hours/month | $251.12 | — |
| Two Standard SSD E10 OS disks, 128 GB each | $19.20 | Included |
| Standard Load Balancer, one rule, 10 GB/month processed | $18.30 | HTTP ingress included |
| Consumption compute and requests | — | $1.08 |
| Azure Monitor, 0.04 GB/day Analytics logs (about 1.2 GB/month), one month retention | $0.00 | $0.00 |
| **Estimated total per month** | **$288.62** | **$1.08** |

## Usage assumptions

- The AKS nodes remain on for the entire month. Four-vCPU nodes satisfy the current [AKS system node pool requirements](https://learn.microsoft.com/azure/aks/use-system-pools). The free management tier has no uptime SLA.
- Container Apps uses the Consumption plan with 0.5 vCPU and 1 GiB RAM per replica, minimum zero replicas, one million requests/month, one concurrent request per replica, and an assumed 432 ms billable execution time per request. This gives 432,000 active replica-seconds (120 replica-hours), 216,000 vCPU-seconds and 432,000 GiB-seconds.
- The [Container Apps monthly free grant](https://azure.microsoft.com/en-us/pricing/details/container-apps/) covers 180,000 vCPU-seconds, 360,000 GiB-seconds and two million requests. The calculator estimates $1.08 for the usage beyond that grant, assuming it is otherwise unused.
- The Azure Monitor calculator returned $0.00 for the assumed log volume. Additional metric ingestion, higher log volumes, internet egress, public IP addresses, registry charges, and other optional services are excluded. Both estimates represent alternative deployments, so the totals should not be added together.

## Recommendation

AKS is appropriate when a team needs direct Kubernetes control, many services, and continuously available capacity. Container Apps is economical for an intermittent churn prediction service because it can scale to zero and avoid paying for idle nodes. When requests arrive after a period of inactivity, a cold start may increase latency, while continuously active workloads and multiple replicas can increase Container Apps costs.

# Lab 6 — LLM serving and cost (Option B)

Both tests ran locally. The [GitHub Actions build](https://github.com/Ahmad-qawaqneh/ai381-lab2-churn-api/actions/runs/51671128351) published `ghcr.io/ahmad-qawaqneh/ai381-lab2-churn-api-llm:7413aff`. The cloud-size run used this image at `http://localhost:8003/v1` with 2 vCPUs, 4 GiB RAM and no GPU.

| Setup | Model | Concurrent requests | Median TTFT (s) | Worst TTFT (s) | Total generated tokens/s | USD per 1M generated tokens |
|---|---|---:|---:|---:|---:|---:|
| Local RTX 5070 | qwen3:4b-instruct | 1 | 0.03 | 0.04 | 156.0 | N/A |
| Local RTX 5070 | qwen3:4b-instruct | 4 | 0.03 | 17.36 | 35.3 | N/A |
| Cloud-size CPU | qwen2.5:3b | 1 | 0.21 | 0.29 | 5.4 | $11.08 |
| Cloud-size CPU | qwen2.5:3b | 4 | 19.50 | 19.80 | 10.2 | $5.86 |

TTFT means time to first token. At four concurrent requests, the CPU served more tokens per second overall, cutting estimated cost per million by 47%. The median wait for the first token rose from 0.21 to 19.50 seconds. One request at a time gave better responsiveness for interactive use. Both the hardware and model changed between setups, so the difference cannot be attributed to hardware alone.

## GPU repeat runs during monitoring

The last three complete Part 7 runs used the same RTX 5070, model and gateway as Part 1. The table reports the average of the three throughput readings at each concurrency level.

| Concurrent requests | Run 1 (tokens/s) | Run 2 (tokens/s) | Run 3 (tokens/s) | Mean (tokens/s) | Worst TTFT across these runs (s) |
|---|---:|---:|---:|---:|---:|
| 1 | 166.9 | 165.6 | 166.1 | 166.2 | 0.03 |
| 4 | 513.2 | 529.1 | 558.4 | 533.6 | 0.06 |

At concurrency 4, the initial 35.3 tokens/s and 17.36 s worst TTFT did not recur in these three runs. The cause remains unknown. The benchmark measures throughput during active requests, while Grafana averages the gateway counter over a minute, including pauses between runs.

## Cost assumptions and startup

The lab's Azure Container Apps estimate is $0.216 per active hour. This simulation incurred no Azure charges. The benchmark computes `0.216 × 1,000,000 / (3600 × aggregate tokens per second)` using unrounded throughput. These estimates assume sustained load. No hourly price was assigned to the local GPU.

With the image already downloaded, the first successful check of `/v1/models` came after 5.46 seconds. Polling every five seconds limits precision. This measures endpoint readiness, and the first generation may still need time to load the model. Scaling to zero saves idle compute charges but adds startup delay to the next request.

For occasional traffic, a hosted API can be cheaper when its combined input and output fees are less than the cost of keeping a server available between requests.

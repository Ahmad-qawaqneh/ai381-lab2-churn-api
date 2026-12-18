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

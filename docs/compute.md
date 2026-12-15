# Compute record

The RunPod Secure Cloud RTX PRO 6000 Blackwell Server Edition charged $2.69/hour. The Community Cloud request encountered a capacity error. The cloud instance ran the original BF16 model and three rank-8 LoRA conditions. Its large n-gram embedding stayed in CPU memory. The instances of the primary, format-only, and scope-diverse adapters were saved, reloaded for evaluation, and verified against the original remote weight hashes. The exact cloud scripts and dependency versions are archived under runs/cloud-01.

RunPod's settled, itemized charge for the pod was **$2.49**, including $2.47 GPU and $0.02 storage. The verified prepaid balance went from $18.7251 to $16.2344. The provider recorded an empty pod list after termination. The immediate post-termination balance had not yet included all usage.

Local inference uses the workstation's quantized Qwen4 model, with request-specific LoRA settings. The initial local window ended December 13, 2026 at 6:10 PM Pacific.


## Authority follow-up

The December 14–15 follow-up ran on the local RTX 5080 with automatic layer placement and host memory for weights that exceeded GPU memory. The local run used the same server process for the model comparisons. All breadth checks, output replay, archive verification, and SQLite reference checks ran on local compute. New RunPod charges for the follow-up were **$0**.

The environment snapshot has the runtime version, profile, hardware, and base shard and adapter checksums. Reported inference medians use the server's prompt-processing and generation times. Concurrent requests during the reasoning controls can wait in the local queue before those timings begin. [Environment snapshot](../runs/followup/environment.txt)


The release contains 1,090 archived trials, including deterministic controls and repeated layouts. Of these, 703 archive rows record model responses with server timings. They total 720,640 prompt tokens and 79,401 completion tokens. The run ledger gives the individual archive sizes and digests. [Run ledger](../runs/followup/session.json)

Across the 60 main trials, the server processing totals and fully supported decisions were:

| Method | Server minutes | Exact decisions | Exact decisions per server minute |
|---|---:|---:|---:|
| Stock Qwen4 | 30.43 | 10 | 0.33 |
| Scope-diverse LoRA | 30.78 | 13 | 0.42 |
| Open quote extraction | 100.37 | 36 | 0.36 |
| Gated span extraction | 11.91 | 54 | 4.53 |

These totals sum request processing time over the same histories and layouts. They describe the tested workstation profile.

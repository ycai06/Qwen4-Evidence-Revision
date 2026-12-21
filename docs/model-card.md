# Qwen4-35B-A3B evidence revision LoRA

The follow-up adapter is a rank-8 LoRA for the Qwen4-35B-A3B checkpoint at revision c93e56b88723044caa5fb44d752795e41f7a0cc8. It predicts capability states, citations, and a deployment recommendation when inventory evidence changes. It was trained with one epoch over 864 examples, using 1,024,000 trainable query and value projection parameters.

- [Adapter weights](../runs/cloud-01/scope-diversity/adapter/adapter_model.safetensors)
- [Adapter configuration](../runs/cloud-01/scope-diversity/adapter/adapter_config.json)
- [Exact experiment settings and limitations](protocol.md)
- [Evaluation report](../runs/report.md)

The original revision, format-only control, and scope-diverse adapters use the same Apache-2.0 base checkpoint. The adapters themselves are released under the repository's [MIT license](../LICENSE). The upstream license credits Copyright 2026 Alibaba Cloud. [Base-model attribution and pinned source](../licenses/README.md) · [Upstream license copy](../licenses/Qwen4-35B-A3B.txt)

When testing in BF16, the adapter got 72/72 supported decisions on the original generated test, 48/48 on the new generated multi-component test, and 6/8 on the hand-written audit. Under an alternate response contract, it got 34/36 generated decisions and 5/8 audit decisions. The first LoRA scored 36/48 on the new multi-component test and 7/8 on the audit under the alternate contract. Thus the follow-up adapter improved the generated update-scope task, with a trade-off on this small schema-transfer audit.

The release-note facts come from official sources. The deployments and inventory histories are simulated. These results do not establish that the adapter safely reviews arbitrary real deployments. Use the explicit provenance and decision checks in the program when they apply.

The BF16 checkpoint was reloaded using the PEFT injection pattern in transfer.py. The custom GGUF export targets this study's Q/V projections and the matching qwen4exp base. Standard automatic adapter loading across engines was not verified.

# Qwen4 base-model attribution

The original revision LoRA, format-only control LoRA, and scope-diverse LoRA were trained against `Qwen/Qwen4-35B-A3B` at revision `c93e56b88723044caa5fb44d752795e41f7a0cc8`. Their weights are learned low-rank updates to the base model’s attention query and value projections and are distributed as separate adapter files. [Pinned upstream checkpoint](https://huggingface.co/Qwen/Qwen4-35B-A3B/tree/c93e56b88723044caa5fb44d752795e41f7a0cc8)

The upstream base model is released under Apache-2.0. Its license text credits Copyright 2026 Alibaba Cloud. The local copy retains that notice and normalizes line endings. [Upstream license](https://huggingface.co/Qwen/Qwen4-35B-A3B/resolve/c93e56b88723044caa5fb44d752795e41f7a0cc8/LICENSE) · [Local license copy](Qwen4-35B-A3B.txt)

- [Original revision LoRA configuration](../runs/cloud-01/adapter/adapter_config.json)
- [Format-only control LoRA configuration](../runs/cloud-01/control/adapter/adapter_config.json)
- [Scope-diverse LoRA configuration](../runs/cloud-01/scope-diversity/adapter/adapter_config.json)

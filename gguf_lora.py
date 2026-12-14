"""Export this study's Qwen4 attention LoRA to the matching local GGUF model."""

import argparse
import json
import re
import struct
from pathlib import Path

import numpy as np
from gguf import GGUFReader, GGUFWriter

HF_NAME = re.compile(
    r"model\.language_model\.layers\.(\d+)\.self_attn\.([qv])_proj\.lora_([AB])\.weight"
)


def read_peft(adapter):
    with adapter.open("rb") as f:
        header_size = struct.unpack("<Q", f.read(8))[0]
        if header_size > 512 * 1024:
            raise ValueError("Unexpectedly large adapter header")
        fields = json.loads(f.read(header_size))
        contents = f.read()
    result = {}
    for key, description in fields.items():
        if key == "__metadata__":
            continue
        shape = description["shape"]
        start, end = description["data_offsets"]
        if (
            description["dtype"] != "F32"
            or len(shape) != 2
            or not (0 <= start < end <= len(contents))
        ):
            raise ValueError(f"Unsupported tensor {key}")
        result[key] = np.frombuffer(contents, dtype="<f4", count=-1, offset=start)[
            : (end - start) // 4
        ].reshape(shape)
    return result


def convert(adapter, weights, target):
    config = json.loads((adapter / "adapter_config.json").read_text())
    if config["base_model_name_or_path"] != "Qwen/Qwen4-35B-A3B" or config.get(
        "use_rslora", False
    ):
        raise ValueError("This export supports the study's Qwen4 LoRA configuration")
    rank = config["r"]
    tensors = read_peft(adapter / "adapter_model.safetensors")
    parents = {}
    checked_architecture = False
    for path in weights:
        base = GGUFReader(path)
        architecture = base.get_field("general.architecture")
        if architecture is not None:
            if architecture.parts[architecture.data[0]].tobytes() != b"qwen4exp":
                raise ValueError(f"Expected qwen4exp architecture in {path}")
            checked_architecture = True
        parents.update({item.name: tuple(item.shape) for item in base.tensors})
    if not checked_architecture:
        raise ValueError("The base GGUF header is required")
    paired = {}
    for name, tensor in tensors.items():
        parsed = HF_NAME.fullmatch(name)
        if parsed is None:
            raise ValueError(f"Unsupported adapter target {name}")
        layer, projection, side = parsed.groups()
        target_name = f"blk.{layer}.attn_{projection}.weight"
        paired.setdefault(target_name, {})[side] = tensor
    if not paired:
        raise ValueError("Adapter does not contain any Q/V weights")
    writer = GGUFWriter(target, "qwen4exp")
    writer.add_type("adapter")
    writer.add_string("adapter.type", "lora")
    writer.add_float32("adapter.lora.alpha", float(config["lora_alpha"]))
    for name, matrices in sorted(paired.items()):
        if name not in parents or matrices.keys() != {"A", "B"}:
            raise ValueError(f"Missing base tensor or LoRA matrix for {name}")
        input_width, output_width = parents[name]
        if matrices["A"].shape != (rank, input_width) or matrices["B"].shape != (
            output_width,
            rank,
        ):
            raise ValueError(f"Bad LoRA matrix shape for {name}")
        writer.add_tensor(name + ".lora_a", np.ascontiguousarray(matrices["A"]))
        writer.add_tensor(name + ".lora_b", np.ascontiguousarray(matrices["B"]))
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    print(f"Wrote {len(tensors)} LoRA matrices to {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("adapter", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    convert(args.adapter, args.base, args.output)

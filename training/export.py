"""Step 4: save the model for the server (ONNX) and for a future phone version (ORT).

python -m training.export --run training/runs/first --out training/exports/first

Both files must give the same numbers as the PyTorch model, or nothing is saved as finished.
The phone file (.ort) is for "ONNX Runtime Mobile". It is not used in the app yet.
"""
import argparse
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch

from training.common import file_sha256, load_photo, preprocess, read_csv, read_json, write_json
from training.train import build_model

MAX_DIFFERENCE = 1e-3  # allowed difference in the raw scores


def test_inputs(config, count=8):
    """A few real validation photos, plus random numbers as a hard case."""
    size = config["image_size"]
    rows = [r for r in read_csv(config["splits"]) if r["split"] == "val"][:count]
    inputs = [preprocess(load_photo(Path(config["images"]) / r["path"]), size) for r in rows]
    inputs.append(np.random.default_rng(0).normal(size=(3, size, size)).astype(np.float32))
    return [x[None] for x in inputs]


def biggest_difference(model, path, inputs):
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    with torch.no_grad():
        return max(float(np.abs(model(torch.from_numpy(x)).numpy()
                                - session.run(None, {"image": x})[0]).max()) for x in inputs)


def save_phone_version(onnx_path, ort_path):
    options = ort.SessionOptions()
    # "Basic" changes only: the result works on every kind of processor.
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    options.optimized_model_filepath = str(ort_path)
    options.add_session_config_entry("session.save_model_format", "ORT")
    ort.InferenceSession(str(onnx_path), options, providers=["CPUExecutionProvider"])


def main():
    parser = argparse.ArgumentParser(description="Export the model")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    checkpoint_id = file_sha256(args.run / "best.pt")
    if not (args.run / "calibration.json").exists():
        raise SystemExit("Run training.evaluate first: the export needs calibration.json.")
    calibration = read_json(args.run / "calibration.json")
    if calibration["checkpoint_sha256"] != checkpoint_id:
        raise SystemExit("calibration.json belongs to another model. Run training.evaluate again.")
    if (args.out / "model.json").exists():
        raise SystemExit(f"{args.out} already has a model. Choose another --out folder.")

    saved = torch.load(args.run / "best.pt", map_location="cpu", weights_only=True)
    config, classes = saved["config"], saved["classes"]
    model = build_model(config["model"], len(classes), pretrained=False)
    model.load_state_dict(saved["model"])
    model.eval()

    args.out.mkdir(parents=True, exist_ok=True)
    onnx_path, ort_path = args.out / "model.onnx", args.out / "model.ort"
    inputs = test_inputs(config)
    torch.onnx.export(model, (torch.from_numpy(inputs[0]),), str(onnx_path), dynamo=True,
                      input_names=["image"], output_names=["scores"], external_data=False)
    save_phone_version(onnx_path, ort_path)

    differences = {}
    for path in (onnx_path, ort_path):
        difference = biggest_difference(model, path, inputs)
        differences[path.name] = difference
        print(f"{path.name}: {path.stat().st_size / 1e6:.1f} MB, biggest difference {difference:.6f}")
        if difference > MAX_DIFFERENCE:
            raise SystemExit(f"{path.name} does not match the PyTorch model. Do not use it.")

    # model.json is written last. Without it the server refuses to load the folder.
    write_json(args.out / "model.json", {
        "version": f"{args.run.name}-{checkpoint_id[:8]}",
        "model": config["model"],
        "classes": classes,
        "image_size": config["image_size"],
        "temperature": calibration["temperature"],
        "threshold": calibration["threshold"],
        "checkpoint_sha256": checkpoint_id,
        "onnx_sha256": file_sha256(onnx_path),
        "ort_sha256": file_sha256(ort_path),
        "biggest_difference": differences,
    })
    print(f"Saved to {args.out}. No crop is switched on until training.release_check says so.")


if __name__ == "__main__":
    main()

import torch
from fastapi_seg.backend.app.seg.model.PN2 import PN2Seg
from collections import OrderedDict
import os


def load_state_dict_ddp(model, state_dict):
    weight = OrderedDict()
    for key, value in state_dict.items():
        if key.startswith("module."):
            key = key[7:]
        weight[key] = value
    model.load_state_dict(weight, strict=True)
    return model


def load_model(model_name="pn2"):
    if model_name == "pn2":
        model = PN2Seg(n_classes=6, in_channels=3)
    else:
        raise ValueError("Model not supported")
    model_dir = os.path.dirname(os.path.abspath(__file__))
    weight_path = os.path.join(model_dir, "checkpoint", f"{model_name}.pth.tar")
    weights = torch.load(weight_path, weights_only=False)
    state_dict = weights["state_dict"]
    model = load_state_dict_ddp(model, state_dict)
    return model


def get_model(model_name="pn2"):
    model = load_model(model_name=model_name)
    device = "cuda"
    model = model.to(device)
    return model


if __name__ == '__main__':
    model = get_model(model_name="pn2")
    print(model)
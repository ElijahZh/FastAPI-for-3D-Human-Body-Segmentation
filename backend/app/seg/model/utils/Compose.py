import inspect
from typing import Sequence
import collections
from fastapi_seg.backend.app.seg.model.utils.Transform import Transform
from copy import deepcopy


class Compose:
    def __init__(self, cfg: Sequence | dict = None):
        cfg = deepcopy(cfg)
        if cfg is None:
            self.cfg = []
        elif isinstance(cfg, dict):
            self.cfg = [cfg]
        elif isinstance(cfg, Sequence):
            self.cfg = cfg
        else:
            raise TypeError(f"type {type(cfg)} is not supported in Compose.")

        self.transform = Transform()
        self.transform_callable_list = []
        for val in self.cfg:
            if isinstance(val, collections.abc.Callable):
                self.transform_callable_list.append(val)
            elif isinstance(val, dict):
                if "name" not in val:
                    raise ValueError(f"Key `name` is required in transform dictionary, but {val} does not have it")
                string_name = val.pop("name")
                self.transform_callable_list.append(self.transform(transform_name=string_name, **val))
            else:
                raise TypeError(f"type {type(val)} is not supported in transform.")

    def append(self, value: dict | collections.abc.Callable) -> None:
        if isinstance(value, dict):
            string_name = value.pop("name")
            value = self.transform(transform_name=string_name, **value)
        self.transform_callable_list.append(value)

    def insert(self, index: int, value: dict | collections.abc.Callable) -> None:
        if isinstance(value, dict):
            string_name = value.pop("name")
            value = self.transform(transform_name=string_name, **value)
        self.transform_callable_list.insert(index, value)

    def __call__(self, data_dict: dict):
        for t in self.transform_callable_list:
            data_dict = t(data_dict)
        return data_dict

    def __str__(self):
        res = []
        for val in self.transform_callable_list:
            if val:
                if inspect.isfunction(val):
                    res.append(val.__name__)
                else:
                    res.append(val.__class__.__name__)

        return str(res)
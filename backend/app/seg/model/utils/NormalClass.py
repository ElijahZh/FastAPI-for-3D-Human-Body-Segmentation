import sys
import inspect

from fastapi_seg.backend.app.seg.model.utils import normal_class
from fastapi_seg.backend.app.seg.model.utils.StringInterface import StringInterface


class NormalClass(StringInterface):
    def __init__(self):
        self.normal_class_list = inspect.getmembers(sys.modules[normal_class.__name__], lambda m: inspect.isclass(m) and m.__module__ == normal_class.__name__)
        self.normal_dict = dict(self.normal_class_list)
        super().__init__(list(self.normal_dict.keys()))

    def __call__(self, name: str, *args, **kwargs):
        normal_key = self.get_key(name, "Normal Class")
        normal = self.normal_dict[normal_key](*args, **kwargs)
        return normal


if __name__ == '__main__':
    tmp = NormalClass()
    x = tmp(name="BatchNormal1d", num_features=100)
    print(x)
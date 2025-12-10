import sys
import inspect

from fastapi_seg.backend.app.seg.model.utils import active_class
from fastapi_seg.backend.app.seg.model.utils.StringInterface import StringInterface


class ActiveClass(StringInterface):
    def __init__(self):
        self.active_class_list = inspect.getmembers(sys.modules[active_class.__name__], lambda m: inspect.isclass(m) and m.__module__ == active_class.__name__)
        self.active_dict = dict(self.active_class_list)
        super().__init__(list(self.active_dict.keys()))

    def __call__(self, name: str, *args, **kwargs):
        active_key = self.get_key(name, "Active Class")
        active = self.active_dict[active_key](*args, **kwargs)
        return active


if __name__ == '__main__':
    tmp = ActiveClass()
    x = tmp(name="relu")
    print(x)
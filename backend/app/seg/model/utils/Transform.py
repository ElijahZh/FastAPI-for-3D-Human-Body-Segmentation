import sys, inspect
from segmentation.utils.StringInterface import StringInterface
from fastapi_seg.backend.app.seg.model.utils.augmentation_class import TRANSFORMS

class Transform(StringInterface):
    def __init__(self):
        self.transform_registry = TRANSFORMS
        super().__init__(string_list=self.transform_registry.list_items())

    def __call__(self, transform_name: str, *args, **kwargs):
        transform_key = self.get_key(transform_name, "Transform Function")
        transform_callable = self.transform_registry[transform_key](*args, **kwargs)
        return transform_callable
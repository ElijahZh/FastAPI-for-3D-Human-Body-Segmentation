grid_size = 0.005
train_transform = [
    dict(name="NormalizeCoord"),
    dict(name="NormalizeNormal"),
    dict(name="GridSample", grid_size=grid_size, return_relative=False),
    dict(name="RandomRotate", angle=(-1/12, 1/12), apply_p=0.5),
    dict(name="RandomScale", apply_p=0.5),
    dict(name="RandomJitter", apply_p=0.5),
    dict(name="RandomTranslate", translate_range=(-0.1, 0.1), apply_p=0.5),
    dict(name="FinalFeatures", feat="norm", remove="grid_coord", add_offset=True),
    dict(name="ToTensor"),
]


val_transform = [
    dict(name="NormalizeCoord"),
    dict(name="NormalizeNormal"),
    dict(name="GridSample", grid_size=grid_size, return_relative=False),
    dict(name="FinalFeatures", feat="norm", remove="grid_coord", add_offset=True),
    # dict(name="FinalFeatures", feat="norm", remove=None),
    dict(name="ToTensor"),
]

test_transform = [
    dict(name="NormalizeCoord"),
    dict(name="NormalizeNormal"),
]

test_voting = dict(aug=[[dict(name="RandomScale", scale=[0.95, 0.95], apply_p=1.0)],
                        [dict(name="RandomScale", scale=[1.0, 1.0], apply_p=1.0)],
                        [dict(name="RandomScale", scale=[1.05, 1.05], apply_p=1.0)],
                        [dict(name="RandomRotate", angle=(-1 / 12, -1 / 12), apply_p=1.0)],
                        [dict(name="RandomRotate", angle=(1 / 12, 1 / 12), apply_p=1.0)],
                        [dict(name="RandomTranslate", translate_range=(-0.05, -0.05), apply_p=1.0)],
                        [dict(name="RandomTranslate", translate_range=(0.05, 0.05), apply_p=1.0)],
                        ],
                   sampling=dict(name="GridSample", grid_size=grid_size, return_relative=False, mode="test"),
                   post=[dict(name="FinalFeatures", feat="norm", remove=["grid_coord", "norm"], add_offset=True),
                         dict(name="ToTensor")
                         ]
                   )

import numpy as np
import torch
import os
import open3d as o3d
import copy
from copy import deepcopy
import importlib
import inspect
from addict import Dict
from fastapi_seg.backend.app.seg.model.utils.Compose import Compose


Data3D = o3d.geometry.TriangleMesh | o3d.geometry.PointCloud

def move_to_center(data_3d: Data3D, middle=True, target_point=None, in_place=True):
    if target_point:
        center_coord = target_point
    else:
        if middle:
            max_coord = data_3d.get_max_bound()
            min_coord = data_3d.get_min_bound()
            center_coord = (max_coord + min_coord) / 2
        else:
            center_coord = data_3d.get_center()

    if in_place:
        data_3d.translate(-center_coord, relative=True)
    else:
        data_3d = copy.deepcopy(data_3d).translate(-center_coord, relative=True)

    return data_3d


def rotate_data_3d(data_3d: Data3D, degrees=(-np.pi / 2, np.pi, 0), center=(0, 0, 0), in_place=True):
    rotation_matrix = data_3d.get_rotation_matrix_from_axis_angle(degrees)

    if in_place:
        data_3d.rotate(rotation_matrix, center=center)
    else:
        data_3d = copy.deepcopy(data_3d).rotate(rotation_matrix)
    return data_3d


def read_preprocess_file(file, rotate_degrees=None):
    mesh = None
    if file.endswith(".obj") or file.endswith("ply"):
        mesh = o3d.io.read_triangle_mesh(file)

        mesh = move_to_center(mesh, middle=True, in_place=True)
        if rotate_degrees is not None:
            for d in rotate_degrees:
                mesh = rotate_data_3d(mesh, degrees=d, in_place=True)
        mesh.compute_vertex_normals()

        coord = np.asarray(mesh.vertices)
        norm = np.asarray(mesh.vertex_normals)
        data_dict = dict(coord=coord, norm=norm)

    elif file.endswith(".pth"):
        data = torch.load(file, weights_only=False)
        data_dict = dict(coord=data["coord"], norm=data["norm"])
    elif file.endswith(".npy"):
        data = np.load(file)
        data_dict = dict(coord=data["coord"], norm=data["norm"])
    else:
        raise NotImplementedError("Not supported file type")

    return mesh, data_dict


def get_compose(file_path):
    spec = importlib.util.spec_from_file_location("tmp", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config_dict = {name: value for name, value in vars(module).items() if not name.startswith('__') and
                   not inspect.ismodule(value) and not inspect.isfunction(value)}
    config = Dict(config_dict)
    transform = Compose(config.test_transform)
    test_aug = [Compose(val) for val in config.test_voting.aug]
    test_voxel = Compose(config.test_voting.sampling)
    test_post = Compose(config.test_voting.post)
    compose_data = Dict(transform=transform, test_aug=test_aug, test_voxel=test_voxel, test_post=test_post)
    return config, compose_data


def get_voting_data(data_dict, compose_data):
    transform = compose_data.transform
    test_aug = compose_data.test_aug
    test_voxel = compose_data.test_voxel
    test_post = compose_data.test_post

    data_dict = transform(data_dict)

    fragment_list = []
    data_dict_list = []
    for aug in test_aug:
        data_dict_list.append(aug(deepcopy(data_dict)))
    for data in data_dict_list:
        data_part_list = test_voxel(data)
        fragment_list += data_part_list

    for i in range(len(fragment_list)):
        fragment_list[i] = test_post(fragment_list[i])
        fragment_list[i]["offset"] = torch.LongTensor([len(fragment_list[i]["coord"])])

    return fragment_list
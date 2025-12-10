import numpy as np
import random
from fastapi_seg.backend.app.seg.model.utils.Registry import Registry
import sklearn.preprocessing as preprocessing
from collections.abc import Sequence, Mapping
import torch
from scipy.stats import truncnorm

TRANSFORMS = Registry("transforms")

@TRANSFORMS.register()
class NormalizeCoord:
    def __call__(self, data_dict: dict):
        if "coord" in data_dict.keys():
            centroid = np.mean(data_dict["coord"], axis=0)
            data_dict["coord"] -= centroid
            # m = np.max(np.sqrt(np.sum(data_dict["coord"] ** 2, axis=1)))
            m = np.sqrt(np.max(np.sum(data_dict["coord"] ** 2, axis=1)))
            data_dict["coord"] = data_dict["coord"] / m

        return data_dict

@TRANSFORMS.register()
class NormalizeNormal:
    def __call__(self, data_dict: dict):
        if "normal" in data_dict.keys():
            # preprocess.normalize handles zero divisor
            data_dict["normal"] = preprocessing.normalize(data_dict["normal"], norm='l2')

        return data_dict


@TRANSFORMS.register()
class PositiveShift:
    """
    move the points to make all values positive
    """
    def __call__(self, data_dict: dict):
        if "coord" in data_dict.keys():
            coord_min = np.min(data_dict["coord"], axis=0)
            data_dict["coord"] -= coord_min
        return data_dict


@TRANSFORMS.register()
class CenterShift:
    def __init__(self, mean: bool = False, apply_z: bool = True):
        self.mean = mean
        self.apply_z = apply_z

    def __call__(self, data_dict: dict) -> dict:
        if "coord" in data_dict.keys():
            if self.mean:
                shift = np.mean(data_dict["coord"], axis=0)
            else:
                x_min, y_min, z_min = data_dict["coord"].min(axis=0)
                x_max, y_max, z_max = data_dict["coord"].max(axis=0)
                if self.apply_z:
                    shift = [(x_min + x_max) / 2, (y_min + y_max) / 2, (z_min + z_max) / 2]
                else:
                    shift = [(x_min + x_max) / 2, (y_min + y_max) / 2, z_min]
            data_dict["coord"] -= shift
        return data_dict


@TRANSFORMS.register()
class RandomShift:
    def __init__(self, shift: tuple = ((-0.02, 0.02), (-0.02, 0.02), (0.02, 0.02)), apply_p: float = 1.0):
        self.shift = shift
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            shift_x = np.random.uniform(self.shift[0][0], self.shift[0][1])
            shift_y = np.random.uniform(self.shift[1][0], self.shift[1][1])
            shift_z = np.random.uniform(self.shift[2][0], self.shift[2][1])
            data_dict["coord"] += [shift_x, shift_y, shift_z]
        return data_dict


@TRANSFORMS.register()
class RandomRotate:
    def __init__(self,
                 angle: tuple = None,
                 center: tuple = None,
                 axis: str = 'y',
                 apply_p: float = 1.0,
                 ) -> None:

        self.angle = (-1, 1) if angle is None else angle
        self.center = center
        self.axis = axis
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        angle = np.random.uniform(self.angle[0], self.angle[1]) * np.pi
        rot_cos, rot_sin = np.cos(angle), np.sin(angle)
        if self.axis == 'x':
            rot_t = np.array([[1, 0, 0], [0, rot_cos, -rot_sin], [0, rot_sin, rot_cos]])
        elif self.axis == 'y':
            rot_t = np.array([[rot_cos, 0, rot_sin], [0, 1, 0], [-rot_sin, 0, rot_cos]])
        elif self.axis == 'z':
            rot_t = np.array([[rot_cos, -rot_sin, 0], [rot_sin, rot_cos, 0], [0, 0, 1]])
        else:
            raise NotImplementedError

        if "coord" in data_dict.keys():
            if self.center is None:
                # rotate by the center point
                x_min, y_min, z_min = data_dict["coord"].min(axis=0)
                x_max, y_max, z_max = data_dict["coord"].max(axis=0)
                center = [(x_min + x_max) / 2, (y_min + y_max) / 2, (z_min + z_max) / 2]
            else:
                center = self.center
            data_dict["coord"] -= center
            data_dict["coord"] = np.dot(data_dict["coord"], np.transpose(rot_t))
            data_dict["coord"] += center

        if "normal" in data_dict.keys():
            data_dict["normal"] = np.dot(data_dict["normal"], np.transpose(rot_t))

        return data_dict

@TRANSFORMS.register()
class RandomScale:
    def __init__(self, scale: list | tuple = (0.95, 1.05), anisotropic: bool = False, apply_p: float = 1.0) -> None:
        self.scale = scale
        self.anisotropic = anisotropic  # create separate scale parameters or only one parameter
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            scale = np.random.uniform(self.scale[0], self.scale[1], size=3 if self.anisotropic else 1)
            data_dict["coord"] *= scale
        return data_dict


@TRANSFORMS.register()
class RandomTranslate:
    def __init__(self, translate_range: tuple = (-0.2, 0.2), apply_p: float = 1.0):
        self.translate_range = translate_range
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            translate = np.random.uniform(self.translate_range[0], self.translate_range[1], size=3)
            data_dict["coord"] += translate
        return data_dict


@TRANSFORMS.register()
class RandomJitter:
    def __init__(self, sigma: float = 0.01, clip: float = 0.05, apply_p: float = 1.0):
        assert (clip > 0)
        self.sigma = sigma
        self.clip = clip
        self.apply_p = apply_p

    def __call__(self, data_dict):
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            jitter = np.clip(self.sigma * np.random.randn(data_dict["coord"].shape[0], 3), -self.clip, self.clip)
            data_dict["coord"] += jitter
        return data_dict


@TRANSFORMS.register()
class RandomFlip:
    def __init__(self, flip_axis: tuple = (0, 2), apply_p: float = 0.5) -> None:
        self.flip_axis = flip_axis
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        for axis in self.flip_axis:
            if np.random.rand() < self.apply_p:
                if "coord" in data_dict.keys():
                    data_dict["coord"][:, axis] = -data_dict["coord"][:, axis]
                if "normal" in data_dict.keys():
                    data_dict["normal"][:, axis] = -data_dict["normal"][:, axis]

        return data_dict


@TRANSFORMS.register()
class RandomDropout:
    def __init__(self, max_dropout_ratio: float = 0.2, apply_p: float = 0.5):
        self.max_dropout_ratio = max_dropout_ratio
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            n = len(data_dict["coord"])
            ratio = np.random.uniform(0, self.max_dropout_ratio)
            size = int(n * (1 - ratio))
            assert size > 0
            idx = np.random.choice(n, size, replace=False)
            for key, value in data_dict.items():
                if isinstance(value, (np.ndarray, Sequence)) and len(value) == n and "origin" not in key:
                    data_dict[key] = value[idx]

        return data_dict

@TRANSFORMS.register()
class GridSample:
    def __init__(self, grid_size=0.02, grid_number=None, sampling=True, method="random", return_relative=True, mode="train"):
        self.grid_number = grid_number
        self.grid_size = grid_size
        self.sampling = sampling
        self.method = method
        self.return_relative = return_relative
        self.mode = mode

    @staticmethod
    def _ravel_3d(arr_grid):
        assert arr_grid.ndim == 2 and arr_grid.shape[-1] == 3
        max_grid = np.max(arr_grid, axis=0)
        keys = arr_grid[:, 0] + arr_grid[:, 1] * (max_grid[0] + 1) + arr_grid[:, 2] * (max_grid[0] + 1) * (
                max_grid[1] + 1)
        return keys

    def __call__(self, data_dict: dict) -> dict | list:
        if "coord" in data_dict.keys():
            if self.grid_number is None:
                grid_coord = np.floor(data_dict["coord"] / self.grid_size).astype(int)
                grid_coord -= grid_coord.min(0)
            else:
                coord = data_dict["coord"]
                coord -= data_dict["coord"].min(axis=0)
                self.grid_size = coord.max(axis=0) / self.grid_number
                grid_coord = np.floor(data_dict["coord"] / self.grid_size).astype(int)
                grid_coord -= grid_coord.min(0)
                grid_coord = np.clip(grid_coord, a_min=np.array([0, 0, 0]), a_max=np.array(self.grid_number) - 1)

            if self.return_relative:
                # positive_coord = data_dict["coord"] - data_dict["coord"].min(axis=0)
                # print(data_dict["coord"].min(axis=0))
                # grid_center = (grid_coord + 0.5) * self.grid_size
                # data_dict["relative_coord"] = positive_coord - grid_center
                grid_center = (np.floor(data_dict["coord"] / self.grid_size).astype(int) + 0.5) * self.grid_size
                # normalized to -1, 1 range
                data_dict["relative_coord"] = (data_dict["coord"] - grid_center) * (2 / self.grid_size)



            data_dict["grid_coord"] = grid_coord

            if self.sampling:
                N = len(data_dict["coord"])
                if self.method == "random":
                    key = self._ravel_3d(grid_coord)
                    idx_sort = np.argsort(key)  # [min_key_index, ... max_key_index]
                    key_sort = key[idx_sort]
                    unique_keys, inverse, count = np.unique(key_sort, return_inverse=True, return_counts=True)

                    if self.mode != "test":
                        idx_select = np.cumsum(np.insert(count, 0, 0)[0:-1]) + np.random.randint(0, count.max(),
                                                                                                 count.size) % count
                        idx_unique = idx_sort[idx_select]
                        for key, value in data_dict.items():
                            if isinstance(value, (np.ndarray, Sequence)) and len(value) == N:
                                data_dict[key] = value[idx_unique]
                    else:
                        data_part_list = []
                        for i in range(count.max()):
                            idx_select = np.cumsum(np.insert(count, 0, 0)[0:-1]) + i % count
                            idx_unique = idx_sort[idx_select]
                            data_part = dict(origin_index=idx_unique)
                            for key, value in data_dict.items():
                                if isinstance(value, (np.ndarray, Sequence)) and len(value) == N and "origin" not in key:
                                    data_part[key] = value[idx_unique]
                                else:
                                    data_part[key] = data_dict[key]
                            data_part_list.append(data_part)
                        return data_part_list


                elif self.method == "mean":
                    unique_keys, inverse, count = np.unique(grid_coord, return_inverse=True, return_counts=True)
                    unique_sizes = len(unique_keys)
                    if "normal" in data_dict:
                        combine_feat = np.concatenate((data_dict["coord"], data_dict["normal"]), axis=0)
                    else:
                        combine_feat = data_dict["coord"]
                    avg_feat = np.array([np.mean(combine_feat[inverse == i], axis=0) for i in range(unique_sizes)])
                    data_dict["grid_coord"] = unique_keys
                    data_dict["coord"] = avg_feat[:, :3]
                    if "normal" in data_dict:
                        data_dict["normal"] = avg_feat[:, 3:]

                    if len(data_dict["label"]) == N:
                        data_dict["label"] = np.array([np.bincount(data_dict["label"][inverse == i]).argmax() for i in range(unique_sizes)])

        return data_dict



@TRANSFORMS.register()
class ShufflePoint:
    def __init__(self, apply_p: float = 1.0):
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            shuffle_index = np.arange(data_dict["coord"].shape[0])
            np.random.shuffle(shuffle_index)
            n_pts = len(shuffle_index)
            # print(data_dict["noise_index"])
            for key, val in data_dict.items():
                if isinstance(val, (np.ndarray, Sequence)) and len(val) == n_pts and "origin" not in key:
                    data_dict[key] = val[shuffle_index]
            # print(data_dict["noise_index"])
        return data_dict


@TRANSFORMS.register()
class ToTensor:
    def __call__(self, data):
        if isinstance(data, torch.Tensor):
            return data
        elif isinstance(data, str):
            # note that str is also a kind of sequence, judgement should before sequence
            return data
        elif isinstance(data, int):
            return torch.LongTensor([data])
        elif isinstance(data, float):
            return torch.FloatTensor([data])
        elif isinstance(data, np.ndarray) and np.issubdtype(data.dtype, bool):
            return torch.from_numpy(data)
        elif isinstance(data, np.ndarray) and np.issubdtype(data.dtype, np.integer):
            return torch.from_numpy(data).long()
        elif isinstance(data, np.ndarray) and np.issubdtype(data.dtype, np.floating):
            return torch.from_numpy(data).float()
        elif isinstance(data, Mapping):
            result = {sub_key: self(item) for sub_key, item in data.items()}
            return result
        elif isinstance(data, Sequence):
            result = [self(item) for item in data]
            return result
        else:
            raise TypeError(f"type {type(data)} cannot be converted to tensor.")


@TRANSFORMS.register()
class Sampling:
    def __init__(self, n_pts=1024, method="fps", random_uniform=False):
        self.n_pts = n_pts
        self.method = method
        self.random_uniform = random_uniform

    def __call__(self, data_dict: dict) -> dict:
        if "coord" in data_dict.keys():
            N = len(data_dict["coord"])
            assert self.n_pts <= N

            if self.method == "random":
                if self.random_uniform:
                    assert self.n_pts <= len(data_dict["fps_index"])
                    idx = np.random.choice(len(data_dict["fps_index"]), self.n_pts, replace=False)
                    idx = data_dict["fps_index"][idx]
                else:
                    idx = np.random.choice(N, self.n_pts, replace=False)
            elif self.method == "fps":
                assert self.n_pts <= len(data_dict["fps_index"])
                idx = data_dict["fps_index"][:self.n_pts]

            for key, val in data_dict.items():
                if key == "fps_index":
                    continue
                if isinstance(val, (np.ndarray, Sequence)) and len(val) == N and "origin" not in key:
                    data_dict[key] = val[idx]

            return data_dict



@TRANSFORMS.register()
class AddNoise:
    def __init__(self, noise_size_ratio=1./64, noise_max_k=16, fixed=True, method="random", boundary="sphere",
                 low=-0.1, high=0.1, ball_r=0.1, apply_p=0.8):
        self.noise_size_ratio = noise_size_ratio
        self.noise_max_k = noise_max_k
        self.fixed = fixed
        self.method = method
        self.boundary = boundary
        self.low, self.high = low, high
        self.ball_r = ball_r
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            # data_dict["noise_index"] = np.zeros(len(data_dict["coord"]), dtype=int)
            return data_dict

        if "coord" in data_dict.keys():
            coord = data_dict["coord"]
            N = len(coord)
            noise_size = int(N * self.noise_size_ratio)
            # print("noise_size: ", noise_size)
            noise_center_index = np.random.choice(N, noise_size, replace=False)
            noise_center_coord = coord[noise_center_index]
            # if self.fixed:
            #     noise_k = np.arange([self.noise_max_k] * noise_size)
            # else:
            #     noise_k = np.random.randint(low=self.noise_max_k // 2, high=self.noise_max_k+1, size=noise_size)
            noise_normal = None
            if self.method == "uniform":
                if self.boundary == "sphere":
                    noise = np.random.normal(size=(noise_size, self.noise_max_k, 3))
                    noise /= np.linalg.norm(noise, axis=-1, keepdims=True)
                    u = np.random.rand(noise_size, self.noise_max_k)
                    radii = u ** (1 / 3) * self.ball_r  #  the probability density of the radius is proportional to r^2, which is required for uniformity in the volume of a sphere.
                    noise = noise * radii[..., np.newaxis]
                elif self.boundary == "cube":
                    noise = np.random.uniform(low=self.low, high=self.high, size=(noise_size, self.noise_max_k, 3))

            elif self.method == "gaussian":
                low, high = 0, 1
                loc, scale = 0.0, 1.0
                if self.boundary == "sphere":
                    noise = np.random.normal(size=(noise_size, self.noise_max_k, 3))
                    noise /= np.linalg.norm(noise, axis=-1, keepdims=True)
                    a, b = (low - loc) / scale, (high - loc) / scale  # create a gaussian distribution with mean=0.0, std=1.0, under range[0, 1]
                    u = truncnorm.rvs(a, b, loc=0, scale=1, size=(noise_size, self.noise_max_k))
                    raddi = u * self.ball_r ** (1 / 3)
                    noise = noise * raddi[..., np.newaxis]
                elif self.boundary == "cube":
                    a, b = (low - loc) / scale, (high - loc) / scale
                    noise = truncnorm.rvs(a, b, loc=0, scale=1, size=(noise_size, self.noise_max_k, 3))

            elif self.method == "custom":
                assert "normal" in data_dict
                ## using gaussian distribtuion
                # low, high = 0, 1
                # loc, scale = 0.0, 1.0
                # a, b = (low - loc) / scale, (high - loc) / scale
                # u = truncnorm.rvs(a, b, loc=loc, scale=scale, size=(noise_size, self.noise_max_k))

                # using uniform distribution
                u = np.random.rand(noise_size, self.noise_max_k)

                radii = u ** (1 / 3) * self.ball_r  # [N', K]
                normal_centers = data_dict["normal"][noise_center_index]  # [N', 3]
                repeat_normal_centers = normal_centers[:, np.newaxis, :].repeat(self.noise_max_k, axis=1)  # [N', K, 3]
                single_noise = repeat_normal_centers * radii[:, :, np.newaxis]  # [N', K, 3]
                jitter = np.random.uniform(-0.1, 0.1, size=(noise_size, self.noise_max_k, 3))  # [N', K, 3]
                # Project jitter onto the tangent plane
                # This removes any component of the jitter that is in the direction of the normal
                jitter_tangent = jitter - np.sum(jitter * repeat_normal_centers, axis=-1, keepdims=True) * repeat_normal_centers  # [N', K, 3]
                noise = single_noise + jitter_tangent  # [N', K, 3]
                noise_normal = repeat_normal_centers + jitter_tangent

            noise = noise + noise_center_coord[:, np.newaxis, :]  # [N', K, 3]
            noise = noise.reshape(-1, 3)
            if noise_normal is not None:
                noise_normal = noise_normal.reshape(-1, 3)

            if not self.fixed:
                shuffle_idx = np.arange(0, len(noise))
                np.random.shuffle(shuffle_idx)
                total_size = np.random.randint(len(noise) // 8, len(noise))
                noise = noise[shuffle_idx[:total_size]]
                if noise_normal is not None:
                    noise_normal = noise_normal[shuffle_idx[:total_size]]

            # print(data_dict["idx"], noise.shape)

            data_dict["coord"] = np.concatenate((data_dict["coord"], noise), axis=0)
            if "normal" in data_dict:
                data_dict["normal"] = np.concatenate((data_dict["normal"], noise_normal), axis=0)
            if "noise_index" not in data_dict:
                data_dict["noise_index"] = np.zeros(len(data_dict["coord"]), dtype=int)
                data_dict["noise_index"][-len(noise):] = 1
            else:
                tmp = np.ones(len(data_dict["coord"]), dtype=int) * 1
                tmp[:len(data_dict["noise_index"])] = data_dict["noise_index"]
                data_dict["noise_index"] = tmp

        return data_dict

@TRANSFORMS.register()
class AddBackGround:
    def __init__(self, max_regions=8, region_max_k=128, region_size=0.5, fixed=False, apply_p=0.8):
        self.max_regions = max_regions
        self.region_max_k = region_max_k
        self.fixed = fixed
        self.region_size = region_size
        self.apply_p = apply_p

    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            coord = data_dict["coord"]
            if "noise_index" in data_dict:
                coord = coord[np.logical_not(data_dict["noise_index"])]
            max_value, min_value = np.max(coord, axis=0), np.min(coord, axis=0)
            bounding_box = np.stack((min_value, max_value), axis=1)
            # print(bounding_box)
            random_x = np.random.uniform(min_value[0], max_value[0], self.max_regions)
            random_y = np.random.uniform(min_value[1], max_value[1], self.max_regions)
            random_z = np.random.uniform(min_value[2], max_value[2], self.max_regions)
            random_point_center = np.stack((random_x, random_y, random_z), axis=1)
            # print(random_point_center.shape)
            noise = np.random.uniform(low=0, high=self.region_size, size=(len(random_point_center), self.region_max_k, 3))
            random_point = random_point_center[:, np.newaxis, :] + noise
            random_point_normal = np.zeros_like(random_point)
            tmp_normal = np.stack((np.eye(3), np.eye(3) * -1), axis=1)
            # print(tmp_normal)
            # print(tmp_normal.shape)
            random_face = np.random.choice(6, self.max_regions, replace=True)
            for i, val in enumerate(random_face):
                divide = val // 2
                mod = val % 2
                random_point[i, :, divide] = bounding_box[divide][mod]
                random_point_normal[i, :] = tmp_normal[divide][mod]
            # print(random_face[0])
            # print(random_point[0])
            # print(random_point_normal[0])
            if not self.fixed:
                region_size = np.random.randint(1, self.max_regions)
                random_point = random_point[:region_size].reshape(-1, 3)
                random_point_normal = random_point_normal[:region_size].reshape(-1, 3)
                # print(random_point.shape)
                total_size = np.random.randint(len(random_point) // 8, len(random_point))
                # print(total_size)
                shuffle_idx = np.arange(0, len(random_point))
                np.random.shuffle(shuffle_idx)

                random_point = random_point[shuffle_idx[:total_size]]
                random_point_normal = random_point_normal[shuffle_idx[:total_size]]

            # print(random_point.shape)
            random_point = random_point.reshape(-1, 3)
            random_point_normal = random_point_normal.reshape(-1, 3)
            # print(random_point.shape)

            data_dict["coord"] = np.concatenate((data_dict["coord"], random_point), axis=0)
            if "normal" in data_dict:
                data_dict["normal"] = np.concatenate((data_dict["normal"], random_point_normal), axis=0)
            if "noise_index" not in data_dict:
                data_dict["noise_index"] = np.zeros(len(data_dict["coord"]), dtype=int)
                data_dict["noise_index"][-len(random_point):] = 2
            else:
                tmp = np.ones(len(data_dict["coord"]), dtype=int) * 2
                tmp[:len(data_dict["noise_index"])] = data_dict["noise_index"]
                data_dict["noise_index"] = tmp

        return data_dict


@TRANSFORMS.register()
class AddOutlier:
    def __init__(self, max_ratio=0.2, fixed=False, radius_min=0.5, apply_p=0.8):
        self.max_ratio = max_ratio
        self.fixed = fixed
        self.radius_min = radius_min
        self.apply_p = apply_p


    def __call__(self, data_dict: dict) -> dict:
        if random.random() > self.apply_p:
            return data_dict

        if "coord" in data_dict.keys():
            coord = data_dict["coord"]
            N = int(self.max_ratio * len(coord))
            # assume the coord is already normalized unit sphere
            noise = np.random.normal(size=(N, 3))
            noise /= np.linalg.norm(noise, axis=-1, keepdims=True)
            u = np.random.uniform(low=self.radius_min, high=1.0, size=N)
            radii = u ** (1 / 3) * 1.0  # the probability density of the radius is proportional to r^2, which is required for uniformity in the volume of a sphere.
            noise_normal = noise
            noise = noise * radii[..., np.newaxis]
            if not self.fixed:
                shuffle_idx = np.arange(0, len(noise))
                np.random.shuffle(shuffle_idx)
                noise = noise[shuffle_idx]
                noise_normal = noise_normal[shuffle_idx]

            data_dict["coord"] = np.concatenate((data_dict["coord"], noise), axis=0)
            if "normal" in data_dict:
                data_dict["normal"] = np.concatenate((data_dict["normal"], noise_normal), axis=0)

            if "noise_index" not in data_dict:
                data_dict["noise_index"] = np.zeros(len(data_dict["coord"]), dtype=int)
                data_dict["noise_index"][-len(noise):] = 3
            else:
                tmp = np.ones(len(data_dict["coord"]), dtype=int) * 3
                tmp[:len(data_dict["noise_index"])] = data_dict["noise_index"]
                data_dict["noise_index"] = tmp

        return data_dict


@TRANSFORMS.register()
class FinalFeatures:
    def __init__(self, feat="coord", remove="normal", add_offset=True, add_fps_offset=True):
        self.feat = feat
        self.remove = remove
        self.add_offset = add_offset
        self.add_fps_offset = add_fps_offset

    def __call__(self, data_dict: dict) -> dict:
        if self.feat is not None:
            if isinstance(self.feat, (list, tuple)):
                tmp = []
                for val in self.feat:
                    assert val in data_dict
                    tmp.append(data_dict[val])
                tmp = np.concatenate(tmp, axis=-1)
            else:
                assert self.feat in data_dict
                tmp = data_dict[self.feat]
            data_dict["feat"] = tmp

        if self.remove is not None:
            if isinstance(self.remove, (list, tuple)):
                for val in self.remove:
                    assert val in data_dict
                    del data_dict[val]
            else:
                assert self.remove in data_dict
                del data_dict[self.remove]

        if self.add_offset:
            if "offset" not in data_dict:
                data_dict["offset"] = len(data_dict["coord"])

        if self.add_fps_offset:
            if "fps_offset" not in data_dict and "fps_index" in data_dict:
                data_dict["fps_offset"] = len(data_dict["fps_index"])

        return data_dict



def show_data(data_dict):
    print(data_dict.keys())
    for k, v in data_dict.items():
        if isinstance(v, np.ndarray):
            print(k, v.shape)



if __name__ == '__main__':
    import glob
    files = glob.glob(r"ShapeNet/02691156/*")
    file = files[1]
    print(len(files), file)
    data = torch.load(file, weights_only=False)
    sampling_class = Sampling(n_pts=2048, method="fps")
    normalize_coord_class = NormalizeCoord()
    normalize_normal_class = NormalizeNormal()

    data = sampling_class(data)
    data = normalize_normal_class(normalize_coord_class(data))

    random_rotate = RandomRotate()
    random_scale = RandomScale(apply_p=0.5)
    random_jitter = RandomJitter(apply_p=0.5)
    random_flip = RandomFlip(apply_p=0.5)
    data = random_flip(random_jitter(random_scale(random_rotate(data))))
    show_data(data)

    add_background = AddBackGround(apply_p=1.0)
    data = add_background(data)



    # add_noise_class = AddNoise(noise_size_ratio=1/64, noise_max_k=16, fixed=True, method="custom")
    # data = add_noise_class(data)
    # print(data["noise_index"])

    # shuffle_class = ShufflePoint(apply_p=1.0)
    # data = normalize_normal_class(normalize_coord_class(shuffle_class(data)))
    #
    # show_data(data)
    # torch.save(data, "tmp.pth")

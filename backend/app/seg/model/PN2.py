import torch_scatter
from torch_geometric.nn import fps, radius, knn
from fastapi_seg.backend.app.seg.pointops.functions import pointops

import torch
import torch.nn as nn
from fastapi_seg.backend.app.seg.model.utils.MLPNet import MLPNet
import fastapi_seg.backend.app.seg.model.utils.batch_offset as batch_offset


class SAModuleFixedPoint(nn.Module):
    def __init__(self, mlp_list, n_pts, radius, k=64):
        super().__init__()
        self.n_pts = n_pts
        self.radius = radius
        self.k = k
        self.mlp = MLPNet(mlp_list, normalization=True, active=True, bias=True, plain_last=False)

    def forward(self, xyz, points, batch):
        n_pts = min(torch.max(batch_offset.batch2bincount(batch)).item(), self.n_pts)
        new_offset = torch.arange(start=1, end=torch.max(batch).item() + 2, device=batch.device) * n_pts
        # print(new_offset)
        idx = pointops.furthestsampling(xyz, batch_offset.batch2offset(batch).int(), new_offset.int())

        row, col = radius(xyz, xyz[idx], self.radius, batch, batch[idx], max_num_neighbors=self.k)
        xyz_dst = xyz[idx]

        xyz_normal = xyz[col] - xyz_dst[row]
        if points is not None:
            new_points = points[col]
            new_points = torch.cat([xyz_normal, new_points], dim=1)
        else:
            new_points = xyz_normal
        # print("SA: ", xyz.shape, points.shape, new_points.shape)
        new_points = self.mlp(new_points)
        new_points = torch_scatter.scatter(new_points, row, dim=-2, reduce="max", dim_size=row[-1] + 1)
        xyz, batch = xyz[idx], batch[idx]
        # print(xyz.shape, new_points.shape, batch.shape)

        return xyz, new_points, batch



class SAModule(nn.Module):
    def __init__(self, radius, mlp_list, ratio=0.5, k=64):
        super().__init__()
        self.radius = radius
        self.ratio = ratio
        self.k = k
        self.mlp = MLPNet(mlp_list, normalization=True, active=True, bias=True, plain_last=False)

    def forward(self, xyz, points, batch):
        idx = fps(xyz, batch, ratio=self.ratio)  # [sampled_total_points]

        # radius only get self.k points inside the ball, not guarantee has sampled point itself and not guarantee getting self.k points
        # row is the index of the sampled_xyz, col is the index of the original_xyz
        row, col = radius(xyz, xyz[idx], self.radius, batch, batch[idx], max_num_neighbors=self.k)
        xyz_dst = xyz[idx]

        xyz_normal = xyz[col] - xyz_dst[row]
        if points is not None:
            new_points = points[col]
            new_points = torch.cat([xyz_normal, new_points], dim=1)
        else:
            new_points = xyz_normal
        # print("SA: ", xyz.shape, points.shape, new_points.shape)
        new_points = self.mlp(new_points)
        new_points = torch_scatter.scatter(new_points, row, dim=-2, reduce="max", dim_size=row[-1] + 1)
        xyz, batch = xyz[idx], batch[idx]

        return xyz, new_points, batch


class GlobalSAModule(torch.nn.Module):
    def __init__(self, mlp_list):
        super().__init__()
        # self.mlp = MLPNet(mlp_list, active="relu")
        self.mlp = MLPNet(mlp_list, normalization=True, active=True, bias=True)
    def forward(self, xyz, points, batch):
        x = self.mlp(torch.cat([xyz, points], dim=1))
        x = torch_scatter.scatter(x, batch, dim=-2, reduce="max")

        xyz = xyz.new_zeros((x.size(0), 3))
        batch = torch.arange(x.size(0), device=batch.device)

        return xyz, x, batch


class FPModule(torch.nn.Module):
    def __init__(self, k, mlp_list):
        super().__init__()
        self.k = k
        self.mlp_list = mlp_list
        self.mlp = MLPNet(mlp_list)

    def forward(self, xyz, points, batch, xyz_skip, points_skip, batch_skip):
        with torch.no_grad():
            assign_index = knn(xyz, xyz_skip, self.k, batch, batch_skip)
            # xyz_skip_idx: [0, 0, 0, ..., 3681, 3681, 3681]
            # xyz_idx: [40, 135, 110,  ..., 913, 895, 897]
            xyz_skip_idx, xyz_idx = assign_index[0], assign_index[1]
            diff = xyz[xyz_idx] - xyz_skip[xyz_skip_idx]
            # squared_distance = torch.einsum("ij, ij -> i", diff, diff).unsqueeze(-1)
            squared_distance = (diff * diff).sum(dim=-1, keepdim=True)
            weights = 1.0 / torch.clamp(squared_distance, min=1e-8)

        interpolate_points = torch_scatter.scatter(points[xyz_idx] * weights, xyz_skip_idx, dim=0, dim_size=xyz_skip.size(0), reduce="sum")
        interpolate_points = interpolate_points / torch_scatter.scatter(weights, xyz_skip_idx, dim=0, dim_size=xyz_skip.size(0), reduce="sum")
        # print(points_skip.shape, interpolate_points.shape)
        if points_skip is not None:
            interpolate_points = torch.cat([points_skip, interpolate_points], dim=1)
        interpolate_points = self.mlp(interpolate_points)
        return xyz_skip, interpolate_points, batch_skip


class PN2Cls(nn.Module):
    def __init__(self,
                 n_classes=2,
                 in_channels=3,
                 n_pts_list=(4096, 1024),
                 ratio_list=(0.5, 0.25),
                 use_fixed=True,
                 dropout=0.5):
        super().__init__()
        if use_fixed:
            self.sa1 = SAModuleFixedPoint(radius=0.2, n_pts=n_pts_list[0], mlp_list=[3 + in_channels, 64, 64, 128], k=64)
            self.sa2 = SAModuleFixedPoint(radius=0.4, n_pts=n_pts_list[1], mlp_list=[3 + 128, 128, 128, 256], k=128)
        else:
            self.sa1 = SAModule(radius=0.2, ratio=ratio_list[0], mlp_list=[3 + in_channels, 64, 64, 128], k=32)
            self.sa2 = SAModule(radius=0.4, ratio=ratio_list[1], mlp_list=[3 + 128, 128, 128, 256], k=64)
        self.sa3 = GlobalSAModule(mlp_list=[3 + 256, 256, 512, 1024])
        self.mlp = MLPNet(mlp_list=[1024, 512, 256, n_classes], normalization=True, active="relu", bias=True, dropout=dropout, plain_last=True)

    def forward(self, xyz, feature, batch):
        # in cls, the feature is None
        xyz1, feature1, batch1 = self.sa1(xyz, feature, batch)
        # print("xyz1:", xyz1.shape, "feature1:", feature1.shape, "batch1:", batch1.shape)
        xyz2, feature2, batch2 = self.sa2(xyz1, feature1, batch1)
        # print("xyz2:", xyz2.shape, "feature2:", feature2.shape, "batch2:", batch2.shape)
        xyz3, feature3, batch3 = self.sa3(xyz2, feature2, batch2)
        # print("xyz3:", xyz3.shape, "feature3:", feature3.shape, "batch3:", batch3.shape)
        x = self.mlp(feature3)
        return x


class PN2Seg(nn.Module):
    def __init__(self,
                 n_classes=6,
                 in_channels=3,
                 n_pts_list=(10000, 4096, 1024, 256),
                 ratio_list=(0.5, 0.5, 0.25, 0.25),
                 use_fixed=True
                 ):
        super().__init__()
        if use_fixed:
            self.sa1 = SAModuleFixedPoint(radius=0.1, n_pts=n_pts_list[0], k=64, mlp_list=[3 + in_channels, 32, 32, 64])
            self.sa2 = SAModuleFixedPoint(radius=0.2, n_pts=n_pts_list[1], k=64, mlp_list=[3 + 64, 64, 64, 128])
            self.sa3 = SAModuleFixedPoint(radius=0.4, n_pts=n_pts_list[2], k=64, mlp_list=[3 + 128, 128, 128, 256])
            self.sa4 = SAModuleFixedPoint(radius=0.8, n_pts=n_pts_list[3], k=64, mlp_list=[3 + 256, 256, 256, 512])
        else:
            self.sa1 = SAModule(radius=0.1, ratio=ratio_list[0], k=64, mlp_list=[3 + in_channels, 32, 32, 64])
            self.sa2 = SAModule(radius=0.2, ratio=ratio_list[1], k=64, mlp_list=[3 + 64, 64, 64, 128])
            self.sa3 = SAModule(radius=0.4, ratio=ratio_list[0], k=64, mlp_list=[3 + 128, 128, 128, 256])
            self.sa4 = SAModule(radius=0.8, ratio=ratio_list[0], k=64, mlp_list=[3 + 256, 256, 256, 512])

        self.fp4 = FPModule(k=3, mlp_list=[512 + 256, 256, 256])
        self.fp3 = FPModule(k=3, mlp_list=[256 + 128, 256, 256])
        self.fp2 = FPModule(k=3, mlp_list=[256 + 64, 256, 128])
        self.fp1 = FPModule(k=3, mlp_list=[128, 128, 128, 128])

        self.mlp = MLPNet(mlp_list=[128, 128, n_classes], normalization=True, active="relu", bias=True,
                          dropout=0.5, plain_last=True)


    def forward(self, data_dict):
        xyz = data_dict["coord"]
        if "feat" in data_dict and data_dict["feat"] is not None:
            feature = data_dict["feat"]
        else:
            feature = None
        batch = batch_offset.offset2batch(data_dict["offset"])
        # print(xyz.shape, feature.shape, batch.shape)
        xyz1, feature1, batch1 = self.sa1(xyz, feature, batch)
        # print("xyz1:", xyz1.shape, "feature1:", feature1.shape, "batch1:", batch1.shape)
        xyz2, feature2, batch2 = self.sa2(xyz1, feature1, batch1)
        # print("xyz2:", xyz2.shape, "feature2:", feature2.shape, "batch2:", batch2.shape)
        xyz3, feature3, batch3 = self.sa3(xyz2, feature2, batch2)
        # print("xyz3:", xyz3.shape, "feature3:", feature3.shape, "batch3:", batch3.shape)
        xyz4, feature4, batch4 = self.sa4(xyz3, feature3, batch3)
        # print("xyz4:", xyz4.shape, "feature4:", feature4.shape, "batch4:", batch4.shape)

        xyz_fp4, feature_fp4, batch_fp4 = self.fp4(xyz4, feature4, batch4, xyz3, feature3, batch3)
        # print("xyz_fp4:", xyz_fp4.shape, "feature_fp4:", feature_fp4.shape, "batch_fp4:", batch_fp4.shape)
        xyz_fp3, feature_fp3, batch_fp3 = self.fp3(xyz_fp4, feature_fp4, batch_fp4, xyz2, feature2, batch2)
        # print("xyz_fp3:", xyz_fp3.shape, "feature_fp3:", feature_fp3.shape, "batch_fp3:", batch_fp3.shape)
        xyz_fp2, feature_fp2, batch_fp2 = self.fp2(xyz_fp3, feature_fp3, batch_fp3, xyz1, feature1, batch1)
        # print("xyz_fp2:", xyz_fp2.shape, "feature_fp2:", feature_fp2.shape, "batch_fp2:", batch_fp2.shape)
        xyz_fp1, feature_fp1, batch_fp1 = self.fp1(xyz_fp2, feature_fp2, batch_fp2, xyz, None, batch)
        # print("xyz_fp1:", xyz_fp1.shape, "feature_fp1:", feature_fp1.shape, "batch_fp1:", batch_fp1.shape)

        x = self.mlp(feature_fp1)
        return x


if __name__ == '__main__':
    data_dict = {"coord": torch.rand(162620, 3), "feat": torch.rand(162620, 3),
                 "offset": torch.tensor([25690, 50050, 76080, 99250, 129250, 162620])}

    for key in data_dict.keys():
        if isinstance(data_dict[key], torch.Tensor):
            data_dict[key] = data_dict[key].cuda(non_blocking=True)

    print(batch_offset.offset2bincount(data_dict["offset"]))
    net = PN2Seg(n_classes=5, in_channels=3).to("cuda")
    res = net(data_dict)
    print(res.shape)
    # net = SAModuleFixedPoint(mlp_list=[6, 64, 64, 128], n_pts=1024, radius=0.1).to("cuda")
    # net(data_dict["coord"], data_dict["feat"], batch_offset.offset2batch(data_dict["offset"]))
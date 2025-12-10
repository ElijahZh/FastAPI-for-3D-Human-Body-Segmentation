import torch
import shutil
from pathlib import Path
from fastapi_seg.backend.app.seg import prepare_data
from fastapi_seg.backend.app.job_tracker import job_tracker
from fastapi_seg.backend.app.gpu_lock import gpu_lock
import torch.nn.functional as F
import copy
import numpy as np
import open3d as o3d
import logging
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import os


logger = logging.getLogger(__name__)

body_to_color = {"trunk": (85, 255, 255), "head": (255, 0, 0), "right_arm": (0, 0, 0),
                 "left_arm": (255, 255, 255), "right_lower": (0, 255, 0), "left_lower": (255, 255, 0), "none": (150, 150, 150)
                 }

body_to_label = {"head": 0, "trunk": 1, "right_arm": 2, "left_arm": 3, "right_lower": 4, "left_lower": 5, "none": -1}
label_to_body = {val: key for key, val in body_to_label.items()}


def dummy_seg(file_paths: list[str]) -> dict[str, list[str]]:
    segmentation_result_file_paths = dict()
    for file_path in file_paths:
        # print(file_path)
        file_path_obj = Path(file_path)
        save_folder = file_path_obj.parent / file_path_obj.stem
        save_folder.mkdir(parents=True, exist_ok=True)

        res_file_paths = []
        for part in ["head", "trunk", "left_arm", "right_arm", "left_leg", "right_leg"]:
            part_filename = part + ".ply"
            saved_file_path = save_folder / part_filename
            shutil.copyfile(file_path, saved_file_path)
            res_file_paths.append(str(saved_file_path))
        segmentation_result_file_paths[file_path] = res_file_paths

    return segmentation_result_file_paths


def seg_body_job(job_id, file_paths, model, rotations, config_file):
    job_tracker.create_job(job_id, file_list=file_paths)
    # print(job_tracker._store)
    device = "cuda"
    config, compose_data = prepare_data.get_compose(config_file)
    with gpu_lock:
        segmentation_result_file_paths = dict()
        for file_path in file_paths:
            job_tracker.update_file_status(job_id, file_path, "processing")
            res_file_paths = seg_3D_body(file_path, model, rotations, compose_data, device)
            segmentation_result_file_paths[file_path] = res_file_paths
            job_tracker.update_file_status(job_id, file_path, "done")

    # zip the result files
    root_base_dir = Path(*Path(file_paths[0]).parts[:3])  # uploads/username/time_str
    with NamedTemporaryFile(delete=False, suffix=".zip") as tmp_zip:
        with ZipFile(tmp_zip.name, "w", ZIP_DEFLATED) as zipf:
            for folder, file_list in segmentation_result_file_paths.items():
                for full_path in file_list:
                    arcname = os.path.relpath(full_path, start=root_base_dir)
                    zipf.write(full_path, arcname=arcname)
        zip_path = tmp_zip.name
    job_tracker.set_zip_result(job_id, dict(path=zip_path, filename=f"{root_base_dir.parts[2]}.zip", media_type="application/zip"))

def seg_body_no_job(file_paths, model, rotations, config_file):
    device = "cuda"
    config, compose_data = prepare_data.get_compose(config_file)
    with gpu_lock:
        segmentation_result_file_paths = dict()
        for file_path in file_paths:
            res_file_path = seg_3D_body(file_path, model, rotations, compose_data, device)
            segmentation_result_file_paths[file_path] = res_file_path

    # zip the result files
    root_base_dir = Path(*Path(file_paths[0]).parts[:3])  # uploads/username/time_str
    with NamedTemporaryFile(delete=False, suffix=".zip") as tmp_zip:
        with ZipFile(tmp_zip.name, "w", ZIP_DEFLATED) as zipf:
            for folder, file_list in segmentation_result_file_paths.items():
                for full_path in file_list:
                    arcname = os.path.relpath(full_path, start=root_base_dir)
                    zipf.write(full_path, arcname=arcname)
        zip_path = tmp_zip.name

    return dict(path=zip_path, filename=f"{root_base_dir.parts[2]}.zip", media_type="application/zip")




def seg_3D_body(file_path, model, rotations, compose_data, device="cuda"):
    logger.info(f"Processing {file_path}...")
    file_path_obj = Path(file_path)
    save_folder = file_path_obj.parent / file_path_obj.stem
    save_folder.mkdir(parents=True, exist_ok=True)
    res_file_paths = []

    mesh, data_dict = prepare_data.read_preprocess_file(file_path, rotate_degrees=rotations)
    fragment_list = prepare_data.get_voting_data(data_dict, compose_data)
    pred = torch.zeros((len(data_dict["coord"]), 6)).to(device)
    for tmp in fragment_list:
        origin_index = tmp.pop("origin_index")
        for key in tmp.keys():
            if isinstance(tmp[key], torch.Tensor):
                tmp[key] = tmp[key].cuda(non_blocking=True)
        with torch.no_grad():
            res = model(tmp)
        res = F.softmax(res, -1)
        pred[origin_index, :] += res
    pred = pred.max(1)[1]
    pred = pred.detach().cpu().numpy()

    for i in range(len(body_to_label) - 1):
        index = pred == i
        save_file_path = save_folder.joinpath(f"{label_to_body[i]}.ply")
        # print(index.shape)
        if mesh is not None:
            part_data = copy.deepcopy(mesh)
            # print(np.array(part_data.vertices).shape)
            part_data.remove_vertices_by_mask(np.logical_not(index))
            part_data.remove_unreferenced_vertices()
            part_data = prepare_data.move_to_center(part_data, middle=True, in_place=True)
            o3d.io.write_triangle_mesh(save_file_path, part_data)
            res_file_paths.append(save_file_path)
        else:
            pc_coord = data_dict["coord"][index]
            pcd = o3d.geometry.PointCloud()
            pcd.points = o3d.utility.Vector3dVector(pc_coord)
            o3d.io.write_point_cloud(save_file_path, pcd)
            res_file_paths.append(save_file_path)

    save_file_path = save_folder.joinpath(f"lower_body.ply")
    if mesh is not None:
        # lower body
        lower_body_index = np.logical_or(pred == body_to_label["left_lower"], pred == body_to_label["right_lower"])
        part_data = copy.deepcopy(mesh)
        part_data.remove_vertices_by_mask(np.logical_not(lower_body_index))
        part_data.remove_unreferenced_vertices()
        part_data = prepare_data.move_to_center(part_data, middle=True, in_place=True)
        o3d.io.write_triangle_mesh(save_file_path, part_data)
        res_file_paths.append(save_file_path)

        # whole body with color
        colors = np.ones((len(pred), 3)) * body_to_color["trunk"]
        for i in range(len(body_to_label) - 1):
            index = pred == i
            colors[index] = np.array(body_to_color[label_to_body[i]])
        mesh.vertex_colors = o3d.utility.Vector3dVector(colors / 255.)
        o3d.io.write_triangle_mesh(save_folder.joinpath(f"whole.ply"), mesh)
        res_file_paths.append(save_folder.joinpath(f"whole.ply"))

    else:
        pc_coord = data_dict["coord"][
            np.logical_and(pred == body_to_label["left_lower"], pred == body_to_label["right_lower"])]
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(pc_coord)
        o3d.io.write_point_cloud(save_file_path, pcd)
        res_file_paths.append(save_file_path)

    return res_file_paths


def seg_3D_body_old(file_paths, model, rotations, config_file):
    segmentation_result_file_paths = dict()
    device = "cuda"
    config, compose_data = prepare_data.get_compose(config_file)
    for file_path in file_paths:
        logger.info(f"Processing {file_path}...")
        file_path_obj = Path(file_path)
        save_folder = file_path_obj.parent / file_path_obj.stem
        save_folder.mkdir(parents=True, exist_ok=True)
        res_file_paths = []

        mesh, data_dict = prepare_data.read_preprocess_file(file_path, rotate_degrees=rotations)
        fragment_list = prepare_data.get_voting_data(data_dict, compose_data)
        pred = torch.zeros((len(data_dict["coord"]), 6)).to(device)
        for tmp in fragment_list:
            origin_index = tmp.pop("origin_index")
            for key in tmp.keys():
                if isinstance(tmp[key], torch.Tensor):
                    tmp[key] = tmp[key].cuda(non_blocking=True)
            with torch.no_grad():
                res = model(tmp)
            res = F.softmax(res, -1)
            pred[origin_index, :] += res
        pred = pred.max(1)[1]
        pred = pred.detach().cpu().numpy()

        for i in range(len(body_to_label) - 1):
            index = pred == i
            save_file_path = save_folder.joinpath(f"{label_to_body[i]}.ply")
            # print(index.shape)
            if mesh is not None:
                part_data = copy.deepcopy(mesh)
                # print(np.array(part_data.vertices).shape)
                part_data.remove_vertices_by_mask(np.logical_not(index))
                part_data.remove_unreferenced_vertices()
                part_data = prepare_data.move_to_center(part_data, middle=True, in_place=True)
                o3d.io.write_triangle_mesh(save_file_path, part_data)
                res_file_paths.append(save_file_path)
            else:
                pc_coord = data_dict["coord"][index]
                pcd = o3d.geometry.PointCloud()
                pcd.points = o3d.utility.Vector3dVector(pc_coord)
                o3d.io.write_point_cloud(save_file_path, pcd)
                res_file_paths.append(save_file_path)

        save_file_path = save_folder.joinpath(f"lower_body.ply")
        if mesh is not None:
            # lower body
            lower_body_index = np.logical_or(pred == body_to_label["left_lower"], pred == body_to_label["right_lower"])
            part_data = copy.deepcopy(mesh)
            part_data.remove_vertices_by_mask(np.logical_not(lower_body_index))
            part_data.remove_unreferenced_vertices()
            part_data = prepare_data.move_to_center(part_data, middle=True, in_place=True)
            o3d.io.write_triangle_mesh(save_file_path, part_data)
            res_file_paths.append(save_file_path)

            # whole body with color
            colors = np.ones((len(pred), 3)) * body_to_color["trunk"]
            for i in range(len(body_to_label) - 1):
                index = pred == i
                colors[index] = np.array(body_to_color[label_to_body[i]])
            mesh.vertex_colors = o3d.utility.Vector3dVector(colors / 255.)
            o3d.io.write_triangle_mesh(save_folder.joinpath(f"whole.ply"), mesh)
            res_file_paths.append(save_folder.joinpath(f"whole.ply"))

        else:
            pc_coord = data_dict["coord"][np.logical_and(pred == body_to_label["left_lower"], pred == body_to_label["right_lower"])]
            pcd = o3d.geometry.PointCloud()
            pcd.points = o3d.utility.Vector3dVector(pc_coord)
            o3d.io.write_point_cloud(save_file_path, pcd)
            res_file_paths.append(save_file_path)

        segmentation_result_file_paths[file_path] = res_file_paths

    return segmentation_result_file_paths



if __name__ == '__main__':
    from fastapi_seg.backend.app.seg import prepare_model
    import glob
    model = prepare_model.get_model("pn2")
    # print(model)
    file_paths = glob.glob(r"uploads\private\timestamp\*.obj")
    rotations = [(-np.pi / 2, 0, 0), (0, - np.pi / 2, 0)]
    config_file = r"model/pn2_seg_config.py"
    print(file_paths)
    print(rotations)
    print(config_file)
    segmentation_result_file_paths = seg_3D_body(file_paths, model, rotations, config_file)
    print(segmentation_result_file_paths)


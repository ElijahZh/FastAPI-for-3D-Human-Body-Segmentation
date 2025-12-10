import { useMutation, useQueryClient } from "@tanstack/react-query"
import { type SubmitHandler, useForm } from "react-hook-form"
import {HiUpload} from "react-icons/hi"

import {
  Button,
  DialogActionTrigger,
  DialogTitle,
  Input,
  Text,
  VStack,
  FileUpload,
} from "@chakra-ui/react"
import { useState } from "react"
import { FaPlus } from "react-icons/fa"

import { type Body_private_create_items_with_model, PrivateService, } from "@/client"
import type { ApiError } from "@/client/core/ApiError"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import {
  DialogBody,
  DialogCloseTrigger,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogRoot,
  DialogTrigger,
} from "../ui/dialog"
import { Field } from "../ui/field"

const AddItem = () => {
  const [isOpen, setIsOpen] = useState(false)
  const [jobID, setJobID] = useState<string | null>(null)
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isValid, isSubmitting },
  } = useForm<Body_private_create_items_with_model>({
    mode: "onBlur",
    criteriaMode: "all",
    defaultValues: {
      description: "",
      rotations: JSON.stringify([[-Math.PI / 2, 0.0, 0.0], [0.0, -Math.PI / 2, 0.0]]),
      unit: "mm",
      model_name: "pn2",
      // upload_files: File;
    },
  });

  const mutation = useMutation({
    mutationFn: async (data: any) => {
      const formData = new FormData();

      const files = data.upload_files;

      if (files instanceof FileList) {
        Array.from(files).forEach((file) =>
          formData.append("upload_files", file)
        );
      } else if (Array.isArray(files)) {
        files.forEach((file) => formData.append("upload_files", file));
      } else if (files instanceof File) {
        formData.append("upload_files", files);
      }

      // Append text fields
      if (data.description) formData.append("description", data.description);
      if (data.rotations) formData.append("rotations", data.rotations);
      if (data.unit) formData.append("unit", data.unit);
      if (data.model_name) formData.append("model_name", data.model_name);

      // for (const [key, value] of formData.entries()) {
      //   console.log(key, value);
      // }
      // const response = await PrivateService.createItemsWithModel({ formData });
      // return await PrivateService.createItemsWithModel({formData});

      /**
       * This is for return job_id, instead of waiting for all files processed for downloaded
       */

      // return fetch("http://localhost:8000/api/v1/private/file_model", {
      //   method: "POST",
      //   body: formData,
      // });

      /**
       * This is for waiting for all files processed then downloaded
       */
      return fetch("http://localhost:8000/api/v1/private/file_model_download", {
        method: "POST",
        body: formData,
      });
    },

    /**
     * This is for return job_id, instead of waiting for all files processed for downloaded
     */
    // onSuccess: (data) => {
    //   const jobId = data.job_id;
    //   showSuccessToast("Item created successfully.");
    //   reset();
    //   setIsOpen(false);
    //   setJobID(jobID);
    // },
    // onError: (err: ApiError) => {
    //   handleError(err);
    // },
    // onSettled: () => {
    //   queryClient.invalidateQueries({ queryKey: ["items"] });
    // },



    /**
     * This is for waiting for all files processed then downloaded
     */
    onSuccess: async (response) => {
      if (!response.ok) {
        throw new Error("Failed to download file");
      }

      const blob = await response.blob();
      const contentDisposition = response.headers.get("Content-Disposition");
      console.log(contentDisposition)
      const filenameMatch = contentDisposition?.match(/filename="(.+?)"/);
      const filename = filenameMatch ? filenameMatch[1] : "segmented.zip";

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.style.display = "none";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      showSuccessToast("Item created successfully.")
      reset()
      setIsOpen(false)
    },
    onError: (err: ApiError) => {
      handleError(err)
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["items"] })
    },
  });

  const onSubmit: SubmitHandler<Body_private_create_items_with_model> = (data) => {
    mutation.mutate(data)
  }

  return (
    <DialogRoot
      size={{ base: "xs", md: "md" }}
      placement="center"
      open={isOpen}
      onOpenChange={({ open }) => setIsOpen(open)}
    >
      <DialogTrigger asChild>
        <Button value="add-item" my={4}>
          <FaPlus fontSize="16px" />
          Add Item
        </Button>
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={handleSubmit(onSubmit)}>
          <DialogHeader>
            <DialogTitle>Add Item</DialogTitle>
          </DialogHeader>
          <DialogBody>
            <Text mb={4}>Fill in the details to add a new item.</Text>
            <VStack gap={4}>
              <Field
                required
                invalid={!!errors.rotations}
                errorText={errors.rotations?.message}
                label="Rotation"
              >
                <Input
                  id="rotations"
                  {...register("rotations", {
                    required: "Rotations is required.",
                  })}
                  placeholder="[[0, 0, 3.14], [0, 0, 0]]"
                  type="text"
                />
              </Field>

              <Field
                required
                invalid={!!errors.unit}
                errorText={errors.unit?.message}
                label="Unit"
              >
                <Input
                  id="unit"
                  {...register("unit", {
                    required: "unit is required.",
                  })}
                  placeholder="mm, cm, m"
                  type="text"
                />
              </Field>

              <Field
                required
                invalid={!!errors.model_name}
                errorText={errors.model_name?.message}
                label="Model Name"
              >
                <Input
                  id="Model Name"
                  {...register("model_name", {
                    required: "Model Name is required.",
                  })}
                  placeholder="pn2"
                  type="text"
                />
              </Field>

              <Field
                invalid={!!errors.description}
                errorText={errors.description?.message}
                label="Description"
              >
                <Input
                  id="description"
                  {...register("description")}
                  placeholder="Description"
                  type="text"
                />
              </Field>

              <Field
                required
                invalid={!!errors.upload_files}
                errorText={errors.upload_files?.message}
                label="Upload File"
              >
                <Input
                  type="file"
                  id="upload_files"
                  multiple
                  {...register("upload_files")}
                />
              </Field>
            </VStack>
          </DialogBody>

          <DialogFooter gap={2}>
            <DialogActionTrigger asChild>
              <Button
                variant="subtle"
                colorPalette="gray"
                disabled={isSubmitting}
              >
                Cancel
              </Button>
            </DialogActionTrigger>
            <Button
              variant="solid"
              type="submit"
              disabled={!isValid}
              loading={isSubmitting}
            >
              Save
            </Button>
          </DialogFooter>
        </form>
        <DialogCloseTrigger />
      </DialogContent>
    </DialogRoot>
  );
}

export default AddItem

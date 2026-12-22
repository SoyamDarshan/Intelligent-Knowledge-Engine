import React, { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { uploadBook } from "@/lib/upload";
import { cn } from "@/lib/utils";

const MESSAGES = {
  idle: { title: "Add a book", note: "Drop a PDF or text file" },
  uploading: { title: "Loading the book...", note: "This can take minutes" },
  success: { title: "Book added", note: "" },
  error: { title: "Could not add it", note: "Drop the file again to retry" },
};

export function UploadZone() {
  const [status, setStatus] = useState<keyof typeof MESSAGES>("idle");

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    const file = acceptedFiles[0];
    if (!file) return;
    setStatus("uploading");
    const added = await uploadBook(file);
    setStatus(added ? "success" : "error");
    if (added) setTimeout(() => setStatus("idle"), 3000);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "text/plain": [".txt", ".md"],
    },
    maxFiles: 1,
  });

  const { title, note } = MESSAGES[status];
  return (
    <div
      {...getRootProps()}
      className={cn(
        "flex h-24 shrink-0 cursor-pointer flex-col items-center justify-center",
        "rounded-lg border-2 border-dashed p-3 text-center transition-colors",
        isDragActive
          ? "border-accent bg-paper"
          : "border-line hover:border-accent",
        status === "error" && "border-danger text-danger",
      )}
    >
      <input {...getInputProps()} />
      <p className="text-sm font-semibold">{title}</p>
      <p className="mt-1 text-xs text-mute">{note}</p>
    </div>
  );
}

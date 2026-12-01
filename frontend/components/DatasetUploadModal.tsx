"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Upload,
  FileSpreadsheet,
  FileText,
  AlertCircle,
  Loader2,
  X,
} from "lucide-react";
import { uploadDataset, ApiClientError } from "@/lib/api";
import { DatasetDetailResponse } from "@/types/api";

interface DatasetUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (data: DatasetDetailResponse) => void;
  initialFile?: File | null;
}

export function DatasetUploadModal({
  isOpen,
  onClose,
  onSuccess,
  initialFile = null,
}: DatasetUploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [sheetName, setSheetName] = useState<string>("");
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateAndSelectFile = (selected: File) => {
    const ext = selected.name.split(".").pop()?.toLowerCase();
    if (ext !== "csv" && ext !== "xlsx") {
      setError("Invalid file format. Please upload a .csv or .xlsx file.");
      setFile(null);
      return;
    }
    setError(null);
    setFile(selected);
  };

  useEffect(() => {
    if (isOpen && initialFile) {
      validateAndSelectFile(initialFile);
    } else if (!isOpen) {
      setFile(null);
      setSheetName("");
      setError(null);
      setIsDragging(false);
    }
  }, [isOpen, initialFile]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !isUploading) {
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, isUploading, onClose]);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSelectFile(e.target.files[0]);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSelectFile(e.dataTransfer.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) return;

    setIsUploading(true);
    setError(null);

    try {
      const result = await uploadDataset(file, sheetName.trim() || undefined);
      setIsUploading(false);
      onSuccess(result);
      onClose();
    } catch (err) {
      setIsUploading(false);
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("An unexpected error occurred during upload.");
      }
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Upload Dataset"
    >
      <div className="w-full max-w-md rounded-2xl cred-card p-6 space-y-5 animate-fade-up">
        <div className="flex items-start justify-between border-b border-white/[0.07] pb-3.5">
          <div>
            <h2 className="font-display text-base font-bold text-[#F4F4F6]">
              Ingest Structured Dataset
            </h2>
            <p className="text-xs text-[#A1A1AA] mt-0.5">
              CSV or XLSX tabular archive · Up to 50 MB
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            aria-label="Close upload dialog"
            className="p-1.5 rounded-md text-[#A1A1AA] hover:text-white hover:bg-white/5 transition-colors disabled:opacity-40"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-rose-500/30 bg-rose-950/30 p-3 text-xs text-rose-300 flex items-start gap-2"
          >
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-rose-400" />
            <div className="flex-1 leading-relaxed">{error}</div>
          </div>
        )}

        {/* Drag & Drop Zone */}
        <div
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          className={`border-2 border-dashed rounded-xl p-7 text-center cursor-pointer transition-all duration-200 ${
            isDragging
              ? "border-sky-400/70 bg-sky-500/10 scale-[1.01]"
              : file
              ? "border-white/20 cred-well"
              : "border-white/10 hover:border-white/20 cred-well"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.xlsx"
            onChange={handleFileChange}
            className="hidden"
          />

          {file ? (
            <div className="space-y-2.5">
              <div className="w-11 h-11 rounded-xl bg-white/[0.06] border border-white/10 flex items-center justify-center mx-auto">
                {file.name.endsWith(".xlsx") ? (
                  <FileSpreadsheet className="w-5 h-5 text-emerald-400" />
                ) : (
                  <FileText className="w-5 h-5 text-sky-400" />
                )}
              </div>
              <p className="text-sm font-medium text-[#F4F4F6] truncate max-w-xs mx-auto">
                {file.name}
              </p>
              <p className="text-xs font-mono text-[#A1A1AA] tabular-nums">
                {(file.size / (1024 * 1024)).toFixed(2)} MB · Ready to profile
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              <div className="w-11 h-11 rounded-xl bg-white/[0.05] border border-white/10 flex items-center justify-center mx-auto text-[#A1A1AA]">
                <Upload className="w-5 h-5" />
              </div>
              <p className="text-sm font-medium text-[#F4F4F6]">
                {isDragging ? "Drop file to attach" : "Drop file or click to browse"}
              </p>
              <p className="text-[11px] font-mono text-[#71717A]">
                Supports .CSV and .XLSX · Automatic schema &amp; null profiling
              </p>
            </div>
          )}
        </div>

        {file?.name.endsWith(".xlsx") && (
          <div className="space-y-1.5">
            <label className="text-[11px] font-mono text-[#A1A1AA]">
              Sheet Name (Optional)
            </label>
            <input
              type="text"
              value={sheetName}
              onChange={(e) => setSheetName(e.target.value)}
              placeholder="First sheet used if blank"
              className="w-full text-xs cred-well rounded-lg px-3 py-2 text-[#F4F4F6] placeholder-[#71717A] focus:outline-none"
            />
          </div>
        )}

        <div className="flex items-center justify-end gap-2.5 pt-1">
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            className="px-3.5 py-2 text-xs font-medium text-[#A1A1AA] hover:text-[#F4F4F6] rounded-lg border border-white/10 hover:bg-white/5 transition-colors tactile-btn disabled:opacity-40"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleUpload}
            disabled={!file || isUploading}
            className="px-4 py-2 text-xs font-semibold rounded-lg bg-gradient-to-b from-white to-neutral-200 hover:from-white hover:to-white text-[#070709] shadow-[inset_0_1px_0_#ffffff] transition-all tactile-btn disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1.5"
          >
            {isUploading ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>Ingesting &amp; Profiling...</span>
              </>
            ) : (
              <span>Upload &amp; Profile</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

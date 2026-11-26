"use client";

import React, { useState, useRef } from "react";
import { Upload, FileSpreadsheet, FileText, AlertCircle, Loader2 } from "lucide-react";
import { uploadDataset, ApiClientError } from "@/lib/api";
import { DatasetDetailResponse } from "@/types/api";

interface DatasetUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (data: DatasetDetailResponse) => void;
}

export function DatasetUploadModal({
  isOpen,
  onClose,
  onSuccess,
}: DatasetUploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [sheetName, setSheetName] = useState<string>("");
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const selected = e.target.files[0];
      const ext = selected.name.split(".").pop()?.toLowerCase();
      if (ext !== "csv" && ext !== "xlsx") {
        setError("Invalid file format. Please upload a .csv or .xlsx file.");
        setFile(null);
        return;
      }
      setError(null);
      setFile(selected);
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-xl border border-neutral-800 bg-[#141415] p-6 shadow-2xl space-y-6">
        <div className="flex items-center justify-between border-b border-neutral-800 pb-3">
          <div>
            <h2 className="text-base font-semibold text-neutral-100">Upload Dataset</h2>
            <p className="text-xs text-neutral-400 mt-0.5">
              Structured tabular data (CSV or XLSX up to 50MB)
            </p>
          </div>
          <button
            onClick={onClose}
            disabled={isUploading}
            className="text-neutral-500 hover:text-neutral-300 text-sm p-1"
          >
            ✕
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-900/50 bg-red-950/30 p-3 text-xs text-red-400 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-400" />
            <div className="flex-1 leading-relaxed">{error}</div>
          </div>
        )}

        {/* Drop zone */}
        <div
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors ${
            file
              ? "border-neutral-700 bg-neutral-900/40"
              : "border-neutral-800 hover:border-neutral-700 hover:bg-neutral-900/20"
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
            <div className="space-y-2">
              <div className="w-10 h-10 rounded-lg bg-neutral-800 flex items-center justify-center mx-auto text-neutral-300">
                {file.name.endsWith(".xlsx") ? (
                  <FileSpreadsheet className="w-5 h-5 text-emerald-400" />
                ) : (
                  <FileText className="w-5 h-5 text-blue-400" />
                )}
              </div>
              <p className="text-sm font-medium text-neutral-200 truncate max-w-xs mx-auto">
                {file.name}
              </p>
              <p className="text-xs text-neutral-500">
                {(file.size / (1024 * 1024)).toFixed(2)} MB
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              <div className="w-10 h-10 rounded-lg bg-neutral-800/80 flex items-center justify-center mx-auto text-neutral-400">
                <Upload className="w-5 h-5" />
              </div>
              <p className="text-sm font-medium text-neutral-300">
                Click to browse or drop file here
              </p>
              <p className="text-xs text-neutral-500">
                CSV or XLSX · Max 100,000 rows
              </p>
            </div>
          )}
        </div>

        {file?.name.endsWith(".xlsx") && (
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-neutral-400">
              Sheet Name (Optional)
            </label>
            <input
              type="text"
              value={sheetName}
              onChange={(e) => setSheetName(e.target.value)}
              placeholder="First sheet used if blank"
              className="w-full text-xs bg-neutral-900 border border-neutral-800 rounded px-3 py-2 text-neutral-200 placeholder-neutral-600 focus:outline-none focus:border-neutral-600"
            />
          </div>
        )}

        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={isUploading}
            className="px-3.5 py-1.5 text-xs text-neutral-400 hover:text-neutral-200 rounded border border-neutral-800 hover:bg-neutral-900 transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleUpload}
            disabled={!file || isUploading}
            className="px-4 py-1.5 text-xs font-medium bg-neutral-100 text-neutral-950 hover:bg-white rounded transition-colors disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-1.5"
          >
            {isUploading ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Ingesting &amp; Profiling...
              </>
            ) : (
              "Upload and Profile"
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

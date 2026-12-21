import { useState, type ChangeEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  KeyRound,
  Upload,
} from "lucide-react";
import { AppLayout } from "../../layouts/AppLayout";
import { extractApiErrorMessage } from "../../services/apiClient";
import {
  confirmExcelImport,
  downloadCredentialReport,
  downloadErrorReport,
  downloadImportTemplate,
  inspectExcelFile,
  listImportBatches,
  previewExcelImport,
} from "../../services/adminService";
import type {
  ConfirmImportResponse,
  ImportType,
  InspectExcelResponse,
  PreviewImportResponse,
} from "../../types/admin";

export function ExcelImportPage() {
  const queryClient = useQueryClient();
  const [importType, setImportType] = useState<ImportType>("STUDENT");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedSheet, setSelectedSheet] = useState<string>("");
  const [inspectData, setInspectData] = useState<InspectExcelResponse | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [previewData, setPreviewData] = useState<PreviewImportResponse | null>(null);
  const [confirmResult, setConfirmResult] = useState<ConfirmImportResponse | null>(null);
  const [credsDownloaded, setCredsDownloaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const { data: batches = [] } = useQuery({
    queryKey: ["admin-import-batches"],
    queryFn: listImportBatches,
  });

  const runInspect = async (file: File, type: ImportType, sheet?: string) => {
    setBusy(true);
    setError(null);
    setPreviewData(null);
    setConfirmResult(null);
    setCredsDownloaded(false);
    try {
      const result = await inspectExcelFile(file, type, sheet);
      setInspectData(result);
      setSelectedSheet(result.selected_sheet);
      setMapping(result.suggested_mapping);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Could not inspect Excel file."));
    } finally {
      setBusy(false);
    }
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    runInspect(file, importType);
  };

  const handleTypeChange = (type: ImportType) => {
    setImportType(type);
    if (selectedFile) {
      runInspect(selectedFile, type);
    } else {
      setInspectData(null);
      setPreviewData(null);
      setConfirmResult(null);
    }
  };

  const handlePreview = async () => {
    if (!selectedFile || !selectedSheet) return;
    setBusy(true);
    setError(null);
    try {
      const result = await previewExcelImport(selectedFile, importType, mapping, selectedSheet);
      setPreviewData(result);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Validation preview failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleConfirm = async () => {
    if (!selectedFile || !selectedSheet) return;
    setBusy(true);
    setError(null);
    try {
      const result = await confirmExcelImport(selectedFile, importType, mapping, selectedSheet);
      setConfirmResult(result);
      setCredsDownloaded(false);
      queryClient.invalidateQueries({ queryKey: ["admin-import-batches"] });
    } catch (err) {
      setError(extractApiErrorMessage(err, "Import confirmation failed."));
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadCreds = async () => {
    if (!confirmResult?.credential_report_token) return;
    try {
      await downloadCredentialReport(confirmResult.credential_report_token);
      setCredsDownloaded(true);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Could not download credential report."));
    }
  };

  return (
    <AppLayout title="Excel Bulk Import">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
            <div>
              <h2 className="text-lg font-bold">Bulk Account &amp; Department Import</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Supports multi-sheet .xlsx files with configurable column mapping and one-time
                credential reports.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => downloadImportTemplate(importType)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Download className="w-4 h-4" />
            Download {importType} Template (.xlsx)
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/50 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
          >
            {error}
          </div>
        )}

        {/* Step 1: Import Type & File Upload */}
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
          <h2 className="text-sm font-semibold">1. Select Import Type &amp; Upload Workbook</h2>
          <div className="flex flex-wrap gap-2">
            {(["STUDENT", "FACULTY", "DEPARTMENT"] as ImportType[]).map((type) => (
              <button
                key={type}
                type="button"
                onClick={() => handleTypeChange(type)}
                className={`rounded-lg px-4 py-2 text-xs font-semibold border ${
                  importType === type
                    ? "bg-indigo-600 text-white border-indigo-600"
                    : "border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                {type}
              </button>
            ))}
          </div>

          <label className="flex items-center gap-3 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 p-4 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-950">
            <Upload className="w-5 h-5 text-indigo-500" />
            <div className="text-sm">
              <span className="font-medium">
                {selectedFile ? selectedFile.name : "Choose an .xlsx workbook"}
              </span>
              <p className="text-xs text-slate-500">Maximum size 5 MB (.xlsx)</p>
            </div>
            <input type="file" accept=".xlsx" onChange={handleFileChange} className="hidden" />
          </label>
        </section>

        {/* Step 2: Sheet Selection & Configurable Column Mapping */}
        {inspectData && (
          <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-semibold">2. Map Excel Columns</h2>
              <div className="flex items-center gap-2 text-xs">
                <label htmlFor="sheetSelect" className="font-medium text-slate-500">
                  Worksheet:
                </label>
                <select
                  id="sheetSelect"
                  value={selectedSheet}
                  onChange={(e) => selectedFile && runInspect(selectedFile, importType, e.target.value)}
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5"
                >
                  {inspectData.sheets.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {inspectData.target_fields.map((field) => (
                <div key={field.key}>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                    {field.label} {field.required && <span className="text-rose-500">*</span>}
                  </label>
                  <select
                    value={mapping[field.key] || ""}
                    onChange={(e) =>
                      setMapping((prev) => ({ ...prev, [field.key]: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
                  >
                    <option value="">-- Not Mapped --</option>
                    {inspectData.headers.map((header) => (
                      <option key={header} value={header}>
                        {header}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>

            <button
              type="button"
              disabled={busy}
              onClick={handlePreview}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? "Validating..." : "Validate & Preview Rows"}
            </button>
          </section>
        )}

        {/* Step 3: Validation Preview */}
        {previewData && (
          <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-semibold">3. Validation Preview</h2>
              <div className="flex items-center gap-3 text-xs font-semibold">
                <span className="text-emerald-600 dark:text-emerald-400">
                  Valid: {previewData.summary.valid_count}
                </span>
                <span className="text-rose-600 dark:text-rose-400">
                  Invalid: {previewData.summary.invalid_count}
                </span>
              </div>
            </div>

            {previewData.invalid_rows.length > 0 && (
              <div className="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50/50 dark:bg-rose-950/30 p-3 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-700 dark:text-rose-300">
                  <AlertTriangle className="w-4 h-4" />
                  Row-Specific Errors (These rows will be skipped if you confirm)
                </div>
                <ul className="space-y-1 text-xs text-rose-700 dark:text-rose-300">
                  {previewData.invalid_rows.slice(0, 15).map((row) => (
                    <li key={row.row_number}>
                      <strong>Row {row.row_number}:</strong> {row.errors.join(" • ")}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {previewData.summary.valid_count > 0 && !confirmResult && (
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirm}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CheckCircle2 className="w-4 h-4" />
                Confirm Import ({previewData.summary.valid_count} Valid Rows)
              </button>
            )}
          </section>
        )}

        {/* Step 4: Result & One-Time Credential Download */}
        {confirmResult && (
          <section className="rounded-xl border border-emerald-200 dark:border-emerald-800 bg-emerald-50/50 dark:bg-emerald-950/30 p-5 space-y-3">
            <h2 className="text-sm font-semibold text-emerald-800 dark:text-emerald-300">
              Import Completed (#{confirmResult.batch.id})
            </h2>
            <p className="text-sm">
              Created <strong>{confirmResult.batch.created_count}</strong> records; skipped{" "}
              <strong>{confirmResult.batch.skipped_count}</strong> invalid rows.
            </p>
            <div className="flex flex-wrap gap-3">
              {confirmResult.credential_report_token && (
                <button
                  type="button"
                  disabled={credsDownloaded}
                  onClick={handleDownloadCreds}
                  className="inline-flex items-center gap-2 rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                >
                  <KeyRound className="w-4 h-4" />
                  {credsDownloaded
                    ? "Credential Report Downloaded & Purged"
                    : "Download One-Time Credential Report (.xlsx)"}
                </button>
              )}
              {confirmResult.has_error_report && (
                <button
                  type="button"
                  onClick={() => downloadErrorReport(confirmResult.batch.id)}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-4 py-2 text-xs font-medium"
                >
                  <Download className="w-4 h-4" />
                  Download Error Report (.xlsx)
                </button>
              )}
            </div>
          </section>
        )}

        {/* Recent Import Batches */}
        <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-sm">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">
            Recent Import Batches
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">File / Sheet</th>
                <th className="px-4 py-2.5">Created</th>
                <th className="px-4 py-2.5">Skipped</th>
                <th className="px-4 py-2.5 text-right">Errors</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {batches.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-4 text-center text-slate-500">
                    No import batches yet.
                  </td>
                </tr>
              ) : (
                batches.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-2.5 font-semibold">{b.import_type}</td>
                    <td className="px-4 py-2.5">
                      {b.filename} {b.sheet_name ? `(${b.sheet_name})` : ""}
                    </td>
                    <td className="px-4 py-2.5 text-emerald-600 dark:text-emerald-400">
                      {b.created_count}
                    </td>
                    <td className="px-4 py-2.5 text-amber-600 dark:text-amber-400">
                      {b.skipped_count}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {b.has_error_report ? (
                        <button
                          type="button"
                          onClick={() => downloadErrorReport(b.id)}
                          className="text-indigo-600 dark:text-indigo-400 hover:underline"
                        >
                          Download
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      </div>
    </AppLayout>
  );
}

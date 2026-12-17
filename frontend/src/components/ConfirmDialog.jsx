import { ShieldAlert } from 'lucide-react'

export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  confirmText,
  cancelLabel = 'Cancel',
  loading = false,
  loadingLabel = 'Submitting...',
  onConfirm,
  onCancel,
}) {
  if (!open) return null
  const finalConfirmLabel = confirmLabel || confirmText || 'Confirm Submit'

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-3 sm:p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl border border-[#00FFFF]/30">
        <div className="p-5 sm:p-6">
          <div className="flex items-center gap-3 mb-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#FF6600]/15 text-[#FF6600]">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <h3 className="text-base sm:text-lg font-bold text-[#010D47]">{title}</h3>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed">{message}</p>
        </div>
        <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-end gap-2.5 sm:gap-3 bg-[#F5F7FC] px-5 py-3.5 sm:px-6 sm:py-4 border-t border-slate-200">
          <button
            type="button"
            disabled={loading}
            onClick={onCancel}
            className="btn-secondary w-full sm:w-auto py-2 px-4 text-xs sm:text-sm"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onConfirm}
            className="btn-primary w-full sm:w-auto py-2 px-4 text-xs sm:text-sm"
          >
            {loading ? loadingLabel : finalConfirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}

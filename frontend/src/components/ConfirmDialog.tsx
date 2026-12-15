import { useEffect, useRef, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/Button";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Validate",
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const [validating, setValidating] = useState(false);
  const onCancelRef = useRef(onCancel);
  const validatingRef = useRef(validating);
  onCancelRef.current = onCancel;
  validatingRef.current = validating;

  useEffect(() => {
    if (!open) return;
    document.getElementById("confirmation-cancel")?.focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !validatingRef.current) onCancelRef.current();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [open]);

  if (!open) return null;

  const validate = async () => {
    setValidating(true);
    try {
      await onConfirm();
    } catch {
      // Callers show operation errors in their page message.
      return;
    } finally {
      setValidating(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-ink/50 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !validating) onCancel();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirmation-title"
        aria-describedby="confirmation-description"
        className="w-full max-w-md rounded-lg border border-border bg-paper p-5 shadow-2xl"
      >
        <div className="flex items-start gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-hold-soft text-hold">
            <AlertTriangle className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <h2 id="confirmation-title" className="text-base font-semibold text-ink">
              {title}
            </h2>
            <p id="confirmation-description" className="mt-1 text-sm leading-relaxed text-ink-secondary">
              {description}
            </p>
          </div>
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <Button
            id="confirmation-cancel"
            variant="secondary"
            onClick={onCancel}
            disabled={validating}
          >
            Cancel
          </Button>
          <Button variant="primary" onClick={validate} disabled={validating}>
            {validating ? "Validating…" : confirmLabel}
          </Button>
        </div>
      </section>
    </div>
  );
}

import { useCallback, useEffect, useState } from "react";
import { Send } from "lucide-react";
import { api } from "@/services/api";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { SectionHeader } from "@/components/SectionHeader";

export function Telegram({ portfolioName }: { portfolioName: string }) {
  const [confirmation, setConfirmation] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    onConfirm: () => void | Promise<void>;
  } | null>(null);
  const [message, setMessage] = useState("*TradeMind* test message \\- notifier is working\\.");
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [sending, setSending] = useState(false);
  const [status, setStatus] = useState<{ ok: boolean; text: string; preview?: string } | null>(null);

  useEffect(() => {
    api
      .systemStatus()
      .then((s) => setConfigured(s.telegram_configured))
      .catch(() => setConfigured(null));
  }, []);

  const sendTest = useCallback(async () => {
    setSending(true);
    setStatus(null);
    try {
      const res = await api.telegramTest(message);
      setStatus({ ok: res.ok, text: res.message || "Test message sent." });
    } catch (err: unknown) {
      setStatus({ ok: false, text: err instanceof Error ? err.message : "Failed to send test message." });
    } finally {
      setSending(false);
    }
  }, [message]);

  const sendReport = useCallback(async () => {
    setSending(true);
    setStatus(null);
    try {
      const res = await api.telegramReport(portfolioName);
      setStatus({
        ok: res.ok,
        text: res.message || "Daily report sent.",
        preview: res.report_preview,
      });
    } catch (err: unknown) {
      setStatus({ ok: false, text: err instanceof Error ? err.message : "Failed to send daily report." });
    } finally {
      setSending(false);
    }
  }, [portfolioName]);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Telegram Reports"
        subtitle="Send test notifications or live portfolio summaries to your Telegram chat."
        actions={
          configured !== null && (
            <span className={`badge ${configured ? "badge-buy" : "badge-hold"}`}>
              {configured ? "Bot configured" : "Env vars missing"}
            </span>
          )
        }
      />

      <ConfirmDialog
        open={Boolean(confirmation)}
        title={confirmation?.title ?? ""}
        description={confirmation?.description ?? ""}
        confirmLabel={confirmation?.confirmLabel}
        onCancel={() => setConfirmation(null)}
        onConfirm={async () => {
          const pending = confirmation;
          if (!pending) return;
          await pending.onConfirm();
          setConfirmation(null);
        }}
      />

      <div className="grid gap-4 md:grid-cols-2">
        <Card header={<h2 className="h3">Test message</h2>}>
          <textarea
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            rows={4}
            className="input mono text-xs"
            placeholder="MarkdownV2 message…"
          />
          <Button
            variant="primary"
            onClick={() =>
              setConfirmation({
                title: "Send this test message?",
                description: "The message will be sent to the Telegram chat configured on the backend.",
                confirmLabel: "Validate & send",
                onConfirm: sendTest,
              })
            }
            disabled={sending || !message.trim()}
            className="mt-3 w-full"
          >
            <Send className="h-3.5 w-3.5" />
            {sending ? "Sending…" : "Send test message"}
          </Button>
        </Card>

        <Card header={<h2 className="h3">Daily summary report ({portfolioName})</h2>}>
          <p className="text-xs sm:text-sm text-ink-secondary mb-4 leading-relaxed">
            Compiles live equity, cash, P&amp;L, open positions, today&apos;s fills, recent signals,
            and alert counts for account <span className="mono font-semibold">{portfolioName}</span>{" "}
            and posts it to your configured Telegram chat.
          </p>
          <Button
            variant="secondary"
            onClick={() =>
              setConfirmation({
                title: "Send the portfolio report?",
                description:
                  "The current equity, cash, profit and loss, positions, fills, signals, and alert counts for " +
                  portfolioName +
                  " will be sent to the configured Telegram chat.",
                confirmLabel: "Validate & send report",
                onConfirm: sendReport,
              })
            }
            disabled={sending}
            className="w-full"
          >
            <Send className="h-3.5 w-3.5" />
            {sending ? "Sending…" : "Send daily report"}
          </Button>
          <p className="mt-3 text-xs text-muted">
            Requires <code className="mono">TELEGRAM_BOT_TOKEN</code> and{" "}
            <code className="mono">TELEGRAM_CHAT_ID</code> in the backend <code className="mono">.env</code>.
          </p>
        </Card>
      </div>

      {status && (
        <Card className={`border-l-2 ${status.ok ? "border-l-buy" : "border-l-sell"}`}>
          <p className={`text-xs font-medium ${status.ok ? "text-buy" : "text-sell"}`}>
            {status.text}
          </p>
          {status.preview && (
            <pre className="mt-2 p-2.5 bg-panel rounded border border-border text-[11px] mono text-ink-secondary whitespace-pre-wrap">
              {status.preview}
            </pre>
          )}
        </Card>
      )}
    </div>
  );
}

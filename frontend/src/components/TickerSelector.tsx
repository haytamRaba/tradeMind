import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import { ChevronDown, Search, X } from "lucide-react";

import { api } from "@/services/api";
import type { SymbolItem } from "@/types";

// Lightweight module cache for default symbol list to avoid redundant fetches across pages.
let defaultSymbolsCache: SymbolItem[] | null = null;

interface TickerSelectorProps {
  value: string;
  onChange: (symbol: string) => void;
  label?: string;
  placeholder?: string;
  disabled?: boolean;
}

export function TickerSelector({
  value,
  onChange,
  label = "Ticker symbol",
  placeholder = "Search symbol or company…",
  disabled,
}: TickerSelectorProps) {
  const listId = useId();
  const inputId = useId();
  const [open, setOpen] = useState(false);
  const [local, setLocal] = useState(value);
  const [symbols, setSymbols] = useState<SymbolItem[]>(defaultSymbolsCache ?? []);
  const [highlighted, setHighlighted] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setLocal(value);
  }, [value]);

  useEffect(() => {
    const q = local.trim();
    if (!q && defaultSymbolsCache) {
      setSymbols(defaultSymbolsCache);
      return;
    }
    const ctrl = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const res = await api.symbols(q || undefined, q ? 50 : 100, ctrl.signal);
        if (!q) defaultSymbolsCache = res.symbols;
        setSymbols(res.symbols);
        setHighlighted(0);
      } catch (err: unknown) {
        if ((err as { name?: string })?.name !== "AbortError") {
          setSymbols([]);
        }
      }
    }, q ? 120 : 0);

    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [local]);

  const select = useCallback(
    (symbol: string) => {
      const s = symbol.toUpperCase().trim();
      if (!s) return;
      onChange(s);
      setLocal(s);
      setOpen(false);
      setHighlighted(0);
    },
    [onChange]
  );

  const visibleSymbols = local.trim() ? symbols : symbols.slice(0, 12);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      setOpen(true);
      return;
    }
    if (e.key === "Escape") {
      setOpen(false);
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlighted((h) => Math.min(h + 1, Math.max(visibleSymbols.length - 1, 0)));
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlighted((h) => Math.max(h - 1, 0));
      return;
    }
    if (e.key === "Enter") {
      e.preventDefault();
      if (open && visibleSymbols[highlighted]) {
        select(visibleSymbols[highlighted].symbol);
      } else if (local.trim()) {
        select(local);
      }
    }
  };

  return (
    <div
      className="relative w-full"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) {
          setOpen(false);
        }
      }}
    >
      {label && (
        <label htmlFor={inputId} className="label">
          {label}
        </label>
      )}
      <div className="relative w-full">
        <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted" />
        <input
          id={inputId}
          ref={inputRef}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          disabled={disabled}
          value={local}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setLocal(e.target.value.toUpperCase());
            setOpen(true);
            setHighlighted(0);
          }}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          className="input pl-9 pr-14 mono uppercase"
        />
        <div className="absolute right-1.5 top-1/2 -translate-y-1/2 flex items-center gap-0.5">
          {local && !disabled && (
            <button
              type="button"
              onMouseDown={(e) => {
                e.preventDefault();
                setLocal("");
                setOpen(true);
                inputRef.current?.focus();
              }}
              className="p-1 text-muted hover:text-ink rounded"
              aria-label="Clear ticker"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
          <button
            type="button"
            onMouseDown={(e) => {
              e.preventDefault();
              setOpen((o) => !o);
            }}
            disabled={disabled}
            className="p-1 text-muted hover:text-ink rounded"
            aria-label="Toggle symbol list"
          >
            <ChevronDown className="h-4 w-4" />
          </button>
        </div>
      </div>

      {open && !disabled && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-30 mt-1 w-full max-h-64 overflow-y-auto rounded-md border border-border bg-paper shadow-sm divide-y divide-border"
        >
          {visibleSymbols.length === 0 ? (
            <li
              role="option"
              aria-selected={false}
              onMouseDown={(e) => {
                e.preventDefault();
                if (local.trim()) select(local);
              }}
              className="px-3 py-2.5 text-xs text-ink-secondary cursor-pointer hover:bg-panel-hover"
            >
              {local.trim()
                ? `Use custom symbol "${local.trim().toUpperCase()}"`
                : "Type to search symbols"}
            </li>
          ) : (
            visibleSymbols.map((s, i) => {
              const isSelected = value.toUpperCase() === s.symbol;
              const isHighlighted = i === highlighted;
              return (
                <li
                  key={s.symbol}
                  role="option"
                  aria-selected={isSelected}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    select(s.symbol);
                  }}
                  className={`px-3 py-2 text-xs cursor-pointer flex items-center justify-between gap-2 ${
                    isHighlighted ? "bg-panel-hover" : "hover:bg-panel-hover"
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className={`mono font-semibold ${isSelected ? "text-buy" : "text-ink"}`}>
                      {s.symbol}
                    </span>
                    <span className="text-ink-secondary truncate">{s.name}</span>
                  </div>
                  <span className="text-[10px] text-muted shrink-0 hidden sm:inline">
                    {s.exchange}
                  </span>
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}

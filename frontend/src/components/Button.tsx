import React from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";
type Size = "sm" | "md";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export function Button({
  variant = "primary",
  size = "md",
  children,
  className,
  disabled,
  type = "button",
  ...props
}: ButtonProps) {
  const sizes: Record<Size, string> = {
    sm: "px-2.5 py-1 text-xs",
    md: "px-3.5 py-1.5 text-sm",
  };

  const base =
    "inline-flex items-center justify-center gap-1.5 border rounded-md font-medium outline-none transition whitespace-nowrap disabled:opacity-50 disabled:cursor-not-allowed";

  const variants: Record<Variant, string> = {
    primary: "bg-buy border-buy text-white hover:bg-[#047857] hover:border-[#047857]",
    secondary:
      "bg-paper border-border text-ink-secondary hover:bg-panel-hover hover:border-border-focus hover:text-ink",
    danger:
      "bg-paper border-sell text-sell hover:bg-sell hover:border-sell hover:text-white",
    ghost:
      "bg-transparent border-transparent text-ink-secondary hover:bg-panel-hover hover:text-ink",
  };

  return (
    <button
      type={type}
      className={`${base} ${sizes[size]} ${variants[variant]} ${className ?? ""}`}
      disabled={disabled}
      {...props}
    >
      {children}
    </button>
  );
}

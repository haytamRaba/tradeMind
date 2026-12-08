import React from "react";

interface CardProps {
  children: React.ReactNode;
  header?: React.ReactNode;
  padded?: boolean;
  className?: string;
}

export function Card({
  children,
  header,
  padded = true,
  className,
}: CardProps) {
  return (
    <section className={`panel-white min-w-0 ${padded ? "p-4 sm:p-5" : "p-0"} ${className ?? ""}`}>
      {header && (
        <div className="mb-3 sm:mb-4 border-b border-border pb-2.5">
          {header}
        </div>
      )}
      {children}
    </section>
  );
}

import React from "react";

interface ShinyTextProps {
  text: string;
  disabled?: boolean;
  speed?: number;
  className?: string;
}

export function ShinyText({
  text,
  disabled = false,
  speed = 5,
  className = "",
}: ShinyTextProps) {
  const animationDuration = `${speed}s`;

  return (
    <span
      className={`inline-block ${
        disabled
          ? "text-neutral-200"
          : "bg-clip-text text-transparent bg-[linear-gradient(110deg,#a1a1aa,45%,#ffffff,55%,#a1a1aa)] [background-size:200%_100%] animate-[shine_5s_linear_infinite] motion-reduce:animate-none motion-reduce:text-neutral-200 motion-reduce:bg-none"
      } ${className}`}
      style={{ animationDuration }}
    >
      {text}
    </span>
  );
}

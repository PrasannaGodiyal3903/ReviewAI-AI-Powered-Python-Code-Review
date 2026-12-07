import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-label text-label-md",
  {
    variants: {
      variant: {
        error: "bg-error-container text-on-error-container",
        warning: "bg-warning-container text-on-warning-container",
        info: "bg-info-container text-on-info-container",
        success: "bg-success-container text-on-success-container",
        numeric:
          "min-w-[22px] justify-center rounded px-1.5 py-0.5 bg-surface-container-high text-on-surface border border-outline-variant tabular-nums text-label-sm",
        neutral:
          "bg-surface-container-high text-on-surface-variant border border-outline-variant",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };

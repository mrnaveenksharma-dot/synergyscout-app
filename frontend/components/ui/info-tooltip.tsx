"use client";

import * as React from "react";
import { AlertTriangle, ExternalLink, Info } from "lucide-react";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export interface InfoTooltipContent {
  title: string;
  purpose: string;
  stage?: string;
  getKey?: { label: string; url?: string };
  quota?: string;
  dependencies?: string;
  warning?: string;
}

interface InfoTooltipProps {
  content: InfoTooltipContent;
  className?: string;
}

function TooltipField({
  label,
  children,
  tone = "slate",
}: {
  label: string;
  children: React.ReactNode;
  tone?: "slate" | "blue" | "amber";
}) {
  return (
    <div className="space-y-0.5">
      <div
        className={cn(
          "text-[10px] font-semibold uppercase tracking-wide",
          tone === "amber" ? "text-amber-600 dark:text-amber-400" : "text-slate-400 dark:text-slate-500",
        )}
      >
        {label}
      </div>
      <div
        className={cn(
          "text-xs leading-relaxed",
          tone === "amber"
            ? "text-amber-700 dark:text-amber-400"
            : "text-slate-600 dark:text-slate-300",
        )}
      >
        {children}
      </div>
    </div>
  );
}

export function InfoTooltip({ content, className }: InfoTooltipProps) {
  return (
    <TooltipProvider delayDuration={200}>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            type="button"
            aria-label={`More about ${content.title}`}
            className={cn(
              "inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-slate-100 hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-light/60 dark:hover:bg-slate-800 dark:hover:text-brand-light",
              className,
            )}
          >
            <Info className="h-3 w-3" />
          </button>
        </TooltipTrigger>
        <TooltipContent side="right" align="start" className="w-72 p-3.5">
          <div className="space-y-2.5">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">
              {content.title}
            </div>
            <TooltipField label="What is it">{content.purpose}</TooltipField>
            {content.stage && (
              <TooltipField label="Used for">{content.stage}</TooltipField>
            )}
            {content.getKey && (
              <TooltipField label="Get a key" tone="blue">
                <span className="flex items-start gap-1">
                  <span>{content.getKey.label}</span>
                  {content.getKey.url && (
                    <a
                      href={content.getKey.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-0.5 font-medium text-brand underline decoration-dotted hover:text-brand-light dark:text-brand-light"
                    >
                      {new URL(content.getKey.url).hostname}
                      <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  )}
                </span>
              </TooltipField>
            )}
            {content.quota && <TooltipField label="Cost / quota">{content.quota}</TooltipField>}
            {content.dependencies && (
              <TooltipField label="Dependencies">{content.dependencies}</TooltipField>
            )}
            {content.warning && (
              <div className="flex items-start gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-2 py-1.5 dark:border-amber-500/30 dark:bg-amber-500/10">
                <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-amber-600 dark:text-amber-400" />
                <div className="text-xs leading-relaxed text-amber-700 dark:text-amber-400">
                  {content.warning}
                </div>
              </div>
            )}
          </div>
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}

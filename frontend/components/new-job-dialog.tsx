"use client";

import * as React from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Sparkles } from "lucide-react";
import { ApiError, createJob } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "./ui/dialog";
import { useRouter } from "next/navigation";

export function NewJobDialog() {
  const router = useRouter();
  const open = useAppStore((s) => s.newJobDialogOpen);
  const setOpen = useAppStore((s) => s.setNewJobDialogOpen);
  const queryClient = useQueryClient();
  const [title, setTitle] = React.useState("");
  const [location, setLocation] = React.useState("");
  const [rawText, setRawText] = React.useState("");

  React.useEffect(() => {
    if (!open) {
      setTitle("");
      setLocation("");
      setRawText("");
    }
  }, [open]);

  const mutation = useMutation({
    mutationFn: createJob,
    onSuccess: (job) => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      setOpen(false);
      router.push(`/jobs/${job.id}`);
    },
  });

  const canSubmit =
    title.trim().length > 0 &&
    location.trim().length > 0 &&
    rawText.trim().length > 0;

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand dark:text-brand-light" />
            Create a sourcing job
          </DialogTitle>
          <DialogDescription>
            Paste a job description. Synergy Scout parses it, generates X-Ray
            queries, sources profiles and verifies contact details.
          </DialogDescription>
        </DialogHeader>

        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (canSubmit) {
              mutation.mutate({
                title: title.trim(),
                raw_text: rawText.trim(),
                location_constraints: location.trim() || undefined,
              });
            }
          }}
        >
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Job title
            </label>
            <Input
              placeholder="e.g. Senior Python Backend Engineer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              autoFocus
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Location constraints{" "}
              <span className="font-normal text-amber-600 dark:text-amber-500">
                (required — country or city)
              </span>
            </label>
            <Input
              placeholder="e.g. Bangalore, India · Remote · Hybrid"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
            />
            <p className="text-xs text-slate-400">
              Candidates are filtered by country at minimum (e.g. Bangalore
              requires India).
            </p>
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Job description
            </label>
            <Textarea
              placeholder="Paste the full job description here…"
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              className="min-h-[160px] font-mono text-xs"
            />
          </div>

          {mutation.isError && (
            <p role="alert" className="text-xs text-red-500">
              {mutation.error instanceof ApiError
                ? `Job creation failed (HTTP ${mutation.error.status}): ${mutation.error.detail || mutation.error.message}`
                : mutation.error instanceof Error
                  ? `Job creation failed: ${mutation.error.message}`
                  : "Job creation failed. Please check the backend connection and try again."}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={!canSubmit || mutation.isPending}
            >
              {mutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Parsing JD…
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Create &amp; start sourcing
                </>
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

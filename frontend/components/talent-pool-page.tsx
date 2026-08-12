"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, FolderOpen, Plus, RefreshCw, Users } from "lucide-react";
import {
  createTalentCard,
  fetchCardCandidates,
  fetchTalentCards,
  reclassifyTalentPool,
} from "@/lib/api";
import { cn } from "@/lib/utils";
import { pushToast } from "@/stores/toast";
import { useAppStore } from "@/stores/app";
import { Card, CardContent } from "./ui/card";
import { Button } from "./ui/button";
import { Badge } from "./ui/badge";
import { Input } from "./ui/input";
import { Textarea } from "./ui/textarea";
import { Avatar, AvatarFallback } from "./ui/avatar";
import { initials, scoreColor } from "@/lib/utils";
import type { SkillCard } from "@/lib/types";

type BadgeTone = "slate" | "emerald" | "amber" | "blue" | "red" | "purple";
const toneMap: Record<string, BadgeTone> = {
  slate: "slate",
  emerald: "emerald",
  amber: "amber",
};

const COLOR_CLASSES: Record<string, string> = {
  purple: "bg-purple-500",
  red: "bg-red-500",
  blue: "bg-blue-500",
  emerald: "bg-emerald-500",
  amber: "bg-amber-500",
  orange: "bg-orange-500",
  sky: "bg-sky-500",
  teal: "bg-teal-500",
  slate: "bg-slate-500",
};

const COLOR_SOFT: Record<string, string> = {
  purple: "bg-purple-50 text-purple-700 dark:bg-purple-500/10 dark:text-purple-300",
  red: "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300",
  blue: "bg-blue-50 text-blue-700 dark:bg-blue-500/10 dark:text-blue-300",
  emerald: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300",
  amber: "bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-300",
  orange: "bg-orange-50 text-orange-700 dark:bg-orange-500/10 dark:text-orange-300",
  sky: "bg-sky-50 text-sky-700 dark:bg-sky-500/10 dark:text-sky-300",
  teal: "bg-teal-50 text-teal-700 dark:bg-teal-500/10 dark:text-teal-300",
  slate: "bg-slate-100 text-slate-700 dark:bg-slate-500/10 dark:text-slate-300",
};

export function TalentPoolPage() {
  const openCandidate = useAppStore((s) => s.openCandidate);
  const [selectedCard, setSelectedCard] = React.useState<SkillCard | null>(null);
  const [creating, setCreating] = React.useState(false);
  const [name, setName] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [keywords, setKeywords] = React.useState("");
  const [reclassifying, setReclassifying] = React.useState(false);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["talent-cards"],
    queryFn: fetchTalentCards,
  });

  const { data: cardCandidates, isLoading: loadingCandidates } = useQuery({
    queryKey: ["talent-card-candidates", selectedCard?.id],
    queryFn: () => fetchCardCandidates(selectedCard!.id),
    enabled: Boolean(selectedCard),
  });

  const cards = data?.items ?? [];
  const totalPool = cards.reduce((acc, c) => acc + c.candidate_count, 0);

  const handleCreate = async () => {
    if (!name.trim()) return;
    try {
      await createTalentCard({
        name: name.trim(),
        description: description.trim() || undefined,
        keywords: keywords
          .split(",")
          .map((k) => k.trim().toLowerCase())
          .filter(Boolean),
        color: "slate",
      });
      pushToast({ tone: "success", title: "Card created", description: name.trim() });
      setName("");
      setDescription("");
      setKeywords("");
      setCreating(false);
      refetch();
    } catch {
      pushToast({ tone: "error", title: "Could not create card" });
    }
  };

  const handleReclassify = async () => {
    setReclassifying(true);
    try {
      const res = await reclassifyTalentPool();
      pushToast({
        tone: "success",
        title: "Pool reclassified",
        description: `${res.profiles_processed} profiles re-sorted into cards.`,
      });
      refetch();
    } catch {
      pushToast({ tone: "error", title: "Reclassification failed" });
    } finally {
      setReclassifying(false);
    }
  };

  if (selectedCard) {
    const items = cardCandidates?.items ?? [];
    return (
      <div className="mx-auto max-w-7xl px-6 py-8">
        <button
          type="button"
          onClick={() => setSelectedCard(null)}
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
        >
          <ArrowLeft className="h-4 w-4" />
          All cards
        </button>
        <div className="mb-6 flex items-center gap-3">
          <div
            className={cn(
              "flex h-10 w-10 items-center justify-center rounded-lg text-white",
              COLOR_CLASSES[selectedCard.color ?? "slate"] ?? COLOR_CLASSES.slate,
            )}
          >
            <FolderOpen className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              {selectedCard.name}
            </h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              {selectedCard.description ?? "Profiles automatically matched to this card."} ·{" "}
              {items.length} profiles
            </p>
          </div>
        </div>

        {loadingCandidates ? (
          <div className="h-40 animate-pulse rounded-md border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
        ) : items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
            No profiles in this card yet. They&apos;re added automatically as sourcing runs
            complete.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
            {items.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => openCandidate(c.id)}
                className="rounded-lg border border-slate-200 bg-white p-4 text-left transition-colors hover:border-slate-300 hover:shadow-card dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
              >
                <div className="flex items-start gap-3">
                  <Avatar className="h-9 w-9">
                    <AvatarFallback className="bg-slate-100 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {initials(c.full_name)}
                    </AvatarFallback>
                  </Avatar>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {c.full_name}
                    </div>
                    <div className="truncate text-xs text-slate-500 dark:text-slate-400">
                      {c.headline || "—"}
                    </div>
                    {c.current_company && (
                      <div className="mt-0.5 truncate text-xs text-slate-400 dark:text-slate-500">
                        {c.current_company}
                      </div>
                    )}
                  </div>
                  <Badge
                    tone={toneMap[scoreColor(c.fit_score)]}
                    className="shrink-0 font-mono"
                  >
                    {Math.round(c.fit_score)}
                  </Badge>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-midnight-800 text-white dark:bg-slate-800 dark:text-slate-200">
            <FolderOpen className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100">
              Talent Pool
            </h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Every sourced profile lives here, auto-sorted into skill cards.{" "}
              <span className="font-mono text-slate-600 dark:text-slate-300">
                {totalPool}
              </span>{" "}
              placements across {cards.length} cards.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={handleReclassify} disabled={reclassifying}>
            <RefreshCw className={cn("h-4 w-4", reclassifying && "animate-spin")} />
            Re-sort pool
          </Button>
          <Button onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" />
            New card
          </Button>
        </div>
      </div>

      {creating && (
        <Card className="mb-6 border-brand/30 bg-brand/5 dark:border-brand/40">
          <CardContent className="space-y-3 p-5">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Input
                placeholder="Card name (e.g. Rust Systems)"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <Input
                placeholder="Keywords, comma-separated (e.g. rust, tokio, systems)"
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
              />
            </div>
            <Textarea
              placeholder="Optional description — what does this card hold?"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
            />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setCreating(false)}>
                Cancel
              </Button>
              <Button onClick={handleCreate} disabled={!name.trim()}>
                Create card
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="h-32 animate-pulse rounded-lg border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
            />
          ))}
        </div>
      ) : cards.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
          No cards yet. Create one above, or run a sourcing job — profiles sort
          themselves into matching cards automatically.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {cards.map((card) => (
            <button
              key={card.id}
              type="button"
              onClick={() => setSelectedCard(card)}
              className="group rounded-lg border border-slate-200 bg-white p-5 text-left transition-all hover:border-slate-300 hover:shadow-card dark:border-slate-800 dark:bg-slate-900 dark:hover:border-slate-700"
            >
              <div className="flex items-start justify-between">
                <div
                  className={cn(
                    "flex h-9 w-9 items-center justify-center rounded-lg text-white",
                    COLOR_CLASSES[card.color ?? "slate"] ?? COLOR_CLASSES.slate,
                  )}
                >
                  <FolderOpen className="h-4 w-4" />
                </div>
                <Badge
                  className={cn(
                    "font-mono",
                    COLOR_SOFT[card.color ?? "slate"] ?? COLOR_SOFT.slate,
                  )}
                >
                  {card.candidate_count}
                </Badge>
              </div>
              <div className="mt-3 text-sm font-semibold text-slate-900 dark:text-slate-100">
                {card.name}
              </div>
              <p className="mt-1 line-clamp-2 text-xs text-slate-500 dark:text-slate-400">
                {card.description ?? "Profiles automatically matched to this card."}
              </p>
              <div className="mt-3 flex items-center gap-1 text-[11px] text-slate-400 dark:text-slate-500">
                <Users className="h-3 w-3" />
                {card.candidate_count === 1 ? "1 profile" : `${card.candidate_count} profiles`}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

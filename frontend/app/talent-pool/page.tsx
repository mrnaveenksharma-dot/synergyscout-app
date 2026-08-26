import * as React from "react";
import { Suspense } from "react";
import { TalentPoolPage } from "@/components/talent-pool-page";

export default function TalentPool() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl px-4 py-4">
          <div className="mb-6 h-8 w-48 animate-pulse rounded bg-canvas dark:bg-canvas" />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <div
                key={i}
                className="h-32 animate-pulse rounded-lg border border-line bg-surface dark:border-line dark:bg-surface"
              />
            ))}
          </div>
        </div>
      }
    >
      <TalentPoolPage />
    </Suspense>
  );
}

import type { JobDetail, JobFunnel, JobCandidate, PipelineStage } from "@/lib/types";
import type { JobCandidateStagePatch } from "@/lib/api";

export interface JobTabProps {
  job: JobDetail;
  candidates: JobCandidate[];
  funnel: JobFunnel;
  onPatch: (candidateId: string, payload: JobCandidateStagePatch) => void;
  onRunSourcing: () => void;
  onSelectStage: (stage: PipelineStage) => void;
}

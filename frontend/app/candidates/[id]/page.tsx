import CandidateDetailClient from "@/components/candidate-detail";

export default function CandidateDetailPage({
  params,
}: {
  params: { id: string };
}) {
  return <CandidateDetailClient id={params.id} />;
}

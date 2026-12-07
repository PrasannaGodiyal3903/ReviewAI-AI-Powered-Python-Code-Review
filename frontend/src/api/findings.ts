import { apiRequest } from "@/api/client";
import type { FindingDetailResponse } from "@/types/review";

/** Fetch GET /api/findings/{finding_id} for an individual finding's full details. */
export function fetchFindingDetail(
  findingId: string,
  signal?: AbortSignal
): Promise<FindingDetailResponse> {
  return apiRequest<FindingDetailResponse>(`/api/findings/${findingId}`, {
    signal,
  });
}

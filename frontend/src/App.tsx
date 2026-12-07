import { Navigate, Route, Routes } from "react-router-dom";
import { AnalysisResultsPage } from "@/pages/AnalysisResultsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { FindingDetailsPage } from "@/pages/FindingDetailsPage";
import { LandingPage } from "@/pages/LandingPage";
import { ProjectReviewPage } from "@/pages/ProjectReviewPage";
import { QuickReviewPage } from "@/pages/QuickReviewPage";
import { ReviewHistoryPage } from "@/pages/ReviewHistoryPage";

/** Root route map covering all 7 Stitch screens. */
export function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/dashboard" element={<DashboardPage />} />
      <Route path="/quick-review" element={<QuickReviewPage />} />
      <Route path="/project-review" element={<ProjectReviewPage />} />
      <Route path="/reviews" element={<AnalysisResultsPage />} />
      <Route path="/reviews/:reviewId" element={<AnalysisResultsPage />} />
      <Route path="/reviews/:reviewId/findings/:findingId" element={<FindingDetailsPage />} />
      <Route path="/history" element={<ReviewHistoryPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;

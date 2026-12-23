import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AcademicResourcesPage } from "./pages/AcademicResourcesPage";
import { CampusBulletinPage } from "./pages/CampusBulletinPage";
import { CampusMapPage } from "./pages/CampusMapPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { ComplaintsPage } from "./pages/ComplaintsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { FoundationPage } from "./pages/FoundationPage";
import { LoginPage } from "./pages/LoginPage";
import { LostFoundPage } from "./pages/LostFoundPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReputationPage } from "./pages/ReputationPage";
import { ResourceExchangePage } from "./pages/ResourceExchangePage";
import { RideSharingPage } from "./pages/RideSharingPage";
import { ServiceBookingPage } from "./pages/ServiceBookingPage";
import { AdminAnalyticsPage } from "./pages/admin/AdminAnalyticsPage";
import { AdminCampusMapPage } from "./pages/admin/AdminCampusMapPage";
import { AdminReputationPage } from "./pages/admin/AdminReputationPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { DepartmentsPage } from "./pages/admin/DepartmentsPage";
import { ExcelImportPage } from "./pages/admin/ExcelImportPage";

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/status" element={<FoundationPage />} />
              <Route
                path="/change-password"
                element={
                  <ProtectedRoute allowPendingPasswordChange>
                    <ChangePasswordPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/profile"
                element={
                  <ProtectedRoute>
                    <ProfilePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/notifications"
                element={
                  <ProtectedRoute>
                    <NotificationsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/resources"
                element={
                  <ProtectedRoute>
                    <ResourceExchangePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/lost-found"
                element={
                  <ProtectedRoute>
                    <LostFoundPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/rides"
                element={
                  <ProtectedRoute>
                    <RideSharingPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/bulletin"
                element={
                  <ProtectedRoute>
                    <CampusBulletinPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/complaints"
                element={
                  <ProtectedRoute>
                    <ComplaintsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/services"
                element={
                  <ProtectedRoute>
                    <ServiceBookingPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/academic-resources"
                element={
                  <ProtectedRoute>
                    <AcademicResourcesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/campus-map"
                element={
                  <ProtectedRoute>
                    <CampusMapPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/reputation"
                element={
                  <ProtectedRoute>
                    <ReputationPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/departments"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <DepartmentsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/imports"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <ExcelImportPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/users"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <AdminUsersPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/campus-map"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <AdminCampusMapPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/analytics"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <AdminAnalyticsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/reputation"
                element={
                  <ProtectedRoute allowedRoles={["ADMINISTRATOR"]}>
                    <AdminReputationPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;

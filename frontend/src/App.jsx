import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/layout/AppShell';
import {
  AuditLogsPage,
  HelpPage,
  ProfilePage,
  RolesPage,
  SettingsPage,
  SuperAdminDashboardPage,
  UsersPage,
} from '@/pages/AdminPages';
import { AiAssistantPage } from '@/pages/AiAssistantPage';
import { AlertsPage } from '@/pages/AlertsPage';
import { AssetQrScanPage, AssetsPage } from '@/pages/AssetsPage';
import { LoginPage, RegisterOrganizationPage } from '@/pages/AuthPages';
import { BackupsPage } from '@/pages/BackupsPage';
import { ChangeManagementPage } from '@/pages/ChangeManagementPage';
import { CollectorsPage } from '@/pages/CollectorsPage';
import { DashboardPage } from '@/pages/DashboardPage';
import {
  DeviceDetailPage,
  DeviceInventoryPage,
  PortsAndCablesPage,
} from '@/pages/DevicesPages';
import { DiagramDesignerPage } from '@/pages/DiagramDesignerPage';
import { DigitalTwinPage } from '@/pages/DigitalTwinPage';
import { DiscoveryPage } from '@/pages/DiscoveryPage';
import {
  BranchManagementPage,
  BuildingManagementPage,
  DepartmentManagementPage,
  FloorManagementPage,
  OrganizationManagementPage,
} from '@/pages/HierarchyPages';
import { IncidentsPage } from '@/pages/IncidentsPage';
import { IpamPage } from '@/pages/IpamPage';
import { LandingPage } from '@/pages/LandingPage';
import { MonitoringPage } from '@/pages/MonitoringPage';
import { RacksPage } from '@/pages/RacksPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { SshTerminalPage } from '@/pages/SshTerminalPage';
import { TopologyViewerPage } from '@/pages/TopologyViewerPage';
import { TroubleshootingPage } from '@/pages/TroubleshootingPage';
import { VlansPage } from '@/pages/VlansPage';
import { useAuthStore } from '@/stores/authStore';

function ProtectedRoute({ children }) {
  const token = useAuthStore((s) => s.accessToken);
  if (!token) return <Navigate to="/login" replace />;
  return children;
}

function RoleRoute({ role, children }) {
  const user = useAuthStore((s) => s.user);
  if (user?.role?.name !== role) return <Navigate to="/dashboard" replace />;
  return children;
}

function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background p-6 text-center">
      <h1 className="text-4xl font-bold">404</h1>
      <p className="mt-2 text-sm text-muted-foreground">The requested NetInfraX page could not be found.</p>
      <a href="/dashboard" className="mt-4 text-xs font-medium text-primary hover:underline">
        Return to Dashboard
      </a>
    </div>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterOrganizationPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route
          path="/super-admin"
          element={
            <RoleRoute role="super_admin">
              <SuperAdminDashboardPage />
            </RoleRoute>
          }
        />

        {/* Phase 1: Organization & Hierarchy */}
        <Route path="/organizations" element={<OrganizationManagementPage />} />
        <Route path="/branches" element={<BranchManagementPage />} />
        <Route path="/buildings" element={<BuildingManagementPage />} />
        <Route path="/floors" element={<FloorManagementPage />} />
        <Route path="/departments" element={<DepartmentManagementPage />} />

        {/* Phase 2: Diagram Designer, Topology, Inventory, Ports */}
        <Route path="/diagrams" element={<DiagramDesignerPage />} />
        <Route path="/diagrams/:diagramId" element={<DiagramDesignerPage />} />
        <Route path="/topology" element={<TopologyViewerPage />} />
        <Route path="/devices" element={<DeviceInventoryPage />} />
        <Route path="/devices/:deviceId" element={<DeviceDetailPage />} />
        <Route path="/ports-cables" element={<PortsAndCablesPage />} />

        {/* Phase 3: Infrastructure, Assets, Racks, IPAM, VLANs */}
        <Route path="/racks" element={<RacksPage />} />
        <Route path="/assets" element={<AssetsPage />} />
        <Route path="/assets/scan/:qrToken" element={<AssetQrScanPage />} />
        <Route path="/ipam" element={<IpamPage />} />
        <Route path="/vlans" element={<VlansPage />} />

        {/* Phase 4: Discovery, Collectors, Troubleshooting, SSH */}
        <Route path="/discovery" element={<DiscoveryPage />} />
        <Route path="/collectors" element={<CollectorsPage />} />
        <Route path="/troubleshooting" element={<TroubleshootingPage />} />
        <Route path="/ssh-terminal" element={<SshTerminalPage />} />

        {/* Phase 5–6: Monitoring, Alerts, Incidents, Backups, Changes */}
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/incidents" element={<IncidentsPage />} />
        <Route path="/backups" element={<BackupsPage />} />
        <Route path="/change-management" element={<ChangeManagementPage />} />

        {/* Phase 7: AI, Digital Twin, Reports */}
        <Route path="/ai-assistant" element={<AiAssistantPage />} />
        <Route path="/digital-twin" element={<DigitalTwinPage />} />
        <Route path="/reports" element={<ReportsPage />} />

        {/* Phase 1: Administration */}
        <Route path="/users" element={<UsersPage />} />
        <Route path="/roles" element={<RolesPage />} />
        <Route path="/audit-logs" element={<AuditLogsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/help" element={<HelpPage />} />
      </Route>

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

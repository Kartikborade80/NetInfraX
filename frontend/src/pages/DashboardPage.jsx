import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  Building2,
  Cpu,
  GitBranch,
  History,
  Network,
  Router,
  Server,
  Shield,
  Ticket,
} from 'lucide-react';
import { api } from '@/api/client';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui/primitives';

export function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/dashboard/summary')
      .then((res) => setSummary(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading real-time infrastructure overview...</p>;
  }

  if (!summary) {
    return <p className="text-sm text-red-400">Unable to load dashboard summary.</p>;
  }

  const statCards = [
    { label: 'Total Devices', value: summary.total_devices, icon: Server, color: 'text-blue-400' },
    { label: 'Routers', value: summary.total_routers, icon: Router, color: 'text-cyan-400' },
    { label: 'Switches', value: summary.total_switches, icon: Network, color: 'text-indigo-400' },
    { label: 'Firewalls', value: summary.total_firewalls, icon: Shield, color: 'text-red-400' },
    { label: 'Servers', value: summary.total_servers, icon: Cpu, color: 'text-emerald-400' },
    { label: 'Online Devices', value: summary.online_devices, icon: Activity, color: 'text-emerald-400' },
    { label: 'Offline Devices', value: summary.offline_devices, icon: AlertTriangle, color: 'text-red-400' },
    { label: 'Warnings', value: summary.warning_devices, icon: AlertTriangle, color: 'text-amber-400' },
    { label: 'Branches', value: summary.total_branches, icon: Building2, color: 'text-sky-400' },
    { label: 'Buildings', value: summary.total_buildings, icon: Building2, color: 'text-violet-400' },
    { label: 'Diagrams', value: summary.total_diagrams, icon: GitBranch, color: 'text-teal-400' },
    { label: 'Active Incidents', value: summary.active_incidents, icon: Ticket, color: 'text-orange-400' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Infrastructure Overview</h1>
          <p className="text-xs text-muted-foreground">
            Live database telemetry for {summary.organization_name}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/diagrams">
            <Button size="sm">Open Diagram Designer</Button>
          </Link>
          <Link to="/devices">
            <Button size="sm" variant="outline">
              Manage Devices
            </Button>
          </Link>
        </div>
      </div>

      {/* Availability & Health Summary Bar */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Network Availability</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-bold text-emerald-400">
              {summary.network_availability_percent}%
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary.online_devices} online / {summary.offline_devices} offline /{' '}
              {summary.unknown_devices} unmonitored
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              Collectors, VLANs &amp; IPAM
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Active Collectors</span>
              <span className="font-mono font-semibold">{summary.active_collectors}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Total VLANs</span>
              <span className="font-mono font-semibold">{summary.total_vlans}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">IP Utilization</span>
              <span className="font-mono font-semibold">{summary.ip_utilization_percent}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Critical Alerts</span>
              <span className="font-mono font-semibold text-red-400">{summary.critical_alerts}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Physical Footprint</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Branches / Buildings</span>
              <span className="font-mono font-semibold">
                {summary.total_branches} / {summary.total_buildings}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Floors / Departments</span>
              <span className="font-mono font-semibold">
                {summary.total_floors} / {summary.total_departments}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Documented Links</span>
              <span className="font-mono font-semibold">{summary.total_connections}</span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* KPI Grid */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.label}>
              <CardContent className="flex items-center justify-between p-4">
                <div>
                  <p className="text-[11px] text-muted-foreground">{card.label}</p>
                  <p className="mt-1 text-2xl font-bold">{card.value}</p>
                </div>
                <Icon className={`h-6 w-6 ${card.color}`} />
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Recent Changes / Audit Trail */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <History className="h-4 w-4 text-primary" />
              Recent Infrastructure &amp; Configuration Activity
            </CardTitle>
          </div>
          <Link to="/audit-logs">
            <Button size="sm" variant="outline">
              View All Audit Logs
            </Button>
          </Link>
        </CardHeader>
        <CardContent>
          {summary.recent_audit_logs.length === 0 ? (
            <p className="text-xs text-muted-foreground">No recorded changes yet.</p>
          ) : (
            <div className="space-y-2">
              {summary.recent_audit_logs.map((log) => (
                <div
                  key={log.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-background/50 px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <Badge variant="secondary">{log.action}</Badge>
                    <span>{log.summary}</span>
                  </div>
                  <div className="text-[11px] text-muted-foreground">
                    {log.actor_email} · {new Date(log.created_at).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

import { useCallback, useEffect, useState } from 'react';
import { Activity, GitBranch, Search, ShieldAlert, Wrench } from 'lucide-react';
import { api } from '@/api/client';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Select,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

export function TroubleshootingPage() {
  const isLab = useAuthStore((s) => s.user?.organization?.environment_mode === 'lab');
  const [devices, setDevices] = useState([]);
  const [collectors, setCollectors] = useState([]);
  const [tasks, setTasks] = useState([]);

  const [diagForm, setDiagForm] = useState({ operation: 'ping', target: '', collector_id: '' });
  const [searchQuery, setSearchQuery] = useState('');
  const [searchRes, setSearchRes] = useState(null);

  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');
  const [pathRes, setPathRes] = useState(null);

  const [impactDeviceId, setImpactDeviceId] = useState('');
  const [impactRes, setImpactRes] = useState(null);

  const load = useCallback(async () => {
    const [dRes, cRes, tRes] = await Promise.all([
      api.get('/devices'),
      api.get('/collectors'),
      api.get('/troubleshooting/tasks'),
    ]);
    setDevices(dRes.data);
    setCollectors(cRes.data);
    setTasks(tRes.data);
    if (dRes.data.length > 0) {
      setSourceId((v) => v || dRes.data[0].id);
      setTargetId((v) => v || dRes.data[Math.min(1, dRes.data.length - 1)].id);
      setImpactDeviceId((v) => v || dRes.data[0].id);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runTask = async (e, labNow = false) => {
    e.preventDefault();
    await api.post(
      '/troubleshooting/tasks',
      {
        operation: diagForm.operation,
        target: diagForm.target,
        collector_id: diagForm.collector_id || null,
      },
      { params: { execute_lab_now: labNow } }
    );
    load();
  };

  const runSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    const res = await api.get('/troubleshooting/search', { params: { q: searchQuery } });
    setSearchRes(res.data);
  };

  const tracePath = async () => {
    if (!sourceId || !targetId) return;
    const res = await api.get('/troubleshooting/path', {
      params: { source_device_id: sourceId, target_device_id: targetId },
    });
    setPathRes(res.data);
  };

  const runImpact = async () => {
    if (!impactDeviceId) return;
    const res = await api.get(`/troubleshooting/impact/${impactDeviceId}`);
    setImpactRes(res.data);
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Network Troubleshooting Tools</h1>
        <p className="text-xs text-muted-foreground">
          Collector-executed diagnostics, MAC/IP/VLAN lookup, NetworkX path tracing, and outage impact analysis.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Collector Ping / Traceroute / DNS */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Wrench className="h-4 w-4 text-primary" />
              Collector Diagnostics (Ping / Traceroute / DNS)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <form onSubmit={(e) => runTask(e, false)} className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label>Operation</Label>
                  <Select value={diagForm.operation} onChange={(e) => setDiagForm({ ...diagForm, operation: e.target.value })}>
                    <option value="ping">Ping</option>
                    <option value="traceroute">Traceroute</option>
                    <option value="dns_lookup">DNS Lookup</option>
                    <option value="connectivity_test">Connectivity Test</option>
                    <option value="interface_status">Interface Status</option>
                  </Select>
                </div>
                <div>
                  <Label>Collector</Label>
                  <Select value={diagForm.collector_id} onChange={(e) => setDiagForm({ ...diagForm, collector_id: e.target.value })}>
                    <option value="">Any active collector</option>
                    {collectors.map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </Select>
                </div>
              </div>
              <div>
                <Label>Target IP / Hostname</Label>
                <Input required placeholder="10.0.0.1 or core-rtr.corp.local" value={diagForm.target} onChange={(e) => setDiagForm({ ...diagForm, target: e.target.value })} />
              </div>
              <div className="flex gap-2">
                <Button type="submit" size="sm">Queue on Collector</Button>
                {isLab && (
                  <Button type="button" size="sm" variant="outline" onClick={(e) => runTask(e, true)}>
                    Run Lab Probe
                  </Button>
                )}
              </div>
            </form>

            <div className="max-h-44 space-y-1.5 overflow-y-auto pt-2">
              {tasks.map((t) => (
                <div key={t.id} className="rounded border bg-background/60 p-2">
                  <div className="flex justify-between">
                    <span className="font-semibold">{t.operation} → {t.target}</span>
                    <Badge variant="secondary">{t.status}</Badge>
                  </div>
                  {t.output_text && (
                    <pre className="mt-1 whitespace-pre-wrap font-mono text-[11px] text-muted-foreground">
                      {t.output_text}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* MAC / IP / VLAN / Device Search */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Search className="h-4 w-4 text-primary" />
              Device, IP, MAC &amp; VLAN Search
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <form onSubmit={runSearch} className="flex gap-2">
              <Input placeholder="Enter IP, MAC, hostname, or VLAN ID (e.g. 20)..." value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} />
              <Button type="submit" size="sm">Search</Button>
            </form>
            {searchRes && (
              <div className="space-y-2 max-h-56 overflow-y-auto">
                <p className="font-semibold">Devices ({searchRes.devices.length})</p>
                {searchRes.devices.map((d) => (
                  <div key={d.id} className="flex justify-between rounded border p-2">
                    <span>{d.name} ({d.device_type})</span>
                    <span className="font-mono">{d.management_ip || d.mac_address || d.status}</span>
                  </div>
                ))}
                <p className="font-semibold pt-1">Matching Ports ({searchRes.interfaces.length})</p>
                {searchRes.interfaces.map((i) => (
                  <div key={i.id} className="flex justify-between rounded border p-2">
                    <span className="font-mono">{i.port_name}</span>
                    <span>VLAN {i.vlan_id || '-'} · {i.mac_address || i.ip_address || i.status}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Path Trace */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <GitBranch className="h-4 w-4 text-primary" />
              Network Path Visualization
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2">
              <Select value={sourceId} onChange={(e) => setSourceId(e.target.value)}>
                {devices.map((d) => <option key={d.id} value={d.id}>From: {d.name}</option>)}
              </Select>
              <Select value={targetId} onChange={(e) => setTargetId(e.target.value)}>
                {devices.map((d) => <option key={d.id} value={d.id}>To: {d.name}</option>)}
              </Select>
            </div>
            <Button size="sm" onClick={tracePath} disabled={devices.length < 2}>Trace Path</Button>
            {pathRes && (
              <div className="rounded border p-3 space-y-2">
                {!pathRes.reachable ? (
                  <p className="text-red-400">{pathRes.reason}</p>
                ) : (
                  <>
                    <p className="font-semibold text-emerald-400">Reachable in {pathRes.hop_count} hops</p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {pathRes.shortest_path.map((hop, idx) => (
                        <span key={hop.id} className="inline-flex items-center gap-1">
                          <Badge>{hop.name}</Badge>
                          {idx < pathRes.shortest_path.length - 1 && <span>→</span>}
                        </span>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Dependency & Impact Analysis */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              Failure Dependency &amp; Impact Analysis
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex gap-2">
              <Select value={impactDeviceId} onChange={(e) => setImpactDeviceId(e.target.value)}>
                {devices.map((d) => <option key={d.id} value={d.id}>If offline: {d.name}</option>)}
              </Select>
              <Button size="sm" onClick={runImpact} disabled={devices.length === 0}>
                <Activity className="h-3.5 w-3.5" />
                Analyze Impact
              </Button>
            </div>
            {impactRes && (
              <div className="rounded border p-3 space-y-1.5">
                <p><strong>Direct Neighbors:</strong> {impactRes.direct_neighbors.map((n) => n.name).join(', ') || 'None'}</p>
                <p><strong>Estimated Downstream Devices Affected:</strong> {impactRes.impacted_devices.map((n) => n.name).join(', ') || 'None'}</p>
                <p><strong>Affected Departments:</strong> {impactRes.affected_departments.join(', ') || 'None'}</p>
                <p><strong>Affected Buildings:</strong> {impactRes.affected_buildings.join(', ') || 'None'}</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

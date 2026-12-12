import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, GitCompare, Network, Play, Plus, Radar, X } from 'lucide-react';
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
  Modal,
  Select,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

export function DiscoveryPage() {
  const canRun = useAuthStore((s) => s.hasPermission('discovery:run'));
  const isLab = useAuthStore((s) => s.user?.organization?.environment_mode === 'lab');
  const navigate = useNavigate();

  const [scopes, setScopes] = useState([]);
  const [runs, setRuns] = useState([]);
  const [collectors, setCollectors] = useState([]);
  const [diagrams, setDiagrams] = useState([]);
  const [vendors, setVendors] = useState([]);
  const [diffResult, setDiffResult] = useState(null);
  const [selectedDiagramId, setSelectedDiagramId] = useState('');
  const [tab, setTab] = useState('runs'); // runs | vendors

  const [showScopeModal, setShowScopeModal] = useState(false);
  const [scopeForm, setScopeForm] = useState({
    name: '',
    cidr: '10.0.0.0/24',
    collector_id: '',
    schedule_cron: 'manual',
    protocols: 'snmpv3,lldp,cdp,icmp',
  });

  const load = useCallback(async () => {
    const [sRes, rRes, cRes, dRes, vRes] = await Promise.all([
      api.get('/discovery/scopes'),
      api.get('/discovery/runs'),
      api.get('/collectors'),
      api.get('/diagrams'),
      api.get('/discovery/vendors'),
    ]);
    setScopes(sRes.data);
    setRuns(rRes.data);
    setCollectors(cRes.data);
    setDiagrams(dRes.data);
    setVendors(vRes.data.vendors || []);
    if (dRes.data.length > 0 && !selectedDiagramId) {
      setSelectedDiagramId(dRes.data[0].id);
    }
  }, [selectedDiagramId]);

  useEffect(() => {
    load();
  }, [load]);

  const createScope = async (e) => {
    e.preventDefault();
    await api.post('/discovery/scopes', {
      name: scopeForm.name,
      cidr_ranges: scopeForm.cidr.split(',').map((s) => s.trim()).filter(Boolean),
      collector_id: scopeForm.collector_id || null,
      schedule_cron: scopeForm.schedule_cron,
      protocols: scopeForm.protocols.split(',').map((s) => s.trim()).filter(Boolean),
    });
    setShowScopeModal(false);
    setScopeForm({ name: '', cidr: '10.0.0.0/24', collector_id: '', schedule_cron: 'manual', protocols: 'snmpv3,lldp,cdp,icmp' });
    load();
  };

  const triggerRun = async (scopeId, labNow = false) => {
    await api.post(`/discovery/scopes/${scopeId}/run`, null, {
      params: { run_lab_scan: labNow },
    });
    load();
  };

  const verifyNeighbor = async (neighborId, decision) => {
    await api.post(`/discovery/neighbors/${neighborId}/verify`, null, {
      params: { decision },
    });
    load();
  };

  const generateTopology = async (runId) => {
    const res = await api.post(`/discovery/runs/${runId}/generate-topology`);
    navigate(`/diagrams/${res.data.id}`);
  };

  const compareWithDiagram = async (runId) => {
    if (!selectedDiagramId) return;
    const res = await api.get(`/discovery/runs/${runId}/compare-diagram/${selectedDiagramId}`);
    setDiffResult(res.data);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Automatic Network Discovery</h1>
          <p className="text-xs text-muted-foreground">
            Discover authorized IP ranges via SNMPv3, LLDP, CDP, and SSH through your Local Collectors.
          </p>
        </div>
        {canRun && (
          <Button onClick={() => setShowScopeModal(true)}>
            <Plus className="h-4 w-4" />
            Add Authorized Scope
          </Button>
        )}
      </div>

      <div className="flex gap-2 border-b pb-2 text-xs">
        <button
          type="button"
          onClick={() => setTab('runs')}
          className={`rounded-md px-3 py-1.5 font-medium ${
            tab === 'runs' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
          }`}
        >
          Scopes &amp; Discovery Runs
        </button>
        <button
          type="button"
          onClick={() => setTab('vendors')}
          className={`rounded-md px-3 py-1.5 font-medium ${
            tab === 'vendors' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
          }`}
        >
          Supported Multi-Vendor Matrix ({vendors.length})
        </button>
      </div>

      {tab === 'runs' ? (
        <>
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {scopes.map((s) => (
              <Card key={s.id}>
                <CardHeader className="pb-2">
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <Radar className="h-4 w-4 text-primary" />
                    {s.name}
                  </CardTitle>
                  <p className="font-mono text-xs text-primary">{s.cidr_ranges.join(', ')}</p>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <p className="text-muted-foreground">
                    Protocols: {s.protocols.join(', ')} · Schedule: {s.schedule_cron}
                  </p>
                  {canRun && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      <Button size="sm" onClick={() => triggerRun(s.id, false)}>
                        <Play className="h-3.5 w-3.5" />
                        Queue Collector Scan
                      </Button>
                      {isLab && (
                        <Button size="sm" variant="outline" onClick={() => triggerRun(s.id, true)}>
                          Run Lab Scan
                        </Button>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>

          <Card>
            <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-2">
              <CardTitle className="text-sm">Discovery Runs &amp; Neighbor Verification Queue</CardTitle>
              {diagrams.length > 0 && (
                <Select className="w-56 h-8 text-xs" value={selectedDiagramId} onChange={(e) => setSelectedDiagramId(e.target.value)}>
                  {diagrams.map((d) => (
                    <option key={d.id} value={d.id}>Compare vs: {d.name}</option>
                  ))}
                </Select>
              )}
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {runs.length === 0 ? (
                <p className="text-muted-foreground">No discovery runs yet.</p>
              ) : (
                runs.map((run) => (
                  <div key={run.id} className="rounded-lg border p-3 space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Badge>{run.status}</Badge>
                        <span>
                          Discovered: <strong>{run.discovered_devices_count}</strong> · New:{' '}
                          <strong>{run.new_devices_count}</strong> · Unverified Links:{' '}
                          <strong>{run.unverified_links_count}</strong>
                        </span>
                      </div>
                      <div className="flex gap-2">
                        {run.status === 'completed' && (
                          <>
                            <Button size="sm" variant="outline" onClick={() => compareWithDiagram(run.id)}>
                              <GitCompare className="h-3.5 w-3.5" />
                              Compare Diagram
                            </Button>
                            <Button size="sm" onClick={() => generateTopology(run.id)}>
                              <Network className="h-3.5 w-3.5" />
                              Generate Topology
                            </Button>
                          </>
                        )}
                      </div>
                    </div>

                    {run.neighbors.length > 0 && (
                      <div className="space-y-1.5 border-t pt-2">
                        {run.neighbors.map((n) => (
                          <div key={n.id} className="flex flex-wrap items-center justify-between gap-2 rounded bg-background/60 px-2.5 py-1.5">
                            <div>
                              <span className="font-mono font-medium">
                                {n.local_hostname} ({n.local_port || '?'}) → {n.remote_hostname} ({n.remote_port || '?'})
                              </span>
                              <span className="ml-2 text-muted-foreground uppercase">[{n.protocol}]</span>
                              {n.confidence_note && (
                                <p className="text-[11px] text-amber-400">{n.confidence_note}</p>
                              )}
                            </div>
                            <div className="flex items-center gap-1.5">
                              <Badge variant={n.verification_status === 'verified' ? 'default' : 'destructive'}>
                                {n.verification_status}
                              </Badge>
                              {n.verification_status === 'needs_verification' && canRun && (
                                <>
                                  <Button size="sm" variant="outline" onClick={() => verifyNeighbor(n.id, 'verified')}>
                                    <Check className="h-3.5 w-3.5" />
                                  </Button>
                                  <Button size="sm" variant="outline" onClick={() => verifyNeighbor(n.id, 'dismissed')}>
                                    <X className="h-3.5 w-3.5" />
                                  </Button>
                                </>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}

              {diffResult && (
                <div className="rounded-lg border border-primary/40 bg-primary/5 p-3">
                  <p className="font-semibold">Diagram Drift Report ({diffResult.diagram_name})</p>
                  <p className="mt-1">Devices missing from diagram: {diffResult.missing_from_diagram_device_ids.length}</p>
                  <p>Diagram devices not seen in discovery: {diffResult.not_seen_in_discovery_device_ids.length}</p>
                  <p>Undocumented discovered links: {diffResult.undocumented_links.length}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {vendors.map((v) => (
            <Card key={v.vendor}>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">{v.display_name}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-xs text-muted-foreground">
                <p>Netmiko Driver: <span className="font-mono text-foreground">{v.netmiko_driver}</span></p>
                <p>
                  Protocols: {v.supports_snmpv3 ? 'SNMPv3 ' : ''}
                  {v.supports_lldp ? 'LLDP ' : ''}
                  {v.supports_cdp ? 'CDP ' : ''}
                  {v.supports_rest_api ? 'API' : ''}
                </p>
                <p>
                  Capabilities: Backup ({v.supports_config_backup ? 'Yes' : 'No'}) · Restore ({v.supports_config_restore ? 'Yes' : 'No'}) · VLAN Push ({v.supports_vlan_push ? 'Yes' : 'No'})
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Modal open={showScopeModal} onClose={() => setShowScopeModal(false)} title="Create Authorized Discovery Scope">
        <form onSubmit={createScope} className="space-y-3">
          <div>
            <Label>Scope Name</Label>
            <Input required placeholder="Campus Core Subnets" value={scopeForm.name} onChange={(e) => setScopeForm({ ...scopeForm, name: e.target.value })} />
          </div>
          <div>
            <Label>Authorized CIDR Ranges (comma separated)</Label>
            <Input required value={scopeForm.cidr} onChange={(e) => setScopeForm({ ...scopeForm, cidr: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Collector</Label>
              <Select value={scopeForm.collector_id} onChange={(e) => setScopeForm({ ...scopeForm, collector_id: e.target.value })}>
                <option value="">Any active collector</option>
                {collectors.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Schedule</Label>
              <Select value={scopeForm.schedule_cron} onChange={(e) => setScopeForm({ ...scopeForm, schedule_cron: e.target.value })}>
                <option value="manual">Manual</option>
                <option value="hourly">Hourly</option>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowScopeModal(false)}>Cancel</Button>
            <Button type="submit">Save Authorized Scope</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

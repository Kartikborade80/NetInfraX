import { useEffect, useState } from 'react';
import { AlertTriangle, Cpu, Play, Plus, ShieldCheck } from 'lucide-react';
import { api } from '@/api/client';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Select } from '@/components/ui/primitives';

export function DigitalTwinPage() {
  const [state, setState] = useState(null);
  const [selectedFailedIds, setSelectedFailedIds] = useState([]);
  const [redundantSrc, setRedundantSrc] = useState('');
  const [redundantDst, setRedundantDst] = useState('');
  const [simulation, setSimulation] = useState(null);

  useEffect(() => {
    api.get('/digital-twin/state').then((res) => setState(res.data));
  }, []);

  const toggleNode = (id) => {
    setSelectedFailedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const runSimulation = async () => {
    const added = redundantSrc && redundantDst && redundantSrc !== redundantDst ? [[redundantSrc, redundantDst]] : [];
    const res = await api.post('/digital-twin/simulate', {
      failed_device_ids: selectedFailedIds,
      added_redundant_links: added,
    });
    setSimulation(res.data);
  };

  if (!state) return <p className="text-sm text-muted-foreground">Constructing Network Digital Twin...</p>;

  const base = state.verified_baseline;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Network Digital Twin &amp; What-If Analysis</h1>
        <p className="text-xs text-muted-foreground">
          Non-destructive simulation combining verified topology, connections, VLANs, subnets, and dependencies.
        </p>
      </div>

      {/* Verified Baseline */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Verified Nodes</p><p className="text-2xl font-bold">{base.total_nodes}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Verified Links</p><p className="text-2xl font-bold">{base.total_links}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Single Points of Failure</p><p className="text-2xl font-bold text-amber-400">{base.single_points_of_failure.length}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">VLANs / Subnets</p><p className="text-2xl font-bold">{base.total_vlans} / {base.total_subnets}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Config Snapshots</p><p className="text-2xl font-bold">{base.stored_config_snapshots}</p></CardContent></Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Cpu className="h-4 w-4 text-primary" />
              Select Devices to Simulate Outage / Redundancy
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="max-h-64 space-y-1.5 overflow-y-auto">
              {state.nodes.map((node) => {
                const checked = selectedFailedIds.includes(node.id);
                return (
                  <label
                    key={node.id}
                    className={`flex cursor-pointer items-center justify-between rounded border p-2.5 ${
                      checked ? 'border-red-500 bg-red-500/10' : 'hover:bg-accent/40'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <input type="checkbox" checked={checked} onChange={() => toggleNode(node.id)} />
                      <span className="font-medium">{node.name}</span>
                      <span className="text-muted-foreground">({node.device_type})</span>
                    </div>
                    {node.is_spof && <Badge variant="destructive">SPoF</Badge>}
                  </label>
                );
              })}
            </div>

            <div className="border-t pt-3 space-y-2">
              <p className="font-semibold flex items-center gap-1.5">
                <Plus className="h-3.5 w-3.5 text-emerald-400" />
                Optional: Test Hypothetical Redundant Link
              </p>
              <div className="grid grid-cols-2 gap-2">
                <Select value={redundantSrc} onChange={(e) => setRedundantSrc(e.target.value)}>
                  <option value="">Endpoint A (none)</option>
                  {state.nodes.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
                </Select>
                <Select value={redundantDst} onChange={(e) => setRedundantDst(e.target.value)}>
                  <option value="">Endpoint B (none)</option>
                  {state.nodes.map((n) => <option key={n.id} value={n.id}>{n.name}</option>)}
                </Select>
              </div>
            </div>

            <Button onClick={runSimulation} disabled={selectedFailedIds.length === 0}>
              <Play className="h-4 w-4" />
              Run What-If Simulation
            </Button>
          </CardContent>
        </Card>

        <Card className="lg:col-span-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <ShieldCheck className="h-4 w-4 text-primary" />
              Simulation Outcome
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {!simulation ? (
              <p className="text-muted-foreground">
                Choose one or more nodes on the left and run a What-If simulation to preview downstream connectivity impact without modifying production.
              </p>
            ) : (
              <>
                <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-amber-200">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
                  <div>
                    <p className="font-bold">{simulation.result_classification}</p>
                    <p className="mt-0.5 text-[11px]">{simulation.disclaimer}</p>
                  </div>
                </div>
                <p><strong>Simulated Offline:</strong> {simulation.simulated_failures.join(', ')}</p>
                <p>
                  <strong>Estimated Impacted Devices ({simulation.estimated_impacted_devices.length}):</strong>{' '}
                  {simulation.estimated_impacted_devices.map((d) => d.name).join(', ') || 'None (resilient path exists)'}
                </p>
                <p><strong>Estimated Affected Departments:</strong> {simulation.estimated_affected_departments.join(', ') || 'None'}</p>
                <p><strong>Estimated Affected Buildings:</strong> {simulation.estimated_affected_buildings.join(', ') || 'None'}</p>
                <p><strong>Estimated Affected VLANs:</strong> {simulation.estimated_affected_vlans.join(', ') || 'None'}</p>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

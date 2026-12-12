import { useCallback, useEffect, useState } from 'react';
import { Background, Controls, ReactFlow, ReactFlowProvider } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { GitCompare, Layers, Plus, Trash2 } from 'lucide-react';
import { api } from '@/api/client';
import { NetworkConnectionEdge } from '@/components/diagram/NetworkConnectionEdge';
import { NetworkDeviceNode } from '@/components/diagram/NetworkDeviceNode';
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
  Textarea,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

const nodeTypes = { networkDevice: NetworkDeviceNode };
const edgeTypes = { networkConnection: NetworkConnectionEdge };

export function VlansPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const canPropose = useAuthStore((s) => s.hasPermission('configs:propose'));
  const canApprove = useAuthStore((s) => s.hasPermission('configs:approve'));

  const [vlans, setVlans] = useState([]);
  const [subnets, setSubnets] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [devices, setDevices] = useState([]);
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [diffItems, setDiffItems] = useState([]);
  const [tab, setTab] = useState('vlans'); // vlans | diff
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    vlan_id: 10,
    name: '',
    status: 'active',
    department_id: '',
    subnet_id: '',
    gateway_ip: '',
    description: '',
  });
  const [proposalForm, setProposalForm] = useState({
    device_id: '',
    change_summary: '',
    proposed_commands: '',
  });

  const load = useCallback(async () => {
    const [vRes, sRes, dRes, devRes, diffRes] = await Promise.all([
      api.get('/vlans'),
      api.get('/ipam/subnets'),
      api.get('/hierarchy/departments'),
      api.get('/devices'),
      api.get('/vlans/compare/diff'),
    ]);
    setVlans(vRes.data);
    setSubnets(sRes.data);
    setDepartments(dRes.data);
    setDevices(devRes.data);
    setDiffItems(diffRes.data.items || []);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const inspectVlan = async (vlanRecordId) => {
    const res = await api.get(`/vlans/${vlanRecordId}`);
    setSelectedDetail(res.data);
    if (devices.length > 0 && !proposalForm.device_id) {
      setProposalForm((f) => ({ ...f, device_id: devices[0].id }));
    }
  };

  const createVlan = async (e) => {
    e.preventDefault();
    await api.post('/vlans', {
      ...form,
      vlan_id: Number(form.vlan_id),
      department_id: form.department_id || null,
      subnet_id: form.subnet_id || null,
    });
    setShowCreate(false);
    setForm({ vlan_id: 10, name: '', status: 'active', department_id: '', subnet_id: '', gateway_ip: '', description: '' });
    load();
  };

  const submitProposal = async (e) => {
    e.preventDefault();
    if (!selectedDetail) return;
    await api.post(`/vlans/${selectedDetail.vlan.id}/proposals`, proposalForm);
    setProposalForm({ device_id: devices[0]?.id || '', change_summary: '', proposed_commands: '' });
    inspectVlan(selectedDetail.vlan.id);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">VLAN Management</h1>
          <p className="text-xs text-muted-foreground">
            Document VLANs, assign departments, inspect access/trunk ports, visualize VLAN diagrams, and compare drift.
          </p>
        </div>
        {canWrite && (
          <Button onClick={() => setShowCreate(true)}>
            <Plus className="h-4 w-4" />
            Create VLAN
          </Button>
        )}
      </div>

      <div className="flex gap-2 border-b pb-2 text-xs">
        <button
          type="button"
          onClick={() => setTab('vlans')}
          className={`rounded-md px-3 py-1.5 font-medium ${
            tab === 'vlans' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
          }`}
        >
          Documented VLANs ({vlans.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('diff')}
          className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
            tab === 'diff' ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
          }`}
        >
          <GitCompare className="h-3.5 w-3.5" />
          Documented vs Actual Drift ({diffItems.length})
        </button>
      </div>

      {tab === 'vlans' ? (
        <div className="grid gap-4 lg:grid-cols-12">
          <div className="lg:col-span-5 space-y-2.5">
            {vlans.length === 0 ? (
              <Card>
                <CardContent className="p-6 text-center text-xs text-muted-foreground">
                  No VLANs documented yet.
                </CardContent>
              </Card>
            ) : (
              vlans.map((v) => (
                <Card
                  key={v.id}
                  onClick={() => inspectVlan(v.id)}
                  className={`cursor-pointer transition ${
                    selectedDetail?.vlan?.id === v.id ? 'border-primary ring-1 ring-primary' : ''
                  }`}
                >
                  <CardContent className="flex items-center justify-between p-4 text-xs">
                    <div>
                      <div className="flex items-center gap-2">
                        <Layers className="h-4 w-4 text-primary" />
                        <span className="font-mono font-bold">VLAN {v.vlan_id}</span>
                        <span className="font-semibold">{v.name}</span>
                      </div>
                      <p className="mt-1 text-muted-foreground">
                        {v.department_name || 'No Dept'} · {v.subnet_cidr || 'No Subnet'}
                      </p>
                      <p className="mt-0.5 text-[11px] text-muted-foreground">
                        {v.device_count} devices · {v.access_port_count} access · {v.trunk_port_count} trunk ports
                      </p>
                    </div>
                    {canWrite && (
                      <button
                        type="button"
                        onClick={async (e) => {
                          e.stopPropagation();
                          await api.delete(`/vlans/${v.id}`);
                          if (selectedDetail?.vlan?.id === v.id) setSelectedDetail(null);
                          load();
                        }}
                        className="rounded p-1 text-muted-foreground hover:text-red-400"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </CardContent>
                </Card>
              ))
            )}
          </div>

          <div className="lg:col-span-7 space-y-4">
            {!selectedDetail ? (
              <Card>
                <CardContent className="p-8 text-center text-xs text-muted-foreground">
                  Select a VLAN to view participating devices, access/trunk ports, VLAN topology diagram, and change proposals.
                </CardContent>
              </Card>
            ) : (
              <>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm">
                      VLAN {selectedDetail.vlan.vlan_id} — {selectedDetail.vlan.name} Topology
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="h-64 rounded-lg border bg-slate-950/30">
                      <ReactFlowProvider>
                        <ReactFlow
                          nodes={selectedDetail.diagram.nodes}
                          edges={selectedDetail.diagram.edges}
                          nodeTypes={nodeTypes}
                          edgeTypes={edgeTypes}
                          fitView
                        >
                          <Background gap={16} />
                          <Controls />
                        </ReactFlow>
                      </ReactFlowProvider>
                    </div>
                  </CardContent>
                </Card>

                <div className="grid gap-4 md:grid-cols-2">
                  <Card>
                    <CardHeader><CardTitle className="text-sm">Access Ports ({selectedDetail.access_ports.length})</CardTitle></CardHeader>
                    <CardContent className="space-y-1.5 text-xs">
                      {selectedDetail.access_ports.map((p) => (
                        <div key={p.id} className="flex justify-between rounded border p-2">
                          <span className="font-medium">{p.device_name}</span>
                          <span className="font-mono">{p.port_name}</span>
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader><CardTitle className="text-sm">Trunk Ports ({selectedDetail.trunk_ports.length})</CardTitle></CardHeader>
                    <CardContent className="space-y-1.5 text-xs">
                      {selectedDetail.trunk_ports.map((p) => (
                        <div key={p.id} className="flex justify-between rounded border p-2">
                          <span className="font-medium">{p.device_name}</span>
                          <span className="font-mono">{p.port_name}</span>
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                </div>

                <Card>
                  <CardHeader><CardTitle className="text-sm">VLAN Config Change Proposals</CardTitle></CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    {canPropose && devices.length > 0 && (
                      <form onSubmit={submitProposal} className="space-y-2 border-b pb-3">
                        <div className="grid grid-cols-2 gap-2">
                          <Select value={proposalForm.device_id} onChange={(e) => setProposalForm({ ...proposalForm, device_id: e.target.value })}>
                            {devices.map((d) => (
                              <option key={d.id} value={d.id}>{d.name}</option>
                            ))}
                          </Select>
                          <Input required placeholder="Change summary..." value={proposalForm.change_summary} onChange={(e) => setProposalForm({ ...proposalForm, change_summary: e.target.value })} />
                        </div>
                        <Textarea
                          required
                          rows={2}
                          className="font-mono text-xs"
                          placeholder="vlan 20 / switchport access vlan 20"
                          value={proposalForm.proposed_commands}
                          onChange={(e) => setProposalForm({ ...proposalForm, proposed_commands: e.target.value })}
                        />
                        <Button size="sm" type="submit">Submit for Approval</Button>
                      </form>
                    )}

                    {selectedDetail.proposals.map((prop) => (
                      <div key={prop.id} className="rounded border p-2.5 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold">{prop.device_name}: {prop.change_summary}</span>
                          <Badge>{prop.status}</Badge>
                        </div>
                        <pre className="rounded bg-slate-950/60 p-2 font-mono text-[11px]">{prop.proposed_commands}</pre>
                        {canApprove && prop.status === 'pending' && (
                          <div className="flex gap-2 pt-1">
                            <Button
                              size="sm"
                              onClick={async () => {
                                await api.patch(`/vlans/proposals/${prop.id}?decision=approved`);
                                inspectVlan(selectedDetail.vlan.id);
                              }}
                            >
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={async () => {
                                await api.patch(`/vlans/proposals/${prop.id}?decision=rejected`);
                                inspectVlan(selectedDetail.vlan.id);
                              }}
                            >
                              Reject
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </>
            )}
          </div>
        </div>
      ) : (
        <Card>
          <CardHeader><CardTitle className="text-sm">Documented vs. Actual Configuration Comparison</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {diffItems.map((item) => (
              <div key={item.vlan_id} className="flex flex-wrap items-center justify-between gap-2 rounded border p-3">
                <div>
                  <span className="font-mono font-bold">VLAN {item.vlan_id}</span>
                  {item.documented_name && <span className="ml-2 font-medium">({item.documented_name})</span>}
                  <p className="text-muted-foreground">
                    Observed on: {item.observed_on.length > 0 ? item.observed_on.join(', ') : 'No switch ports or configs yet'}
                  </p>
                </div>
                <Badge
                  variant={
                    item.state === 'matched'
                      ? 'default'
                      : item.state === 'undocumented_observed'
                      ? 'destructive'
                      : 'secondary'
                  }
                >
                  {item.state.replace('_', ' ')}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create VLAN Documentation">
        <form onSubmit={createVlan} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>VLAN ID (1–4094)</Label>
              <Input type="number" min={1} max={4094} required value={form.vlan_id} onChange={(e) => setForm({ ...form, vlan_id: e.target.value })} />
            </div>
            <div>
              <Label>VLAN Name</Label>
              <Input required placeholder="Engineering Lab" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Department</Label>
              <Select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
                <option value="">Unassigned</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Linked IP Subnet</Label>
              <Select value={form.subnet_id} onChange={(e) => setForm({ ...form, subnet_id: e.target.value })}>
                <option value="">None</option>
                {subnets.map((s) => (
                  <option key={s.id} value={s.id}>{s.cidr} — {s.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Save VLAN</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

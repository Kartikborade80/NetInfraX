import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Boxes, ExternalLink, Plus, Server, Trash2, Zap } from 'lucide-react';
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

export function RacksPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const [racks, setRacks] = useState([]);
  const [activeRack, setActiveRack] = useState(null);
  const [devices, setDevices] = useState([]);
  const [branches, setBranches] = useState([]);
  const [viewMode, setViewMode] = useState('both'); // front | rear | both
  const [selectedItem, setSelectedItem] = useState(null);

  const [showCreateRack, setShowCreateRack] = useState(false);
  const [showMountModal, setShowMountModal] = useState(false);
  const [mountError, setMountError] = useState('');

  const [rackForm, setRackForm] = useState({
    name: '',
    code: '',
    total_units: 42,
    branch_id: '',
    location_detail: '',
    power_capacity_watts: 8000,
  });

  const [itemForm, setItemForm] = useState({
    device_id: '',
    label: '',
    item_type: 'switch',
    u_start: 1,
    u_height: 1,
    mounting_side: 'front',
    power_draw_watts: 250,
    color: '#3b82f6',
  });

  const load = useCallback(async () => {
    const [rRes, dRes, bRes] = await Promise.all([
      api.get('/racks'),
      api.get('/devices'),
      api.get('/hierarchy/branches'),
    ]);
    setRacks(rRes.data);
    setDevices(dRes.data);
    setBranches(bRes.data);
    if (rRes.data.length > 0) {
      setActiveRack((prev) => rRes.data.find((r) => r.id === prev?.id) || rRes.data[0]);
    } else {
      setActiveRack(null);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createRack = async (e) => {
    e.preventDefault();
    const res = await api.post('/racks', {
      ...rackForm,
      total_units: Number(rackForm.total_units),
      power_capacity_watts: rackForm.power_capacity_watts ? Number(rackForm.power_capacity_watts) : null,
      branch_id: rackForm.branch_id || null,
    });
    setShowCreateRack(false);
    setRackForm({ name: '', code: '', total_units: 42, branch_id: '', location_detail: '', power_capacity_watts: 8000 });
    await load();
    setActiveRack(res.data);
  };

  const mountItem = async (e) => {
    e.preventDefault();
    if (!activeRack) return;
    setMountError('');
    try {
      await api.post(`/racks/${activeRack.id}/items`, {
        ...itemForm,
        device_id: itemForm.device_id || null,
        u_start: Number(itemForm.u_start),
        u_height: Number(itemForm.u_height),
        power_draw_watts: itemForm.power_draw_watts ? Number(itemForm.power_draw_watts) : null,
      });
      setShowMountModal(false);
      setItemForm({
        device_id: '',
        label: '',
        item_type: 'switch',
        u_start: 1,
        u_height: 1,
        mounting_side: 'front',
        power_draw_watts: 250,
        color: '#3b82f6',
      });
      load();
    } catch (err) {
      setMountError(err.response?.data?.detail || 'Failed to mount item');
    }
  };

  const renderRackElevation = (side) => {
    if (!activeRack) return null;
    const units = Array.from({ length: activeRack.total_units }, (_, idx) => activeRack.total_units - idx);
    const sideItems = activeRack.items.filter(
      (item) => item.mounting_side === side || item.mounting_side === 'full'
    );

    const occupiedMap = new Map();
    sideItems.forEach((item) => {
      for (let u = item.u_start; u < item.u_start + item.u_height; u += 1) {
        occupiedMap.set(u, item);
      }
    });

    return (
      <Card className="flex-1">
        <CardHeader className="pb-2">
          <CardTitle className="flex items-center justify-between text-sm">
            <span className="uppercase tracking-wider">{side} Elevation View</span>
            <Badge variant="secondary">{activeRack.total_units}U</Badge>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="rounded-lg border-2 border-slate-700 bg-slate-950 p-2 space-y-0.5">
            {units.map((u) => {
              const item = occupiedMap.get(u);
              const isTopOfItem = item && item.u_start + item.u_height - 1 === u;
              if (item && !isTopOfItem) {
                return null;
              }
              if (item && isTopOfItem) {
                return (
                  <button
                    key={u}
                    type="button"
                    onClick={() => setSelectedItem(item)}
                    style={{
                      height: `${item.u_height * 26}px`,
                      backgroundColor: `${item.color || '#3b82f6'}26`,
                      borderColor: item.color || '#3b82f6',
                    }}
                    className="flex w-full items-center justify-between rounded border px-2.5 text-left text-xs text-foreground transition hover:brightness-125"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-mono text-[10px] text-muted-foreground">
                        U{item.u_start}
                        {item.u_height > 1 ? `–${item.u_start + item.u_height - 1}` : ''}
                      </span>
                      <Server className="h-3.5 w-3.5 shrink-0" style={{ color: item.color }} />
                      <span className="truncate font-semibold">{item.label}</span>
                    </div>
                    <div className="flex items-center gap-2 text-[10px] text-muted-foreground">
                      <span className="uppercase">{item.item_type}</span>
                      {item.mounting_side === 'full' && <Badge variant="outline">Full Depth</Badge>}
                    </div>
                  </button>
                );
              }

              return (
                <div
                  key={u}
                  className="flex h-[24px] items-center justify-between rounded border border-dashed border-slate-800/90 px-2 text-[10px] text-slate-500"
                >
                  <span className="font-mono">U{u}</span>
                  {canWrite && (
                    <button
                      type="button"
                      onClick={() => {
                        setItemForm((f) => ({ ...f, u_start: u, mounting_side: side }));
                        setMountError('');
                        setShowMountModal(true);
                      }}
                      className="text-[10px] text-slate-400 hover:text-primary"
                    >
                      + Mount
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Graphical Network Rack Management</h1>
          <p className="text-xs text-muted-foreground">
            Manage rack unit allocations, front &amp; rear elevations, available U capacity, and power draw.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {racks.length > 0 && (
            <Select
              className="w-52"
              value={activeRack?.id || ''}
              onChange={(e) => {
                setActiveRack(racks.find((r) => r.id === e.target.value) || null);
                setSelectedItem(null);
              }}
            >
              {racks.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.total_units}U · {r.available_units}U free)
                </option>
              ))}
            </Select>
          )}
          {canWrite && (
            <>
              {activeRack && (
                <Button
                  variant="outline"
                  onClick={() => {
                    setMountError('');
                    setShowMountModal(true);
                  }}
                >
                  <Plus className="h-4 w-4" />
                  Mount Equipment
                </Button>
              )}
              <Button onClick={() => setShowCreateRack(true)}>
                <Plus className="h-4 w-4" />
                Create Rack
              </Button>
            </>
          )}
        </div>
      </div>

      {!activeRack ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12 text-center">
            <Boxes className="mb-3 h-10 w-10 text-primary" />
            <p className="text-sm font-medium">No network racks configured yet</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Create a 12U, 24U, or 42U rack to begin placing switches, routers, servers, and patch panels.
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Total Height</p>
                <p className="text-2xl font-bold">{activeRack.total_units}U</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Occupied / Available</p>
                <p className="text-2xl font-bold text-primary">
                  {activeRack.used_units}U / {activeRack.available_units}U
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <p className="text-xs text-muted-foreground">Space Utilization</p>
                <p className="text-2xl font-bold">{activeRack.utilization_percent}%</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 flex items-center justify-between">
                <div>
                  <p className="text-xs text-muted-foreground">Estimated Power Draw</p>
                  <p className="text-2xl font-bold">{activeRack.total_power_draw_watts}W</p>
                </div>
                <Zap className="h-6 w-6 text-amber-400" />
              </CardContent>
            </Card>
          </div>

          <div className="flex items-center justify-between">
            <div className="flex gap-1 rounded-lg border bg-card p-1 text-xs">
              {[
                { key: 'both', label: 'Front & Rear' },
                { key: 'front', label: 'Front Only' },
                { key: 'rear', label: 'Rear Only' },
              ].map((m) => (
                <button
                  key={m.key}
                  type="button"
                  onClick={() => setViewMode(m.key)}
                  className={`rounded px-3 py-1 font-medium ${
                    viewMode === m.key ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
            {canWrite && (
              <Button
                size="sm"
                variant="destructive"
                onClick={async () => {
                  await api.delete(`/racks/${activeRack.id}`);
                  load();
                }}
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete Rack
              </Button>
            )}
          </div>

          <div className="flex flex-col gap-4 lg:flex-row">
            {(viewMode === 'both' || viewMode === 'front') && renderRackElevation('front')}
            {(viewMode === 'both' || viewMode === 'rear') && renderRackElevation('rear')}

            {selectedItem && (
              <Card className="w-full lg:w-80 shrink-0 h-fit">
                <CardHeader>
                  <CardTitle className="text-sm">{selectedItem.label}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 text-xs">
                  <p>Position: <strong>U{selectedItem.u_start}</strong> ({selectedItem.u_height}U)</p>
                  <p>Side: <strong className="capitalize">{selectedItem.mounting_side}</strong></p>
                  <p>Type: <strong>{selectedItem.item_type}</strong></p>
                  <p>Power: <strong>{selectedItem.power_draw_watts || 0}W</strong></p>
                  {selectedItem.device_id && (
                    <Link to={`/devices/${selectedItem.device_id}`} className="block pt-2">
                      <Button size="sm" className="w-full">
                        <ExternalLink className="h-3.5 w-3.5" />
                        Open Device Configuration
                      </Button>
                    </Link>
                  )}
                  {canWrite && (
                    <Button
                      size="sm"
                      variant="destructive"
                      className="w-full"
                      onClick={async () => {
                        await api.delete(`/racks/${activeRack.id}/items/${selectedItem.id}`);
                        setSelectedItem(null);
                        load();
                      }}
                    >
                      Unmount Item
                    </Button>
                  )}
                </CardContent>
              </Card>
            )}
          </div>
        </>
      )}

      <Modal open={showCreateRack} onClose={() => setShowCreateRack(false)} title="Create Network Rack">
        <form onSubmit={createRack} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Rack Name</Label>
              <Input required placeholder="Server Room Rack A1" value={rackForm.name} onChange={(e) => setRackForm({ ...rackForm, name: e.target.value })} />
            </div>
            <div>
              <Label>Rack Code</Label>
              <Input required placeholder="RK-A1" value={rackForm.code} onChange={(e) => setRackForm({ ...rackForm, code: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Rack Size (U)</Label>
              <Input type="number" min={4} max={60} required value={rackForm.total_units} onChange={(e) => setRackForm({ ...rackForm, total_units: e.target.value })} />
            </div>
            <div>
              <Label>Power Cap (W)</Label>
              <Input type="number" min={0} value={rackForm.power_capacity_watts} onChange={(e) => setRackForm({ ...rackForm, power_capacity_watts: e.target.value })} />
            </div>
            <div>
              <Label>Branch</Label>
              <Select value={rackForm.branch_id} onChange={(e) => setRackForm({ ...rackForm, branch_id: e.target.value })}>
                <option value="">Unassigned</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{b.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div>
            <Label>Location Detail</Label>
            <Input placeholder="Data Center Row 2, Bay 4" value={rackForm.location_detail} onChange={(e) => setRackForm({ ...rackForm, location_detail: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreateRack(false)}>Cancel</Button>
            <Button type="submit">Create Rack</Button>
          </div>
        </form>
      </Modal>

      <Modal open={showMountModal} onClose={() => setShowMountModal(false)} title="Mount Rack Equipment">
        <form onSubmit={mountItem} className="space-y-3">
          {mountError && (
            <div className="rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {mountError}
            </div>
          )}
          <div>
            <Label>Link Inventory Device (Optional)</Label>
            <Select
              value={itemForm.device_id}
              onChange={(e) => {
                const dev = devices.find((d) => d.id === e.target.value);
                setItemForm({
                  ...itemForm,
                  device_id: e.target.value,
                  label: dev ? dev.name : itemForm.label,
                  item_type: dev ? dev.device_type : itemForm.item_type,
                });
              }}
            >
              <option value="">Standalone (e.g. Patch Panel / PDU / UPS)</option>
              {devices.map((d) => (
                <option key={d.id} value={d.id}>{d.name} ({d.device_type})</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Label</Label>
              <Input required value={itemForm.label} onChange={(e) => setItemForm({ ...itemForm, label: e.target.value })} />
            </div>
            <div>
              <Label>Equipment Type</Label>
              <Select value={itemForm.item_type} onChange={(e) => setItemForm({ ...itemForm, item_type: e.target.value })}>
                <option value="switch">Switch</option>
                <option value="router">Router</option>
                <option value="firewall">Firewall</option>
                <option value="server">Server</option>
                <option value="patch_panel">Patch Panel</option>
                <option value="ups">UPS / Power</option>
                <option value="pdu">PDU</option>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-4 gap-2">
            <div>
              <Label>Start U</Label>
              <Input type="number" min={1} max={activeRack?.total_units || 42} required value={itemForm.u_start} onChange={(e) => setItemForm({ ...itemForm, u_start: e.target.value })} />
            </div>
            <div>
              <Label>Height (U)</Label>
              <Input type="number" min={1} max={42} required value={itemForm.u_height} onChange={(e) => setItemForm({ ...itemForm, u_height: e.target.value })} />
            </div>
            <div>
              <Label>Side</Label>
              <Select value={itemForm.mounting_side} onChange={(e) => setItemForm({ ...itemForm, mounting_side: e.target.value })}>
                <option value="front">Front</option>
                <option value="rear">Rear</option>
                <option value="full">Full Depth</option>
              </Select>
            </div>
            <div>
              <Label>Color</Label>
              <Input type="color" value={itemForm.color} onChange={(e) => setItemForm({ ...itemForm, color: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowMountModal(false)}>Cancel</Button>
            <Button type="submit">Mount Equipment</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

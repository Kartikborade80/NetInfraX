import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Download, Globe, Plus, Search, Trash2 } from 'lucide-react';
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

export function IpamPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const [subnets, setSubnets] = useState([]);
  const [activeSubnetId, setActiveSubnetId] = useState('');
  const [ips, setIps] = useState([]);
  const [duplicates, setDuplicates] = useState({ duplicate_ipam_ips: [], device_management_ip_conflicts: [] });
  const [dhcpRecords, setDhcpRecords] = useState([]);
  const [history, setHistory] = useState([]);
  const [devices, setDevices] = useState([]);
  const [tab, setTab] = useState('ips'); // ips | dhcp | history
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [showSubnetModal, setShowSubnetModal] = useState(false);
  const [showIpModal, setShowIpModal] = useState(false);
  const [showDhcpModal, setShowDhcpModal] = useState(false);
  const [formError, setFormError] = useState('');

  const [subnetForm, setSubnetForm] = useState({ name: '', cidr: '', gateway: '', vlan_number: '', is_dhcp_managed: false });
  const [ipForm, setIpForm] = useState({ subnet_id: '', ip_address: '', status: 'assigned', device_id: '', hostname: '', mac_address: '' });
  const [dhcpForm, setDhcpForm] = useState({ subnet_id: '', scope_name: '', range_start: '', range_end: '', lease_duration_seconds: 86400 });

  const load = useCallback(async () => {
    const [subRes, ipRes, dupRes, dhcpRes, histRes, devRes] = await Promise.all([
      api.get('/ipam/subnets'),
      api.get('/ipam/ips', {
        params: {
          subnet_id: activeSubnetId || undefined,
          status_filter: statusFilter || undefined,
          search: search || undefined,
        },
      }),
      api.get('/ipam/duplicates'),
      api.get('/ipam/dhcp'),
      api.get('/ipam/history'),
      api.get('/devices'),
    ]);
    setSubnets(subRes.data);
    setIps(ipRes.data);
    setDuplicates(dupRes.data);
    setDhcpRecords(dhcpRes.data);
    setHistory(histRes.data);
    setDevices(devRes.data);
  }, [activeSubnetId, search, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const createSubnet = async (e) => {
    e.preventDefault();
    setFormError('');
    try {
      await api.post('/ipam/subnets', {
        ...subnetForm,
        vlan_number: subnetForm.vlan_number ? Number(subnetForm.vlan_number) : null,
      });
      setShowSubnetModal(false);
      setSubnetForm({ name: '', cidr: '', gateway: '', vlan_number: '', is_dhcp_managed: false });
      load();
    } catch (err) {
      setFormError(err.response?.data?.detail || 'Failed to create subnet');
    }
  };

  const suggestNextIp = async (subnetId) => {
    if (!subnetId) return;
    const res = await api.get(`/ipam/subnets/${subnetId}/available?limit=1`);
    if (res.data.available_ips?.length > 0) {
      setIpForm((f) => ({ ...f, subnet_id: subnetId, ip_address: res.data.available_ips[0] }));
    }
  };

  const allocateIp = async (e) => {
    e.preventDefault();
    setFormError('');
    try {
      await api.post('/ipam/ips', {
        ...ipForm,
        device_id: ipForm.device_id || null,
      });
      setShowIpModal(false);
      setIpForm({ subnet_id: '', ip_address: '', status: 'assigned', device_id: '', hostname: '', mac_address: '' });
      load();
    } catch (err) {
      setFormError(err.response?.data?.detail || 'Failed to record IP address');
    }
  };

  const createDhcp = async (e) => {
    e.preventDefault();
    await api.post('/ipam/dhcp', {
      ...dhcpForm,
      lease_duration_seconds: Number(dhcpForm.lease_duration_seconds),
    });
    setShowDhcpModal(false);
    load();
  };

  const handleExportCsv = async () => {
    const res = await api.get('/ipam/export', { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'netinfrax-ipam-report.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  const hasDuplicates =
    duplicates.duplicate_ipam_ips.length > 0 || duplicates.device_management_ip_conflicts.length > 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">IP Address Management (IPAM)</h1>
          <p className="text-xs text-muted-foreground">
            Manage IPv4/IPv6 subnets, reserved/assigned/available/observed IPs, DHCP scopes, and duplicates.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={handleExportCsv}>
            <Download className="h-4 w-4" />
            Export CSV
          </Button>
          {canWrite && (
            <>
              <Button variant="outline" onClick={() => { setFormError(''); setShowSubnetModal(true); }}>
                <Plus className="h-4 w-4" />
                Add Subnet
              </Button>
              <Button
                disabled={subnets.length === 0}
                onClick={() => {
                  const firstId = activeSubnetId || subnets[0]?.id || '';
                  setIpForm((f) => ({ ...f, subnet_id: firstId }));
                  setFormError('');
                  setShowIpModal(true);
                }}
              >
                <Plus className="h-4 w-4" />
                Allocate / Reserve IP
              </Button>
            </>
          )}
        </div>
      </div>

      {hasDuplicates && (
        <div className="flex items-center gap-3 rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-300">
          <AlertTriangle className="h-5 w-5 shrink-0 text-red-400" />
          <div>
            <strong>Possible Duplicate IP Addresses Detected:</strong>{' '}
            {duplicates.duplicate_ipam_ips.join(', ')}
            {duplicates.device_management_ip_conflicts.map((c) => ` (${c.ip_address} on ${c.devices.join(' & ')})`).join('')}
          </div>
        </div>
      )}

      {/* Subnets Grid */}
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {subnets.map((s) => (
          <Card
            key={s.id}
            className={`cursor-pointer transition ${activeSubnetId === s.id ? 'border-primary ring-1 ring-primary' : ''}`}
            onClick={() => setActiveSubnetId((prev) => (prev === s.id ? '' : s.id))}
          >
            <CardHeader className="pb-2 flex flex-row items-start justify-between">
              <div>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Globe className="h-4 w-4 text-primary" />
                  <span className="font-mono">{s.cidr}</span>
                </CardTitle>
                <p className="text-xs text-muted-foreground">{s.name} · IPv{s.ip_version}</p>
              </div>
              {s.duplicate_count > 0 && <Badge variant="destructive">Conflict</Badge>}
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
                <div className="h-full bg-primary" style={{ width: `${Math.min(s.utilization_percent, 100)}%` }} />
              </div>
              <div className="flex justify-between text-[11px] text-muted-foreground">
                <span>Assigned: {s.assigned_count} · Reserved: {s.reserved_count}</span>
                <span>{s.utilization_percent}% ({s.available_count} free)</span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Sub-navigation Tabs */}
      <div className="flex gap-2 border-b pb-2 text-xs">
        {[
          { key: 'ips', label: `IP Addresses (${ips.length})` },
          { key: 'dhcp', label: `DHCP Scopes (${dhcpRecords.length})` },
          { key: 'history', label: `Allocation History (${history.length})` },
        ].map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key)}
            className={`rounded-md px-3 py-1.5 font-medium ${
              tab === item.key ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'ips' && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input className="pl-9" placeholder="Search IP, hostname, MAC..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <Select className="w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="assigned">Assigned</option>
              <option value="reserved">Reserved</option>
              <option value="observed">Observed</option>
              <option value="available">Available</option>
            </Select>
          </div>

          <Card>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b bg-muted/40 text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3">IP Address</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Hostname / Device</th>
                    <th className="px-4 py-3">MAC Address</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {ips.map((ip) => (
                    <tr key={ip.id}>
                      <td className="px-4 py-3 font-mono font-semibold">
                        {ip.ip_address}
                        {ip.is_duplicate && <Badge variant="destructive" className="ml-2">Duplicate</Badge>}
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant="secondary">{ip.status}</Badge>
                      </td>
                      <td className="px-4 py-3">{ip.device_name || ip.hostname || '—'}</td>
                      <td className="px-4 py-3 font-mono">{ip.mac_address || '—'}</td>
                      <td className="px-4 py-3 text-right">
                        {canWrite && (
                          <button
                            type="button"
                            onClick={async () => {
                              await api.delete(`/ipam/ips/${ip.id}`);
                              load();
                            }}
                            className="rounded p-1 text-muted-foreground hover:text-red-400"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {tab === 'dhcp' && (
        <div className="space-y-3">
          {canWrite && subnets.length > 0 && (
            <Button
              size="sm"
              onClick={() => {
                setDhcpForm((f) => ({ ...f, subnet_id: subnets[0].id }));
                setShowDhcpModal(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Add DHCP Scope
            </Button>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            {dhcpRecords.map((rec) => (
              <Card key={rec.id}>
                <CardHeader><CardTitle className="text-sm">{rec.scope_name}</CardTitle></CardHeader>
                <CardContent className="text-xs text-muted-foreground space-y-1">
                  <p>Range: <span className="font-mono text-foreground">{rec.range_start} – {rec.range_end}</span></p>
                  <p>Lease Duration: {rec.lease_duration_seconds}s</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {tab === 'history' && (
        <Card>
          <CardContent className="pt-5 space-y-2 text-xs">
            {history.map((h) => (
              <div key={h.id} className="flex justify-between rounded border p-2.5">
                <span>
                  <strong className="font-mono">{h.ip_address}</strong> · {h.action} ({h.previous_status || 'new'} → {h.new_status})
                </span>
                <span className="text-muted-foreground">{h.actor_email} · {new Date(h.created_at).toLocaleString()}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Modal open={showSubnetModal} onClose={() => setShowSubnetModal(false)} title="Create IPv4 / IPv6 Subnet">
        <form onSubmit={createSubnet} className="space-y-3">
          {formError && <p className="text-xs text-red-400">{formError}</p>}
          <div>
            <Label>Subnet Name</Label>
            <Input required placeholder="Campus Lab 101" value={subnetForm.name} onChange={(e) => setSubnetForm({ ...subnetForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>CIDR (IPv4 or IPv6)</Label>
              <Input required placeholder="10.20.0.0/24 or 2001:db8::/64" value={subnetForm.cidr} onChange={(e) => setSubnetForm({ ...subnetForm, cidr: e.target.value })} />
            </div>
            <div>
              <Label>Gateway IP</Label>
              <Input placeholder="10.20.0.1" value={subnetForm.gateway} onChange={(e) => setSubnetForm({ ...subnetForm, gateway: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>VLAN ID (Optional)</Label>
            <Input type="number" min={1} max={4094} value={subnetForm.vlan_number} onChange={(e) => setSubnetForm({ ...subnetForm, vlan_number: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowSubnetModal(false)}>Cancel</Button>
            <Button type="submit">Create Subnet</Button>
          </div>
        </form>
      </Modal>

      <Modal open={showIpModal} onClose={() => setShowIpModal(false)} title="Assign or Reserve IP Address">
        <form onSubmit={allocateIp} className="space-y-3">
          {formError && <p className="text-xs text-red-400">{formError}</p>}
          <div>
            <Label>Subnet</Label>
            <Select value={ipForm.subnet_id} onChange={(e) => setIpForm({ ...ipForm, subnet_id: e.target.value })}>
              {subnets.map((s) => (
                <option key={s.id} value={s.id}>{s.cidr} — {s.name}</option>
              ))}
            </Select>
          </div>
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Label>IP Address</Label>
              <Input required value={ipForm.ip_address} onChange={(e) => setIpForm({ ...ipForm, ip_address: e.target.value })} />
            </div>
            <Button type="button" variant="outline" onClick={() => suggestNextIp(ipForm.subnet_id)}>
              Next Available
            </Button>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Status</Label>
              <Select value={ipForm.status} onChange={(e) => setIpForm({ ...ipForm, status: e.target.value })}>
                <option value="assigned">Assigned</option>
                <option value="reserved">Reserved</option>
                <option value="observed">Observed</option>
                <option value="available">Available</option>
              </Select>
            </div>
            <div>
              <Label>Device (Optional)</Label>
              <Select value={ipForm.device_id} onChange={(e) => setIpForm({ ...ipForm, device_id: e.target.value })}>
                <option value="">None</option>
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Hostname</Label>
              <Input value={ipForm.hostname} onChange={(e) => setIpForm({ ...ipForm, hostname: e.target.value })} />
            </div>
            <div>
              <Label>MAC Address</Label>
              <Input value={ipForm.mac_address} onChange={(e) => setIpForm({ ...ipForm, mac_address: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowIpModal(false)}>Cancel</Button>
            <Button type="submit">Save IP Record</Button>
          </div>
        </form>
      </Modal>

      <Modal open={showDhcpModal} onClose={() => setShowDhcpModal(false)} title="Add DHCP Scope">
        <form onSubmit={createDhcp} className="space-y-3">
          <div>
            <Label>Subnet</Label>
            <Select value={dhcpForm.subnet_id} onChange={(e) => setDhcpForm({ ...dhcpForm, subnet_id: e.target.value })}>
              {subnets.map((s) => (
                <option key={s.id} value={s.id}>{s.cidr} — {s.name}</option>
              ))}
            </Select>
          </div>
          <div>
            <Label>Scope Name</Label>
            <Input required value={dhcpForm.scope_name} onChange={(e) => setDhcpForm({ ...dhcpForm, scope_name: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Range Start</Label>
              <Input required value={dhcpForm.range_start} onChange={(e) => setDhcpForm({ ...dhcpForm, range_start: e.target.value })} />
            </div>
            <div>
              <Label>Range End</Label>
              <Input required value={dhcpForm.range_end} onChange={(e) => setDhcpForm({ ...dhcpForm, range_end: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowDhcpModal(false)}>Cancel</Button>
            <Button type="submit">Save Scope</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

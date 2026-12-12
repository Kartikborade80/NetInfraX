import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Cable,
  Download,
  FileText,
  Plus,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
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
  Textarea,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';
import { DEVICE_CATALOG, DEVICE_STATUS_STYLES, getDeviceMeta } from '@/utils/deviceCatalog';

export function DeviceInventoryPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const [devices, setDevices] = useState([]);
  const [branches, setBranches] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [showModal, setShowModal] = useState(false);

  const [form, setForm] = useState({
    name: '',
    hostname: '',
    device_type: 'router',
    manufacturer: '',
    model_number: '',
    serial_number: '',
    management_ip: '',
    mac_address: '',
    subnet_mask: '255.255.255.0',
    default_gateway: '',
    firmware_version: '',
    os_name: '',
    branch_id: '',
    status: 'unknown',
    initial_port_count: 8,
  });

  const load = useCallback(async () => {
    const [devRes, brRes] = await Promise.all([
      api.get('/devices', {
        params: {
          search: search || undefined,
          status_filter: statusFilter || undefined,
          device_type: typeFilter || undefined,
        },
      }),
      api.get('/hierarchy/branches'),
    ]);
    setDevices(devRes.data);
    setBranches(brRes.data);
  }, [search, statusFilter, typeFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const createDevice = async (e) => {
    e.preventDefault();
    await api.post('/devices', {
      ...form,
      branch_id: form.branch_id || null,
      initial_port_count: Number(form.initial_port_count) || 0,
    });
    setShowModal(false);
    setForm({
      name: '',
      hostname: '',
      device_type: 'router',
      manufacturer: '',
      model_number: '',
      serial_number: '',
      management_ip: '',
      mac_address: '',
      subnet_mask: '255.255.255.0',
      default_gateway: '',
      firmware_version: '',
      os_name: '',
      branch_id: '',
      status: 'unknown',
      initial_port_count: 8,
    });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Network Device Inventory</h1>
          <p className="text-xs text-muted-foreground">
            Centralized hardware registry across routers, switches, firewalls, servers, and endpoints.
          </p>
        </div>
        {canWrite && (
          <Button onClick={() => setShowModal(true)}>
            <Plus className="h-4 w-4" />
            Add Network Device
          </Button>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Search by name, hostname, IP, MAC, serial..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select className="w-44" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Device Types</option>
          {DEVICE_CATALOG.map((item) => (
            <option key={item.key} value={item.key}>
              {item.label}
            </option>
          ))}
        </Select>
        <Select className="w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          {Object.entries(DEVICE_STATUS_STYLES).map(([k, v]) => (
            <option key={k} value={k}>
              {v.label}
            </option>
          ))}
        </Select>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Device</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Management IP</th>
                <th className="px-4 py-3">Vendor / Model</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {devices.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                    No network devices found. Add a device or drop icons on the Diagram Designer.
                  </td>
                </tr>
              ) : (
                devices.map((dev) => {
                  const meta = getDeviceMeta(dev.device_type);
                  const st = DEVICE_STATUS_STYLES[dev.status] || DEVICE_STATUS_STYLES.unknown;
                  return (
                    <tr key={dev.id} className="hover:bg-accent/40">
                      <td className="px-4 py-3">
                        <Link to={`/devices/${dev.id}`} className="font-semibold text-primary hover:underline">
                          {dev.name}
                        </Link>
                        {dev.hostname && (
                          <p className="font-mono text-[11px] text-muted-foreground">{dev.hostname}</p>
                        )}
                      </td>
                      <td className="px-4 py-3">{meta.label}</td>
                      <td className="px-4 py-3 font-mono">{dev.management_ip || '—'}</td>
                      <td className="px-4 py-3">
                        {[dev.manufacturer, dev.model_number].filter(Boolean).join(' ') || '—'}
                      </td>
                      <td className="px-4 py-3">
                        <Badge className={st.badgeClass}>{st.label}</Badge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          <Link to={`/devices/${dev.id}`}>
                            <Button size="sm" variant="outline">
                              Inspect
                            </Button>
                          </Link>
                          {canWrite && (
                            <button
                              type="button"
                              onClick={async () => {
                                await api.delete(`/devices/${dev.id}`);
                                load();
                              }}
                              className="rounded p-1 text-muted-foreground hover:text-red-400"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={showModal} onClose={() => setShowModal(false)} title="Add Network Device" maxWidth="max-w-2xl">
        <form onSubmit={createDevice} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Device Name</Label>
              <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Hostname</Label>
              <Input value={form.hostname} onChange={(e) => setForm({ ...form, hostname: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Device Type</Label>
              <Select
                value={form.device_type}
                onChange={(e) => {
                  const meta = getDeviceMeta(e.target.value);
                  setForm({ ...form, device_type: e.target.value, initial_port_count: meta.defaultPorts });
                }}
              >
                {DEVICE_CATALOG.map((item) => (
                  <option key={item.key} value={item.key}>
                    {item.label}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Initial Ports</Label>
              <Input
                type="number"
                min={0}
                max={96}
                value={form.initial_port_count}
                onChange={(e) => setForm({ ...form, initial_port_count: e.target.value })}
              />
            </div>
            <div>
              <Label>Status</Label>
              <Select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="unknown">Unknown</option>
                <option value="online">Online</option>
                <option value="warning">Warning</option>
                <option value="offline">Offline</option>
                <option value="maintenance">Maintenance</option>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Manufacturer</Label>
              <Input placeholder="Cisco / Juniper / Fortinet" value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} />
            </div>
            <div>
              <Label>Model Number</Label>
              <Input value={form.model_number} onChange={(e) => setForm({ ...form, model_number: e.target.value })} />
            </div>
            <div>
              <Label>Serial Number</Label>
              <Input value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Management IP</Label>
              <Input placeholder="10.0.0.1" value={form.management_ip} onChange={(e) => setForm({ ...form, management_ip: e.target.value })} />
            </div>
            <div>
              <Label>MAC Address</Label>
              <Input placeholder="00:1A:2B:3C:4D:5E" value={form.mac_address} onChange={(e) => setForm({ ...form, mac_address: e.target.value })} />
            </div>
            <div>
              <Label>Branch</Label>
              <Select value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
                <option value="">Unassigned</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button type="submit">Create Device</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

const DEVICE_TABS = [
  'Overview',
  'Interfaces and Ports',
  'IP Configuration',
  'VLAN Configuration',
  'Routing Configuration',
  'Running Configuration',
  'Startup Configuration',
  'Connected Devices',
  'Live Monitoring',
  'SSH Terminal',
  'Configuration Backup',
  'Configuration History',
  'Documents',
  'Audit Logs',
];

export function DeviceDetailPage() {
  const { deviceId } = useParams();
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const canPropose = useAuthStore((s) => s.hasPermission('configs:propose'));
  const [detail, setDetail] = useState(null);
  const [activeTab, setActiveTab] = useState('Overview');
  const [portForm, setPortForm] = useState({ port_number: 1, port_name: '', speed_mbps: 1000, mode: 'access', vlan_id: '' });
  const [configText, setConfigText] = useState('');
  const [configType, setConfigType] = useState('running');
  const [docTitle, setDocTitle] = useState('');
  const [docFile, setDocFile] = useState(null);

  const load = useCallback(() => {
    api.get(`/devices/${deviceId}`).then((res) => setDetail(res.data));
  }, [deviceId]);

  useEffect(() => {
    load();
  }, [load]);

  if (!detail) return <p className="text-sm text-muted-foreground">Loading device configuration panel...</p>;

  const { device, interfaces, connections, documents, configs, audit_logs } = detail;
  const st = DEVICE_STATUS_STYLES[device.status] || DEVICE_STATUS_STYLES.unknown;

  const addPort = async (e) => {
    e.preventDefault();
    await api.post(`/devices/${device.id}/interfaces`, {
      ...portForm,
      port_number: Number(portForm.port_number),
      speed_mbps: Number(portForm.speed_mbps) || 1000,
      vlan_id: portForm.vlan_id ? Number(portForm.vlan_id) : null,
    });
    setPortForm({ port_number: interfaces.length + 1, port_name: '', speed_mbps: 1000, mode: 'access', vlan_id: '' });
    load();
  };

  const saveConfigSnapshot = async (e) => {
    e.preventDefault();
    await api.post(`/devices/${device.id}/configs`, {
      config_type: configType,
      content: configText,
      version_tag: `${configType}-${new Date().toISOString().slice(0, 16)}`,
    });
    setConfigText('');
    load();
  };

  const uploadDoc = async (e) => {
    e.preventDefault();
    if (!docFile) return;
    const formData = new FormData();
    formData.append('title', docTitle);
    formData.append('file', docFile);
    await api.post(`/devices/${device.id}/documents`, formData);
    setDocTitle('');
    setDocFile(null);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/devices">
            <Button size="sm" variant="outline">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold">{device.name}</h1>
              <Badge className={st.badgeClass}>{st.label}</Badge>
              {device.is_demo && <Badge variant="destructive">LAB / DEMO</Badge>}
            </div>
            <p className="text-xs text-muted-foreground">
              {device.hostname || 'No hostname'} · {device.management_ip || 'No IP'} ·{' '}
              {getDeviceMeta(device.device_type).label}
            </p>
          </div>
        </div>
      </div>

      {/* All 14 Section 6 Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b pb-2">
        {DEVICE_TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
              activeTab === tab
                ? 'bg-primary text-primary-foreground'
                : 'bg-card text-muted-foreground hover:bg-accent hover:text-foreground'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'Overview' && (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Hardware &amp; Identity</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-xs">
              <InfoRow label="Device Name" value={device.name} />
              <InfoRow label="Hostname" value={device.hostname} />
              <InfoRow label="Device Type" value={getDeviceMeta(device.device_type).label} />
              <InfoRow label="Manufacturer" value={device.manufacturer} />
              <InfoRow label="Model Number" value={device.model_number} />
              <InfoRow label="Serial Number" value={device.serial_number} />
              <InfoRow label="Operating System" value={device.os_name} />
              <InfoRow label="Firmware Version" value={device.firmware_version} />
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Network, Location &amp; Lifecycle</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-xs">
              <InfoRow label="Management IP" value={device.management_ip} />
              <InfoRow label="MAC Address" value={device.mac_address} />
              <InfoRow label="Subnet Mask" value={device.subnet_mask} />
              <InfoRow label="Default Gateway" value={device.default_gateway} />
              <InfoRow label="DNS Servers" value={(device.dns_servers || []).join(', ')} />
              <InfoRow label="Location" value={device.location_description} />
              <InfoRow label="Installation Date" value={device.installation_date} />
              <InfoRow label="Warranty Expiry" value={device.warranty_expiry} />
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'Interfaces and Ports' && (
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Port Status Grid ({interfaces.length} Ports)</CardTitle></CardHeader>
            <CardContent className="grid grid-cols-4 gap-2 sm:grid-cols-8 md:grid-cols-12">
              {interfaces.map((iface) => (
                <div
                  key={iface.id}
                  className={`rounded border p-2 text-center text-[10px] ${
                    iface.status === 'up'
                      ? 'border-emerald-500/50 bg-emerald-500/10 text-emerald-400'
                      : iface.status === 'down'
                      ? 'border-red-500/50 bg-red-500/10 text-red-400'
                      : 'border-border bg-muted/40 text-muted-foreground'
                  }`}
                >
                  <p className="font-mono font-bold">#{iface.port_number}</p>
                  <p className="truncate">{iface.port_name}</p>
                </div>
              ))}
            </CardContent>
          </Card>

          {canWrite && (
            <Card>
              <CardHeader><CardTitle>Add Interface / Port</CardTitle></CardHeader>
              <CardContent>
                <form onSubmit={addPort} className="grid gap-3 sm:grid-cols-5">
                  <Input
                    type="number"
                    placeholder="Port #"
                    required
                    value={portForm.port_number}
                    onChange={(e) => setPortForm({ ...portForm, port_number: e.target.value })}
                  />
                  <Input
                    placeholder="GigabitEthernet1/0/1"
                    required
                    value={portForm.port_name}
                    onChange={(e) => setPortForm({ ...portForm, port_name: e.target.value })}
                  />
                  <Select value={portForm.mode} onChange={(e) => setPortForm({ ...portForm, mode: e.target.value })}>
                    <option value="access">Access</option>
                    <option value="trunk">Trunk</option>
                    <option value="routed">Routed</option>
                  </Select>
                  <Input
                    type="number"
                    placeholder="VLAN ID"
                    value={portForm.vlan_id}
                    onChange={(e) => setPortForm({ ...portForm, vlan_id: e.target.value })}
                  />
                  <Button type="submit">Add Port</Button>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {activeTab === 'IP Configuration' && (
        <Card>
          <CardHeader><CardTitle>IP &amp; DNS Configuration</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            <InfoRow label="Management IP" value={device.management_ip} />
            <InfoRow label="Subnet Mask" value={device.subnet_mask} />
            <InfoRow label="Default Gateway" value={device.default_gateway} />
            <InfoRow label="DNS Configuration" value={(device.dns_servers || []).join(', ')} />
          </CardContent>
        </Card>
      )}

      {activeTab === 'VLAN Configuration' && (
        <Card>
          <CardHeader><CardTitle>Port VLAN Assignments</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {interfaces.filter((i) => i.vlan_id).length === 0 ? (
              <p className="text-muted-foreground">No VLAN IDs assigned to ports yet. Full VLAN orchestration activates in Phase 3.</p>
            ) : (
              interfaces
                .filter((i) => i.vlan_id)
                .map((i) => (
                  <div key={i.id} className="flex justify-between rounded border p-2">
                    <span className="font-mono">{i.port_name}</span>
                    <span>VLAN {i.vlan_id} ({i.mode})</span>
                  </div>
                ))
            )}
          </CardContent>
        </Card>
      )}

      {(activeTab === 'Running Configuration' || activeTab === 'Startup Configuration' || activeTab === 'Configuration History' || activeTab === 'Configuration Backup') && (
        <div className="space-y-4">
          {canPropose && (
            <Card>
              <CardHeader><CardTitle>Store Encrypted Configuration Snapshot</CardTitle></CardHeader>
              <CardContent>
                <form onSubmit={saveConfigSnapshot} className="space-y-3">
                  <Select value={configType} onChange={(e) => setConfigType(e.target.value)}>
                    <option value="running">Running Configuration</option>
                    <option value="startup">Startup Configuration</option>
                  </Select>
                  <Textarea
                    required
                    rows={5}
                    className="font-mono text-xs"
                    placeholder="Paste device running/startup configuration..."
                    value={configText}
                    onChange={(e) => setConfigText(e.target.value)}
                  />
                  <Button type="submit">Encrypt &amp; Save Snapshot</Button>
                </form>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Stored Encrypted Configuration Snapshots ({configs.length})</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {configs.length === 0 ? (
                <p className="text-xs text-muted-foreground">No encrypted configurations stored yet.</p>
              ) : (
                configs.map((cfg) => (
                  <div key={cfg.id} className="rounded-lg border p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold uppercase">{cfg.config_type} · {cfg.version_tag}</span>
                      <span className="font-mono text-[10px] text-muted-foreground">
                        SHA256: {cfg.checksum.slice(0, 14)}...
                      </span>
                    </div>
                    <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-950/60 p-2.5 font-mono text-[11px]">
                      {cfg.content}
                    </pre>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'Connected Devices' && (
        <Card>
          <CardHeader><CardTitle>Physical &amp; Logical Connections ({connections.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {connections.length === 0 ? (
              <p className="text-muted-foreground">No connections recorded yet.</p>
            ) : (
              connections.map((c) => (
                <div key={c.id} className="flex items-center justify-between rounded-lg border p-3">
                  <div>
                    <p className="font-semibold">{c.path_display}</p>
                    <p className="text-muted-foreground">
                      {c.connection_type} · {c.cable_type || 'Standard'} · {c.speed_mbps || '-'} Mbps
                    </p>
                  </div>
                  <Badge variant={c.verified ? 'default' : 'destructive'}>
                    {c.verified ? 'Verified' : 'Needs Review'}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {activeTab === 'Documents' && (
        <div className="space-y-4">
          {canWrite && (
            <Card>
              <CardHeader><CardTitle>Upload Device Document</CardTitle></CardHeader>
              <CardContent>
                <form onSubmit={uploadDoc} className="flex flex-wrap items-end gap-3">
                  <div className="flex-1 min-w-[200px]">
                    <Label>Document Title</Label>
                    <Input required value={docTitle} onChange={(e) => setDocTitle(e.target.value)} />
                  </div>
                  <div>
                    <Label>File</Label>
                    <Input type="file" required onChange={(e) => setDocFile(e.target.files?.[0] || null)} />
                  </div>
                  <Button type="submit">
                    <Upload className="h-4 w-4" />
                    Upload
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>Device Documents ({documents.length})</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-xs">
              {documents.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded border p-2.5">
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-primary" />
                    <span>{d.title} ({d.file_name})</span>
                  </div>
                  <a
                    href={`${api.defaults.baseURL}/devices/${device.id}/documents/${d.id}/download`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </a>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === 'Audit Logs' && (
        <Card>
          <CardHeader><CardTitle>Device Audit Logs</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {audit_logs.map((log) => (
              <div key={log.id} className="flex justify-between rounded border p-2">
                <span><strong>{log.action}</strong> — {log.summary}</span>
                <span className="text-muted-foreground">{log.actor_email} · {new Date(log.created_at).toLocaleString()}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {(activeTab === 'Routing Configuration' || activeTab === 'Live Monitoring' || activeTab === 'SSH Terminal') && (
        <Card>
          <CardHeader><CardTitle>{activeTab}</CardTitle></CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {activeTab === 'Routing Configuration' && (
              <p>Default gateway configured: <span className="font-mono text-foreground">{device.default_gateway || 'None'}</span>. Live BGP/OSPF/static route discovery connects via the Local Network Collector in Phase 4.</p>
            )}
            {activeTab === 'Live Monitoring' && (
              <div className="space-y-3">
                <p>Current recorded status: <strong className="text-foreground">{st.label}</strong> (Uptime: {device.uptime_seconds}s). Inspect daily, weekly, and monthly CPU, memory, latency, and bandwidth telemetry in Live Monitoring.</p>
                <Link to="/monitoring">
                  <Button size="sm">Open Live Monitoring</Button>
                </Link>
              </div>
            )}
            {activeTab === 'SSH Terminal' && (
              <div className="space-y-3">
                <p>Browser SSH terminal sessions route exclusively through your organization&apos;s authorized Local Network Collector Agent. Device credentials remain encrypted on the backend.</p>
                <Link to="/ssh-terminal">
                  <Button size="sm">Open Browser SSH Terminal</Button>
                </Link>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function InfoRow({ label, value }) {
  return (
    <div className="flex justify-between border-b border-border/50 pb-1.5">
      <span className="text-muted-foreground">{label}</span>
      <span className="font-medium">{value || '—'}</span>
    </div>
  );
}

export function PortsAndCablesPage() {
  const [connections, setConnections] = useState([]);
  const [devices, setDevices] = useState([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [devicePorts, setDevicePorts] = useState([]);
  const [selectedConnectionId, setSelectedConnectionId] = useState(null);

  useEffect(() => {
    Promise.all([api.get('/connections'), api.get('/devices')]).then(([cRes, dRes]) => {
      setConnections(cRes.data);
      setDevices(dRes.data);
      if (dRes.data.length > 0) {
        setSelectedDeviceId(dRes.data[0].id);
      }
    });
  }, []);

  useEffect(() => {
    if (!selectedDeviceId) {
      setDevicePorts([]);
      return;
    }
    api.get(`/devices/${selectedDeviceId}/interfaces`).then((res) => setDevicePorts(res.data));
  }, [selectedDeviceId]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Port and Cable Management</h1>
          <p className="text-xs text-muted-foreground">
            Inspect per-device port panels and end-to-end physical and logical cable paths.
          </p>
        </div>
        {devices.length > 0 && (
          <Select
            className="w-64"
            value={selectedDeviceId}
            onChange={(e) => setSelectedDeviceId(e.target.value)}
          >
            {devices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.device_type})
              </option>
            ))}
          </Select>
        )}
      </div>

      {selectedDeviceId && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Device Port Matrix ({devicePorts.length} Ports)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {devicePorts.length === 0 ? (
              <p className="text-xs text-muted-foreground">No ports defined on this device.</p>
            ) : (
              <div className="grid grid-cols-3 gap-2 sm:grid-cols-6 md:grid-cols-8 lg:grid-cols-12">
                {devicePorts.map((iface) => (
                  <div
                    key={iface.id}
                    className={`rounded border p-2 text-center text-[10px] ${
                      iface.status === 'up'
                        ? 'border-emerald-500/50 bg-emerald-500/10 text-emerald-400'
                        : iface.status === 'down'
                        ? 'border-red-500/50 bg-red-500/10 text-red-400'
                        : 'border-border bg-muted/40 text-muted-foreground'
                    }`}
                  >
                    <p className="font-mono font-bold">#{iface.port_number}</p>
                    <p className="truncate">{iface.port_name}</p>
                    <p className="text-[9px]">
                      {iface.vlan_id ? `V${iface.vlan_id}` : iface.mode}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Cable className="h-4 w-4 text-primary" />
            Complete Connection Matrix ({connections.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs">
          {connections.length === 0 ? (
            <p className="text-muted-foreground">
              No device port links mapped yet. Connect devices in the Diagram Designer to trace full port paths.
            </p>
          ) : (
            connections.map((c) => (
              <div
                key={c.id}
                onClick={() => setSelectedConnectionId(c.id === selectedConnectionId ? null : c.id)}
                className={`flex cursor-pointer flex-wrap items-center justify-between gap-2 rounded-lg border p-3 transition ${
                  selectedConnectionId === c.id ? 'border-primary bg-primary/10' : 'hover:bg-accent/40'
                }`}
              >
                <div>
                  <p className="font-semibold text-foreground">{c.path_display}</p>
                  <p className="text-muted-foreground">
                    Medium: {c.connection_type} · Cable: {c.cable_type || 'Standard'} ({c.cable_id || 'Unlabeled'}) · Speed: {c.speed_mbps || '-'} Mbps
                  </p>
                </div>
                <Badge variant={c.verified ? 'default' : 'destructive'}>
                  {c.verified ? 'Verified' : 'Needs Verification'}
                </Badge>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}

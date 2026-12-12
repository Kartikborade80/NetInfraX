import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { QRCodeSVG } from 'qrcode.react';
import { Archive, ExternalLink, Plus, QrCode, Search, Trash2, Wrench } from 'lucide-react';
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

export function AssetsPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const navigate = useNavigate();
  const [assets, setAssets] = useState([]);
  const [devices, setDevices] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [search, setSearch] = useState('');
  const [scanInput, setScanInput] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [qrAsset, setQrAsset] = useState(null);
  const [historyAsset, setHistoryAsset] = useState(null);
  const [histForm, setHistForm] = useState({ record_type: 'maintenance', summary: '', cost: '' });

  const [form, setForm] = useState({
    asset_tag: '',
    device_id: '',
    device_name: '',
    device_type: 'switch',
    manufacturer: '',
    model_number: '',
    serial_number: '',
    purchase_date: '',
    purchase_cost: '',
    supplier_name: '',
    warranty_expiry_date: '',
    installation_location: '',
    assigned_department_id: '',
    lifecycle_status: 'deployed',
  });

  const load = useCallback(async () => {
    const [aRes, dRes, deptRes] = await Promise.all([
      api.get('/assets', { params: { search: search || undefined } }),
      api.get('/devices'),
      api.get('/hierarchy/departments'),
    ]);
    setAssets(aRes.data);
    setDevices(dRes.data);
    setDepartments(deptRes.data);
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  const createAsset = async (e) => {
    e.preventDefault();
    await api.post('/assets', {
      ...form,
      device_id: form.device_id || null,
      assigned_department_id: form.assigned_department_id || null,
      purchase_date: form.purchase_date || null,
      warranty_expiry_date: form.warranty_expiry_date || null,
      purchase_cost: form.purchase_cost ? Number(form.purchase_cost) : null,
    });
    setShowCreate(false);
    setForm({
      asset_tag: '',
      device_id: '',
      device_name: '',
      device_type: 'switch',
      manufacturer: '',
      model_number: '',
      serial_number: '',
      purchase_date: '',
      purchase_cost: '',
      supplier_name: '',
      warranty_expiry_date: '',
      installation_location: '',
      assigned_department_id: '',
      lifecycle_status: 'deployed',
    });
    load();
  };

  const addHistory = async (e) => {
    e.preventDefault();
    if (!historyAsset) return;
    await api.post(`/assets/${historyAsset.id}/history`, {
      ...histForm,
      cost: histForm.cost ? Number(histForm.cost) : null,
    });
    setHistForm({ record_type: 'maintenance', summary: '', cost: '' });
    await load();
    const updated = await api.get(`/assets/${historyAsset.id}`);
    setHistoryAsset(updated.data);
  };

  const handleScanLookup = (e) => {
    e.preventDefault();
    if (!scanInput.trim()) return;
    const token = scanInput.trim().split('/').pop();
    navigate(`/assets/scan/${token}`);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Network Asset Management</h1>
          <p className="text-xs text-muted-foreground">
            Track hardware lifecycle, warranties, maintenance history, and unique scannable QR tags.
          </p>
        </div>
        {canWrite && (
          <Button onClick={() => setShowCreate(true)}>
            <Plus className="h-4 w-4" />
            Register Asset
          </Button>
        )}
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Search by asset tag, device, serial, QR token..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <form onSubmit={handleScanLookup} className="flex gap-2">
          <Input
            className="w-56"
            placeholder="Scan / enter QR token (NXA-...)"
            value={scanInput}
            onChange={(e) => setScanInput(e.target.value)}
          />
          <Button type="submit" variant="outline">
            <QrCode className="h-4 w-4" />
            Lookup QR
          </Button>
        </form>
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Asset Tag</th>
                <th className="px-4 py-3">Device / Hardware</th>
                <th className="px-4 py-3">Serial / Model</th>
                <th className="px-4 py-3">Warranty Expiry</th>
                <th className="px-4 py-3">Lifecycle</th>
                <th className="px-4 py-3 text-right">QR &amp; History</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {assets.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                    No hardware assets registered yet.
                  </td>
                </tr>
              ) : (
                assets.map((asset) => (
                  <tr key={asset.id} className="hover:bg-accent/40">
                    <td className="px-4 py-3 font-mono font-semibold">{asset.asset_tag}</td>
                    <td className="px-4 py-3">
                      <p className="font-medium">{asset.device_name}</p>
                      <p className="text-[11px] text-muted-foreground">{asset.installation_location || asset.device_type}</p>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px]">
                      {asset.serial_number || '—'} · {asset.model_number || ''}
                    </td>
                    <td className="px-4 py-3">{asset.warranty_expiry_date || '—'}</td>
                    <td className="px-4 py-3">
                      <Badge variant="secondary">{asset.lifecycle_status.replace('_', ' ')}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button size="sm" variant="outline" onClick={() => setQrAsset(asset)}>
                          <QrCode className="h-3.5 w-3.5" />
                          QR
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => setHistoryAsset(asset)}>
                          <Wrench className="h-3.5 w-3.5" />
                          History ({asset.history_records.length})
                        </Button>
                        {asset.device_id && (
                          <Link to={`/devices/${asset.device_id}`}>
                            <Button size="sm" variant="outline">
                              <ExternalLink className="h-3.5 w-3.5" />
                            </Button>
                          </Link>
                        )}
                        {canWrite && (
                          <button
                            type="button"
                            onClick={async () => {
                              await api.delete(`/assets/${asset.id}`);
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
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Register Hardware Asset" maxWidth="max-w-2xl">
        <form onSubmit={createAsset} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Asset Identification Tag</Label>
              <Input required placeholder="AST-2026-001" value={form.asset_tag} onChange={(e) => setForm({ ...form, asset_tag: e.target.value })} />
            </div>
            <div>
              <Label>Link Inventory Device (Optional)</Label>
              <Select
                value={form.device_id}
                onChange={(e) => {
                  const d = devices.find((x) => x.id === e.target.value);
                  setForm({
                    ...form,
                    device_id: e.target.value,
                    device_name: d ? d.name : form.device_name,
                    device_type: d ? d.device_type : form.device_type,
                    manufacturer: d?.manufacturer || form.manufacturer,
                    model_number: d?.model_number || form.model_number,
                    serial_number: d?.serial_number || form.serial_number,
                  });
                }}
              >
                <option value="">Unlinked hardware</option>
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Device Name</Label>
              <Input required value={form.device_name} onChange={(e) => setForm({ ...form, device_name: e.target.value })} />
            </div>
            <div>
              <Label>Manufacturer</Label>
              <Input value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} />
            </div>
            <div>
              <Label>Serial Number</Label>
              <Input value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Purchase Date</Label>
              <Input type="date" value={form.purchase_date} onChange={(e) => setForm({ ...form, purchase_date: e.target.value })} />
            </div>
            <div>
              <Label>Purchase Cost ($)</Label>
              <Input type="number" step="0.01" value={form.purchase_cost} onChange={(e) => setForm({ ...form, purchase_cost: e.target.value })} />
            </div>
            <div>
              <Label>Warranty Expiry</Label>
              <Input type="date" value={form.warranty_expiry_date} onChange={(e) => setForm({ ...form, warranty_expiry_date: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <Label>Supplier</Label>
              <Input value={form.supplier_name} onChange={(e) => setForm({ ...form, supplier_name: e.target.value })} />
            </div>
            <div>
              <Label>Department</Label>
              <Select value={form.assigned_department_id} onChange={(e) => setForm({ ...form, assigned_department_id: e.target.value })}>
                <option value="">Unassigned</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Lifecycle Status</Label>
              <Select value={form.lifecycle_status} onChange={(e) => setForm({ ...form, lifecycle_status: e.target.value })}>
                <option value="ordered">Ordered</option>
                <option value="in_stock">In Stock</option>
                <option value="deployed">Deployed</option>
                <option value="maintenance">Maintenance</option>
                <option value="retired">Retired</option>
                <option value="disposed">Disposed</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Save Asset</Button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(qrAsset)} onClose={() => setQrAsset(null)} title="Asset QR Tag">
        {qrAsset && (
          <div className="flex flex-col items-center space-y-3 text-center text-xs">
            <div className="rounded-xl bg-white p-4">
              <QRCodeSVG
                value={`${window.location.origin}/assets/scan/${qrAsset.qr_token}`}
                size={180}
              />
            </div>
            <p className="font-mono font-bold text-sm">{qrAsset.asset_tag} · {qrAsset.qr_token}</p>
            <p className="text-muted-foreground">{qrAsset.device_name}</p>
            <Link to={`/assets/scan/${qrAsset.qr_token}`}>
              <Button size="sm">Open Scanned Asset View</Button>
            </Link>
          </div>
        )}
      </Modal>

      <Modal open={Boolean(historyAsset)} onClose={() => setHistoryAsset(null)} title={`Asset History — ${historyAsset?.asset_tag || ''}`} maxWidth="max-w-xl">
        {historyAsset && (
          <div className="space-y-4 text-xs">
            {canWrite && (
              <form onSubmit={addHistory} className="grid grid-cols-3 gap-2 border-b pb-3">
                <Select value={histForm.record_type} onChange={(e) => setHistForm({ ...histForm, record_type: e.target.value })}>
                  <option value="maintenance">Maintenance</option>
                  <option value="replacement">Replacement</option>
                </Select>
                <Input required placeholder="Summary of work..." value={histForm.summary} onChange={(e) => setHistForm({ ...histForm, summary: e.target.value })} />
                <Button type="submit">Log Event</Button>
              </form>
            )}
            <div className="space-y-2">
              {historyAsset.history_records.length === 0 ? (
                <p className="text-muted-foreground">No maintenance or replacement history recorded yet.</p>
              ) : (
                historyAsset.history_records.map((rec) => (
                  <div key={rec.id} className="rounded border p-2.5">
                    <div className="flex justify-between">
                      <Badge variant="secondary">{rec.record_type}</Badge>
                      <span className="text-muted-foreground">{rec.event_date}</span>
                    </div>
                    <p className="mt-1 font-medium">{rec.summary}</p>
                    <p className="text-muted-foreground">By {rec.performed_by || 'Engineer'}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

export function AssetQrScanPage() {
  const { qrToken } = useParams();
  const [payload, setPayload] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .get(`/assets/scan/${qrToken}`)
      .then((res) => setPayload(res.data))
      .catch((err) => setError(err.response?.data?.detail || 'Asset QR lookup failed'));
  }, [qrToken]);

  if (error) return <p className="text-sm text-red-400">{error}</p>;
  if (!payload) return <p className="text-sm text-muted-foreground">Resolving asset QR token...</p>;

  const { asset, device } = payload;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Archive className="h-6 w-6 text-primary" />
            {asset.device_name} ({asset.asset_tag})
          </h1>
          <p className="text-xs text-muted-foreground">QR Token: {asset.qr_token}</p>
        </div>
        {device && (
          <Link to={`/devices/${device.id}`}>
            <Button>
              <ExternalLink className="h-4 w-4" />
              Open Live Device Panel
            </Button>
          </Link>
        )}
      </div>

      <Card>
        <CardHeader><CardTitle>Hardware &amp; Warranty Details</CardTitle></CardHeader>
        <CardContent className="grid gap-2 text-xs sm:grid-cols-2">
          <p><strong>Manufacturer:</strong> {asset.manufacturer || '—'}</p>
          <p><strong>Model:</strong> {asset.model_number || '—'}</p>
          <p><strong>Serial Number:</strong> {asset.serial_number || '—'}</p>
          <p><strong>Lifecycle:</strong> {asset.lifecycle_status}</p>
          <p><strong>Warranty Expiry:</strong> {asset.warranty_expiry_date || '—'}</p>
          <p><strong>Supplier:</strong> {asset.supplier_name || '—'}</p>
        </CardContent>
      </Card>
    </div>
  );
}

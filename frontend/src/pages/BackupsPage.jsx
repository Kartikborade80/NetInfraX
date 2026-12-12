import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Archive, Download, GitCompare, Plus, RotateCcw } from 'lucide-react';
import { api } from '@/api/client';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Label,
  Modal,
  Select,
  Textarea,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

export function BackupsPage() {
  const canPropose = useAuthStore((s) => s.hasPermission('configs:propose'));
  const navigate = useNavigate();

  const [backups, setBackups] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [devices, setDevices] = useState([]);
  const [leftId, setLeftId] = useState('');
  const [rightId, setRightId] = useState('');
  const [diffOutput, setDiffOutput] = useState(null);

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ device_id: '', config_type: 'running', content: '', notes: '' });

  const load = useCallback(async () => {
    const [bRes, sRes, dRes] = await Promise.all([
      api.get('/backups'),
      api.get('/backups/schedules'),
      api.get('/devices'),
    ]);
    setBackups(bRes.data);
    setSchedules(sRes.data);
    setDevices(dRes.data);
    if (dRes.data.length > 0 && !form.device_id) {
      setForm((f) => ({ ...f, device_id: dRes.data[0].id }));
    }
    if (bRes.data.length >= 2 && !leftId) {
      setLeftId(bRes.data[1].id);
      setRightId(bRes.data[0].id);
    }
  }, [form.device_id, leftId]);

  useEffect(() => {
    load();
  }, [load]);

  const createBackup = async (e) => {
    e.preventDefault();
    await api.post('/backups', form);
    setShowCreate(false);
    setForm((f) => ({ ...f, content: '', notes: '' }));
    load();
  };

  const compareSnapshots = async () => {
    if (!leftId || !rightId) return;
    const res = await api.get('/backups/compare', { params: { left_id: leftId, right_id: rightId } });
    setDiffOutput(res.data);
  };

  const downloadBackup = async (backup) => {
    const res = await api.get(`/backups/${backup.id}/download`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${backup.device_name || 'device'}-${backup.config_type}-v${backup.version_number}.cfg`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const proposeRestore = async (backup) => {
    await api.post('/changes', {
      device_id: backup.device_id,
      request_type: 'restore',
      config_type: backup.config_type,
      title: `Restore ${backup.device_name} ${backup.config_type} v${backup.version_number}`,
      target_backup_id: backup.id,
      change_reason: 'Requested configuration restore from encrypted backup',
    });
    navigate('/change-management');
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Configuration Backup &amp; Recovery</h1>
          <p className="text-xs text-muted-foreground">
            Encrypted running/startup backups stored in S3/MinIO with change detection, diffs, and approval-gated recovery.
          </p>
        </div>
        {canPropose && (
          <Button onClick={() => setShowCreate(true)} disabled={devices.length === 0}>
            <Plus className="h-4 w-4" />
            Create Encrypted Backup
          </Button>
        )}
      </div>

      {/* Diff Comparator */}
      {backups.length >= 2 && (
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2 text-sm"><GitCompare className="h-4 w-4 text-primary" /> Compare Backup Versions</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex flex-wrap gap-2">
              <Select className="w-60" value={leftId} onChange={(e) => setLeftId(e.target.value)}>
                {backups.map((b) => <option key={b.id} value={b.id}>{b.device_name} · {b.config_type} v{b.version_number}</option>)}
              </Select>
              <Select className="w-60" value={rightId} onChange={(e) => setRightId(e.target.value)}>
                {backups.map((b) => <option key={b.id} value={b.id}>{b.device_name} · {b.config_type} v{b.version_number}</option>)}
              </Select>
              <Button size="sm" onClick={compareSnapshots}>Compare Diff</Button>
            </div>
            {diffOutput && (
              <pre className="max-h-56 overflow-auto rounded-lg border bg-slate-950 p-3 font-mono text-[11px] text-emerald-300">
                {diffOutput.diff}
              </pre>
            )}
          </CardContent>
        </Card>
      )}

      {/* Backups Table */}
      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Device</th>
                <th className="px-4 py-3">Type / Version</th>
                <th className="px-4 py-3">Method</th>
                <th className="px-4 py-3">Change Detected</th>
                <th className="px-4 py-3">Checksum</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {backups.length === 0 ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">No encrypted backups stored yet.</td></tr>
              ) : (
                backups.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-3 font-medium">
                      <span className="inline-flex items-center gap-1.5">
                        <Archive className="h-3.5 w-3.5 text-primary" />
                        {b.device_name || b.device_id}
                      </span>
                    </td>
                    <td className="px-4 py-3 uppercase font-mono">{b.config_type} v{b.version_number}</td>
                    <td className="px-4 py-3">{b.backup_method}</td>
                    <td className="px-4 py-3">
                      {b.has_changes_from_previous ? <Badge variant="destructive">Changed</Badge> : <Badge variant="secondary">Baseline / Same</Badge>}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px]">{b.checksum_sha256.slice(0, 12)}...</td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex gap-2">
                        <Button size="sm" variant="outline" onClick={() => downloadBackup(b)}>
                          <Download className="h-3.5 w-3.5" />
                        </Button>
                        {canPropose && (
                          <Button size="sm" onClick={() => proposeRestore(b)}>
                            <RotateCcw className="h-3.5 w-3.5" />
                            Propose Restore
                          </Button>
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

      {schedules.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-sm">Configured Backup Schedules ({schedules.length})</CardTitle></CardHeader>
          <CardContent className="space-y-1 text-xs">
            {schedules.map((s) => (
              <div key={s.id} className="flex justify-between rounded border p-2">
                <span>{s.name} ({s.cadence})</span>
                <Badge>{s.is_enabled ? 'Enabled' : 'Paused'}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Encrypted Configuration Backup">
        <form onSubmit={createBackup} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Device</Label>
              <Select value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })}>
                {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
            </div>
            <div>
              <Label>Config Type</Label>
              <Select value={form.config_type} onChange={(e) => setForm({ ...form, config_type: e.target.value })}>
                <option value="running">Running Config</option>
                <option value="startup">Startup Config</option>
              </Select>
            </div>
          </div>
          <div>
            <Label>Configuration Payload (Encrypted via Fernet before S3 storage)</Label>
            <Textarea required rows={6} className="font-mono text-xs" value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Encrypt &amp; Backup</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

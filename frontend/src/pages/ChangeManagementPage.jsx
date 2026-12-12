import { useCallback, useEffect, useState } from 'react';
import { Check, GitBranch, Play, Plus, X } from 'lucide-react';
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

export function ChangeManagementPage() {
  const canPropose = useAuthStore((s) => s.hasPermission('configs:propose'));
  const canApprove = useAuthStore((s) => s.hasPermission('configs:approve'));

  const [changes, setChanges] = useState([]);
  const [devices, setDevices] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    device_id: '',
    config_type: 'running',
    title: '',
    change_reason: '',
    proposed_content: '',
  });

  const load = useCallback(async () => {
    const [cRes, dRes] = await Promise.all([api.get('/changes'), api.get('/devices')]);
    setChanges(cRes.data);
    setDevices(dRes.data);
    if (dRes.data.length > 0 && !form.device_id) {
      setForm((f) => ({ ...f, device_id: dRes.data[0].id }));
    }
  }, [form.device_id]);

  useEffect(() => {
    load();
  }, [load]);

  const submitRequest = async (e) => {
    e.preventDefault();
    await api.post('/changes', { ...form, request_type: 'edit' });
    setShowCreate(false);
    setForm((f) => ({ ...f, title: '', change_reason: '', proposed_content: '' }));
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Configuration Change Management</h1>
          <p className="text-xs text-muted-foreground">
            Review line-by-line configuration diffs, enforce Organization Admin approval gates, and apply verified updates.
          </p>
        </div>
        {canPropose && (
          <Button onClick={() => setShowCreate(true)} disabled={devices.length === 0}>
            <Plus className="h-4 w-4" />
            Propose Configuration Change
          </Button>
        )}
      </div>

      <div className="space-y-3">
        {changes.length === 0 ? (
          <Card><CardContent className="p-8 text-center text-xs text-muted-foreground">No configuration change requests submitted yet.</CardContent></Card>
        ) : (
          changes.map((chg) => (
            <Card key={chg.id}>
              <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-2 pb-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <GitBranch className="h-4 w-4 text-primary" />
                    {chg.title}
                  </CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {chg.device_name || chg.device_id} · {chg.request_type.toUpperCase()} ({chg.config_type})
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge
                    variant={
                      chg.status === 'applied'
                        ? 'default'
                        : chg.status === 'rejected'
                        ? 'destructive'
                        : 'secondary'
                    }
                  >
                    {chg.status.replace('_', ' ')}
                  </Badge>
                  {canApprove && chg.status === 'pending_approval' && (
                    <>
                      <Button
                        size="sm"
                        onClick={async () => {
                          await api.post(`/changes/${chg.id}/decide`, { decision: 'approved' });
                          load();
                        }}
                      >
                        <Check className="h-3.5 w-3.5" />
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={async () => {
                          await api.post(`/changes/${chg.id}/decide`, { decision: 'rejected' });
                          load();
                        }}
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </Button>
                    </>
                  )}
                  {canPropose && chg.status === 'approved' && (
                    <Button
                      size="sm"
                      onClick={async () => {
                        await api.post(`/changes/${chg.id}/apply`);
                        load();
                      }}
                    >
                      <Play className="h-3.5 w-3.5" />
                      Apply to Device
                    </Button>
                  )}
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {chg.change_reason && <p className="text-muted-foreground">Reason: {chg.change_reason}</p>}
                <pre className="max-h-48 overflow-auto rounded-lg border bg-slate-950 p-3 font-mono text-[11px] text-cyan-200">
                  {chg.diff_preview}
                </pre>
              </CardContent>
            </Card>
          ))
        )}
      </div>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Submit Configuration Change Request">
        <form onSubmit={submitRequest} className="space-y-3">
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
            <Label>Change Title</Label>
            <Input required placeholder="Enable NTP & Syslog ACL" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div>
            <Label>Reason</Label>
            <Input value={form.change_reason} onChange={(e) => setForm({ ...form, change_reason: e.target.value })} />
          </div>
          <div>
            <Label>Proposed Configuration</Label>
            <Textarea required rows={5} className="font-mono text-xs" value={form.proposed_content} onChange={(e) => setForm({ ...form, proposed_content: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Submit for Approval</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

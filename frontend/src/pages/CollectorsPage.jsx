import { useCallback, useEffect, useState } from 'react';
import { Cpu, FlaskConical, KeyRound, Plus, RefreshCw, Trash2 } from 'lucide-react';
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

export function CollectorsPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('org:write'));
  const org = useAuthStore((s) => s.user?.organization);
  const [collectors, setCollectors] = useState([]);
  const [branches, setBranches] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [createdTokenInfo, setCreatedTokenInfo] = useState(null);
  const [form, setForm] = useState({ name: '', branch_id: '' });

  const load = useCallback(async () => {
    const [cRes, bRes] = await Promise.all([api.get('/collectors'), api.get('/hierarchy/branches')]);
    setCollectors(cRes.data);
    setBranches(bRes.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const registerCollector = async (e) => {
    e.preventDefault();
    const res = await api.post('/collectors', {
      name: form.name,
      branch_id: form.branch_id || null,
    });
    setShowCreate(false);
    setForm({ name: '', branch_id: '' });
    setCreatedTokenInfo(res.data);
    load();
  };

  const rotateToken = async (collectorId) => {
    const res = await api.post(`/collectors/${collectorId}/rotate-token`);
    setCreatedTokenInfo(res.data);
    load();
  };

  const branchName = (id) => branches.find((b) => b.id === id)?.name || 'Organization-wide';

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Local Network Collector Management</h1>
          <p className="text-xs text-muted-foreground">
            Deploy encrypted outbound collectors inside private branches without exposing routers or switches to the internet.
          </p>
        </div>
        {canWrite && (
          <Button onClick={() => setShowCreate(true)}>
            <Plus className="h-4 w-4" />
            Register Collector
          </Button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {collectors.length === 0 ? (
          <Card className="md:col-span-2 lg:col-span-3">
            <CardContent className="p-8 text-center text-xs text-muted-foreground">
              No branch collectors registered yet. Register a collector to receive outbound credentials for `collector/agent/main.py`.
            </CardContent>
          </Card>
        ) : (
          collectors.map((c) => (
            <Card key={c.id}>
              <CardHeader className="flex flex-row items-start justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2 text-sm">
                    <Cpu className="h-4 w-4 text-primary" />
                    {c.name}
                  </CardTitle>
                  <p className="mt-1 font-mono text-[11px] text-muted-foreground">{c.agent_identifier}</p>
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge variant={c.status === 'online' ? 'default' : 'secondary'}>
                    {c.status}
                  </Badge>
                  {c.is_demo && (
                    <Badge variant="destructive">
                      <FlaskConical className="h-3 w-3" />
                      LAB
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <p className="text-muted-foreground">Branch: {branchName(c.branch_id)}</p>
                <p className="text-muted-foreground">
                  Host: {c.host_ip || 'Awaiting heartbeat'} {c.host_os ? `(${c.host_os})` : ''}
                </p>
                <p className="text-muted-foreground">
                  Offline Buffer Queue: <strong className="text-foreground">{c.queued_offline_events}</strong>
                </p>
                <p className="text-[11px] text-muted-foreground">
                  Last Heartbeat: {c.last_heartbeat_at ? new Date(c.last_heartbeat_at).toLocaleString() : 'Never'}
                </p>
                {canWrite && (
                  <div className="flex gap-2 pt-2">
                    <Button size="sm" variant="outline" onClick={() => rotateToken(c.id)}>
                      <RefreshCw className="h-3.5 w-3.5" />
                      Rotate Token
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={async () => {
                        await api.delete(`/collectors/${c.id}`);
                        load();
                      }}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          ))
        )}
      </div>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Register Local Collector Agent">
        <form onSubmit={registerCollector} className="space-y-3">
          <div>
            <Label>Collector Name</Label>
            <Input required placeholder="HQ Server Room Collector" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <Label>Assigned Branch (Optional)</Label>
            <Select value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
              <option value="">Organization-wide</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </Select>
          </div>
          <p className="text-[11px] text-muted-foreground">
            Workspace Mode: <strong className="uppercase">{org?.environment_mode || 'production'}</strong>
          </p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Generate Collector Credentials</Button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(createdTokenInfo)} onClose={() => setCreatedTokenInfo(null)} title="Collector Credentials (Shown Once)" maxWidth="max-w-xl">
        {createdTokenInfo && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center gap-2 text-amber-400">
              <KeyRound className="h-4 w-4" />
              Save this token now — it is hashed server-side and cannot be viewed again.
            </div>
            <pre className="overflow-x-auto rounded-lg border bg-slate-950 p-3 font-mono text-[11px] text-emerald-300">
{`NETINFRAX_BACKEND_URL=${api.defaults.baseURL}
NETINFRAX_COLLECTOR_ID=${createdTokenInfo.agent_identifier}
NETINFRAX_COLLECTOR_TOKEN=${createdTokenInfo.plaintext_token}
COLLECTOR_MODE=${createdTokenInfo.environment_mode}`}
            </pre>
            <div className="flex justify-end">
              <Button onClick={() => setCreatedTokenInfo(null)}>Done</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

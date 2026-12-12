import { useCallback, useEffect, useState } from 'react';
import { ArrowUpRight, MessageSquare, Plus, Ticket } from 'lucide-react';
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

export function IncidentsPage() {
  const canOperate = useAuthStore((s) => s.hasPermission('troubleshooting:run'));
  const [incidents, setIncidents] = useState([]);
  const [devices, setDevices] = useState([]);
  const [users, setUsers] = useState([]);
  const [selected, setSelected] = useState(null);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({ title: '', description: '', priority: 'high', device_id: '' });
  const [commentBody, setCommentBody] = useState('');

  const load = useCallback(async () => {
    const [iRes, dRes] = await Promise.all([api.get('/incidents'), api.get('/devices')]);
    setIncidents(iRes.data);
    setDevices(dRes.data);
    api.get('/users').then((uRes) => setUsers(uRes.data)).catch(() => {});
    setSelected((prev) => (prev ? iRes.data.find((x) => x.id === prev.id) || null : iRes.data[0] || null));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createIncident = async (e) => {
    e.preventDefault();
    await api.post('/incidents', { ...form, device_id: form.device_id || null });
    setShowCreate(false);
    setForm({ title: '', description: '', priority: 'high', device_id: '' });
    load();
  };

  const addComment = async (e) => {
    e.preventDefault();
    if (!selected || !commentBody.trim()) return;
    await api.post(`/incidents/${selected.id}/comments`, {
      comment_type: 'troubleshooting',
      body: commentBody,
    });
    setCommentBody('');
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Incident Management</h1>
          <p className="text-xs text-muted-foreground">
            Track network outages, assign engineers, log troubleshooting notes, escalate, and document resolutions.
          </p>
        </div>
        {canOperate && (
          <Button onClick={() => setShowCreate(true)}>
            <Plus className="h-4 w-4" />
            Create Incident
          </Button>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5 space-y-2.5">
          {incidents.length === 0 ? (
            <Card><CardContent className="p-8 text-center text-xs text-muted-foreground">No incidents opened yet.</CardContent></Card>
          ) : (
            incidents.map((inc) => (
              <Card
                key={inc.id}
                onClick={() => setSelected(inc)}
                className={`cursor-pointer ${selected?.id === inc.id ? 'border-primary ring-1 ring-primary' : ''}`}
              >
                <CardContent className="p-4 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-primary">{inc.ticket_number}</span>
                    <div className="flex gap-1.5">
                      <Badge variant={inc.priority === 'critical' ? 'destructive' : 'secondary'}>{inc.priority}</Badge>
                      <Badge variant="outline">{inc.status}</Badge>
                    </div>
                  </div>
                  <p className="font-semibold">{inc.title}</p>
                  <p className="text-[11px] text-muted-foreground">
                    {inc.device_name || 'General Network'} · Escalation L{inc.escalation_level}
                  </p>
                </CardContent>
              </Card>
            ))
          )}
        </div>

        <div className="lg:col-span-7">
          {!selected ? (
            <Card><CardContent className="p-8 text-center text-xs text-muted-foreground">Select an incident ticket to inspect details.</CardContent></Card>
          ) : (
            <Card>
              <CardHeader className="flex flex-wrap flex-row items-start justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Ticket className="h-4 w-4 text-primary" />
                    {selected.ticket_number} — {selected.title}
                  </CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">{selected.description}</p>
                </div>
                {canOperate && selected.status !== 'resolved' && selected.status !== 'closed' && (
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="destructive"
                      onClick={async () => {
                        await api.post(`/incidents/${selected.id}/escalate`);
                        load();
                      }}
                    >
                      <ArrowUpRight className="h-3.5 w-3.5" />
                      Escalate
                    </Button>
                    <Button
                      size="sm"
                      onClick={async () => {
                        await api.patch(`/incidents/${selected.id}`, { status: 'resolved' });
                        load();
                      }}
                    >
                      Mark Resolved
                    </Button>
                  </div>
                )}
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                {canOperate && (
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <Label>Status</Label>
                      <Select
                        value={selected.status}
                        onChange={async (e) => {
                          await api.patch(`/incidents/${selected.id}`, { status: e.target.value });
                          load();
                        }}
                      >
                        <option value="open">Open</option>
                        <option value="investigating">Investigating</option>
                        <option value="escalated">Escalated</option>
                        <option value="resolved">Resolved</option>
                        <option value="closed">Closed</option>
                      </Select>
                    </div>
                    <div>
                      <Label>Assigned Engineer</Label>
                      <Select
                        value={selected.assigned_engineer_id || ''}
                        onChange={async (e) => {
                          await api.patch(`/incidents/${selected.id}`, {
                            assigned_engineer_id: e.target.value || null,
                          });
                          load();
                        }}
                      >
                        <option value="">Unassigned</option>
                        {users.map((u) => (
                          <option key={u.id} value={u.id}>{u.full_name}</option>
                        ))}
                      </Select>
                    </div>
                  </div>
                )}

                <div className="border-t pt-3 space-y-2">
                  <p className="font-semibold flex items-center gap-1.5">
                    <MessageSquare className="h-3.5 w-3.5 text-primary" />
                    Troubleshooting Notes ({selected.comments.length})
                  </p>
                  <div className="max-h-56 space-y-2 overflow-y-auto">
                    {selected.comments.map((c) => (
                      <div key={c.id} className="rounded border bg-background/60 p-2.5">
                        <div className="flex justify-between text-[11px] text-muted-foreground">
                          <span>{c.author_email}</span>
                          <span>{new Date(c.created_at).toLocaleString()}</span>
                        </div>
                        <p className="mt-1">{c.body}</p>
                      </div>
                    ))}
                  </div>
                  {canOperate && (
                    <form onSubmit={addComment} className="flex gap-2 pt-1">
                      <Input
                        placeholder="Add troubleshooting update..."
                        value={commentBody}
                        onChange={(e) => setCommentBody(e.target.value)}
                      />
                      <Button type="submit" size="sm">Post Note</Button>
                    </form>
                  )}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create Incident Ticket">
        <form onSubmit={createIncident} className="space-y-3">
          <div>
            <Label>Title</Label>
            <Input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Priority</Label>
              <Select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </Select>
            </div>
            <div>
              <Label>Affected Device</Label>
              <Select value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })}>
                <option value="">General Infrastructure</option>
                {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
            </div>
          </div>
          <div>
            <Label>Description</Label>
            <Textarea required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button type="submit">Create Ticket</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

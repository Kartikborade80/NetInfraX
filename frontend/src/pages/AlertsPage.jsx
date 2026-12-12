import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Bell, CalendarClock, Plus, Ticket } from 'lucide-react';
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

export function AlertsPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('devices:write'));
  const canOperate = useAuthStore((s) => s.hasPermission('troubleshooting:run'));
  const navigate = useNavigate();

  const [alerts, setAlerts] = useState([]);
  const [rules, setRules] = useState([]);
  const [windows, setWindows] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [devices, setDevices] = useState([]);
  const [tab, setTab] = useState('alerts'); // alerts | rules | maintenance | notifications

  const [showRuleModal, setShowRuleModal] = useState(false);
  const [showMaintModal, setShowMaintModal] = useState(false);
  const [ruleForm, setRuleForm] = useState({
    name: '',
    alert_type: 'high_cpu',
    metric_name: 'cpu_percent',
    operator: 'gt',
    threshold: 85,
    severity: 'warning',
    auto_create_incident: false,
  });
  const [maintForm, setMaintForm] = useState({
    device_id: '',
    title: '',
    reason: '',
    duration_minutes: 60,
  });

  const load = useCallback(async () => {
    const [aRes, rRes, wRes, nRes, dRes] = await Promise.all([
      api.get('/alerts'),
      api.get('/alerts/rules'),
      api.get('/alerts/maintenance'),
      api.get('/notifications'),
      api.get('/devices'),
    ]);
    setAlerts(aRes.data);
    setRules(rRes.data);
    setWindows(wRes.data);
    setNotifications(nRes.data);
    setDevices(dRes.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createRule = async (e) => {
    e.preventDefault();
    await api.post('/alerts/rules', { ...ruleForm, threshold: Number(ruleForm.threshold) });
    setShowRuleModal(false);
    setRuleForm({ name: '', alert_type: 'high_cpu', metric_name: 'cpu_percent', operator: 'gt', threshold: 85, severity: 'warning', auto_create_incident: false });
    load();
  };

  const createMaintenance = async (e) => {
    e.preventDefault();
    const now = new Date();
    const ends = new Date(now.getTime() + Number(maintForm.duration_minutes) * 60000);
    await api.post('/alerts/maintenance', {
      device_id: maintForm.device_id || null,
      title: maintForm.title,
      reason: maintForm.reason,
      starts_at: now.toISOString(),
      ends_at: ends.toISOString(),
    });
    setShowMaintModal(false);
    setMaintForm({ device_id: '', title: '', reason: '', duration_minutes: 60 });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Alerts &amp; Notifications</h1>
          <p className="text-xs text-muted-foreground">
            Threshold rules, active network alarms, maintenance suppression, and notification center.
          </p>
        </div>
        {canWrite && (
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setShowMaintModal(true)}>
              <CalendarClock className="h-4 w-4" />
              Schedule Maintenance
            </Button>
            <Button onClick={() => setShowRuleModal(true)}>
              <Plus className="h-4 w-4" />
              New Alert Rule
            </Button>
          </div>
        )}
      </div>

      <div className="flex flex-wrap gap-2 border-b pb-2 text-xs">
        {[
          { key: 'alerts', label: `Active & Recent Alerts (${alerts.length})` },
          { key: 'rules', label: `Alert Rules (${rules.length})` },
          { key: 'maintenance', label: `Maintenance Windows (${windows.length})` },
          { key: 'notifications', label: `Notifications (${notifications.filter((n) => !n.is_read).length} unread)` },
        ].map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`rounded-md px-3 py-1.5 font-medium ${
              tab === t.key ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'alerts' && (
        <div className="space-y-2.5">
          {alerts.length === 0 ? (
            <Card><CardContent className="p-8 text-center text-xs text-muted-foreground">No alerts recorded.</CardContent></Card>
          ) : (
            alerts.map((a) => (
              <Card key={a.id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className={`h-4 w-4 ${a.severity === 'critical' ? 'text-red-400' : 'text-amber-400'}`} />
                      <span className="font-semibold">{a.title}</span>
                      <Badge variant={a.severity === 'critical' ? 'destructive' : 'secondary'}>{a.severity}</Badge>
                      <Badge variant="outline">{a.status}</Badge>
                    </div>
                    <p className="text-muted-foreground">{a.message}</p>
                    <p className="text-[11px] text-muted-foreground">
                      {a.device_name || 'Organization'} · {new Date(a.created_at).toLocaleString()}
                    </p>
                  </div>
                  {canOperate && a.status === 'open' && (
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={async () => { await api.post(`/alerts/${a.id}/acknowledge`); load(); }}>
                        Acknowledge
                      </Button>
                      <Button size="sm" variant="outline" onClick={async () => { await api.post(`/alerts/${a.id}/resolve`); load(); }}>
                        Resolve
                      </Button>
                      <Button
                        size="sm"
                        onClick={async () => {
                          await api.post(`/alerts/${a.id}/create-incident`);
                          navigate('/incidents');
                        }}
                      >
                        <Ticket className="h-3.5 w-3.5" />
                        Create Incident
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {tab === 'rules' && (
        <div className="grid gap-3 md:grid-cols-2">
          {rules.map((r) => (
            <Card key={r.id}>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardTitle className="text-sm">{r.name}</CardTitle>
                <Badge>{r.severity}</Badge>
              </CardHeader>
              <CardContent className="flex items-center justify-between text-xs text-muted-foreground">
                <span>
                  Condition: <strong className="font-mono text-foreground">{r.metric_name} {r.operator} {r.threshold}</strong>
                </span>
                {canWrite && (
                  <Button size="sm" variant="destructive" onClick={async () => { await api.delete(`/alerts/rules/${r.id}`); load(); }}>
                    Delete
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {tab === 'maintenance' && (
        <div className="grid gap-3 md:grid-cols-2">
          {windows.map((w) => (
            <Card key={w.id}>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">{w.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-1 text-xs text-muted-foreground">
                <p>Active: {new Date(w.starts_at).toLocaleString()} → {new Date(w.ends_at).toLocaleString()}</p>
                {canWrite && (
                  <Button size="sm" variant="outline" onClick={async () => { await api.delete(`/alerts/maintenance/${w.id}`); load(); }}>
                    End Maintenance Window
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {tab === 'notifications' && (
        <Card>
          <CardContent className="pt-5 space-y-2 text-xs">
            {notifications.map((n) => (
              <div key={n.id} className="flex items-center justify-between rounded border p-3">
                <div className="flex items-center gap-2">
                  <Bell className="h-4 w-4 text-primary" />
                  <div>
                    <p className="font-semibold">{n.title}</p>
                    <p className="text-muted-foreground">{n.body}</p>
                  </div>
                </div>
                {!n.is_read && (
                  <Button size="sm" variant="outline" onClick={async () => { await api.post(`/notifications/${n.id}/read`); load(); }}>
                    Mark Read
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Modal open={showRuleModal} onClose={() => setShowRuleModal(false)} title="Create Alert Threshold Rule">
        <form onSubmit={createRule} className="space-y-3">
          <div>
            <Label>Rule Name</Label>
            <Input required placeholder="Core Router High CPU" value={ruleForm.name} onChange={(e) => setRuleForm({ ...ruleForm, name: e.target.value })} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <Label>Metric</Label>
              <Select value={ruleForm.metric_name} onChange={(e) => setRuleForm({ ...ruleForm, metric_name: e.target.value })}>
                <option value="cpu_percent">CPU %</option>
                <option value="memory_percent">Memory %</option>
                <option value="latency_ms">Latency (ms)</option>
                <option value="packet_loss_percent">Packet Loss %</option>
                <option value="bandwidth_mbps">Bandwidth (Mbps)</option>
              </Select>
            </div>
            <div>
              <Label>Operator</Label>
              <Select value={ruleForm.operator} onChange={(e) => setRuleForm({ ...ruleForm, operator: e.target.value })}>
                <option value="gt">&gt;</option>
                <option value="gte">&gt;=</option>
                <option value="lt">&lt;</option>
              </Select>
            </div>
            <div>
              <Label>Threshold</Label>
              <Input type="number" step="0.1" required value={ruleForm.threshold} onChange={(e) => setRuleForm({ ...ruleForm, threshold: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Severity</Label>
              <Select value={ruleForm.severity} onChange={(e) => setRuleForm({ ...ruleForm, severity: e.target.value })}>
                <option value="warning">Warning</option>
                <option value="critical">Critical</option>
                <option value="info">Info</option>
              </Select>
            </div>
            <label className="flex items-center gap-2 pt-6 text-xs">
              <input
                type="checkbox"
                checked={ruleForm.auto_create_incident}
                onChange={(e) => setRuleForm({ ...ruleForm, auto_create_incident: e.target.checked })}
              />
              Auto-create incident ticket
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowRuleModal(false)}>Cancel</Button>
            <Button type="submit">Save Rule</Button>
          </div>
        </form>
      </Modal>

      <Modal open={showMaintModal} onClose={() => setShowMaintModal(false)} title="Enable Maintenance Mode">
        <form onSubmit={createMaintenance} className="space-y-3">
          <div>
            <Label>Title</Label>
            <Input required placeholder="Core Switch Firmware Upgrade" value={maintForm.title} onChange={(e) => setMaintForm({ ...maintForm, title: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Device (Optional — blank for all)</Label>
              <Select value={maintForm.device_id} onChange={(e) => setMaintForm({ ...maintForm, device_id: e.target.value })}>
                <option value="">Entire Organization</option>
                {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>
            </div>
            <div>
              <Label>Duration (minutes)</Label>
              <Input type="number" min={5} value={maintForm.duration_minutes} onChange={(e) => setMaintForm({ ...maintForm, duration_minutes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowMaintModal(false)}>Cancel</Button>
            <Button type="submit">Start Maintenance</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

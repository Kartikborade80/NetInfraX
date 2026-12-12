import { useCallback, useEffect, useState } from 'react';
import { History, Plus, Shield, ShieldCheck, Trash2 } from 'lucide-react';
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

export function UsersPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('users:write'));
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role_name: 'network_engineer', job_title: '' });

  const load = useCallback(async () => {
    const [uRes, rRes] = await Promise.all([api.get('/users'), api.get('/roles')]);
    setUsers(uRes.data);
    setRoles(rRes.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createUser = async (e) => {
    e.preventDefault();
    await api.post('/users', form);
    setOpen(false);
    setForm({ email: '', full_name: '', password: '', role_name: 'network_engineer', job_title: '' });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">User Management</h1>
          <p className="text-xs text-muted-foreground">Manage organization engineers, IT support staff, and read-only members.</p>
        </div>
        {canWrite && (
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Invite User
          </Button>
        )}
      </div>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">MFA</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium">{u.full_name}</td>
                  <td className="px-4 py-3 font-mono">{u.email}</td>
                  <td className="px-4 py-3"><Badge>{u.role.display_name}</Badge></td>
                  <td className="px-4 py-3">{u.mfa_enabled ? 'Enabled' : 'Disabled'}</td>
                  <td className="px-4 py-3">{u.is_active ? 'Active' : 'Suspended'}</td>
                  <td className="px-4 py-3 text-right">
                    {canWrite && (
                      <button
                        type="button"
                        onClick={async () => {
                          await api.delete(`/users/${u.id}`);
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

      <Modal open={open} onClose={() => setOpen(false)} title="Create Organization User">
        <form onSubmit={createUser} className="space-y-3">
          <div>
            <Label>Full Name</Label>
            <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div>
            <Label>Work Email</Label>
            <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <Label>Temporary Password (min 8 chars)</Label>
            <Input type="password" minLength={8} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          <div>
            <Label>Role</Label>
            <Select value={form.role_name} onChange={(e) => setForm({ ...form, role_name: e.target.value })}>
              {roles.filter((r) => r.name !== 'super_admin').map((r) => (
                <option key={r.id} value={r.name}>{r.display_name}</option>
              ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function RolesPage() {
  const [roles, setRoles] = useState([]);
  useEffect(() => {
    api.get('/roles').then((res) => setRoles(res.data));
  }, []);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Roles &amp; Permissions</h1>
        <p className="text-xs text-muted-foreground">Five enterprise RBAC roles enforcing least-privilege access.</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {roles.map((r) => (
          <Card key={r.id}>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-primary" />
                {r.display_name}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              <p className="text-muted-foreground">{r.description}</p>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {r.permissions.map((perm) => (
                  <Badge key={perm} variant="secondary">{perm}</Badge>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [filter, setFilter] = useState('');

  useEffect(() => {
    api.get('/audit-logs', { params: { action: filter || undefined } }).then((res) => setLogs(res.data));
  }, [filter]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Audit Logs</h1>
          <p className="text-xs text-muted-foreground">Immutable record of authentication, topology, and device changes.</p>
        </div>
        <Input
          className="w-60"
          placeholder="Filter by action..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
      </div>
      <Card>
        <CardContent className="pt-5 space-y-2 text-xs">
          {logs.map((log) => (
            <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5">
              <div className="flex items-center gap-2">
                <History className="h-3.5 w-3.5 text-primary" />
                <Badge variant="secondary">{log.action}</Badge>
                <span>{log.summary}</span>
              </div>
              <span className="text-muted-foreground">{log.actor_email} · {new Date(log.created_at).toLocaleString()}</span>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

export function ProfilePage() {
  const { user, fetchMe } = useAuthStore();
  const [mfaSetup, setMfaSetup] = useState(null);
  const [mfaCode, setMfaCode] = useState('');
  const [sessions, setSessions] = useState([]);
  const [msg, setMsg] = useState('');

  const loadSessions = () => api.get('/auth/sessions').then((r) => setSessions(r.data));
  useEffect(() => {
    loadSessions();
  }, []);

  const startMfa = async () => {
    const res = await api.post('/auth/mfa/setup');
    setMfaSetup(res.data);
  };

  const confirmMfa = async (e) => {
    e.preventDefault();
    await api.post('/auth/mfa/enable', { secret: mfaSetup.secret, code: mfaCode });
    setMfaSetup(null);
    setMfaCode('');
    setMsg('MFA enabled on your account');
    await fetchMe();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">User Profile &amp; Security</h1>
        <p className="text-xs text-muted-foreground">Manage multi-factor authentication and active login sessions.</p>
      </div>
      {msg && <p className="text-xs text-emerald-400">{msg}</p>}

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Multi-Factor Authentication (TOTP)</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-xs">
            <p>Status: <strong>{user?.mfa_enabled ? 'Enabled' : 'Not Enabled'}</strong></p>
            {!user?.mfa_enabled && !mfaSetup && (
              <Button onClick={startMfa}>Set Up Authenticator MFA</Button>
            )}
            {mfaSetup && (
              <form onSubmit={confirmMfa} className="space-y-3 rounded border p-3">
                <p>Add this secret key to Google Authenticator / Authy:</p>
                <p className="font-mono text-sm font-bold text-primary">{mfaSetup.secret}</p>
                <Input required placeholder="Enter 6-digit code" value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} />
                <Button type="submit">Confirm &amp; Enable MFA</Button>
              </form>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Active &amp; Recent Sessions</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {sessions.map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded border p-2">
                <div>
                  <p className="font-mono">{s.ip_address || 'Unknown IP'}</p>
                  <p className="text-[10px] text-muted-foreground">
                    {s.revoked_at ? 'Revoked' : `Expires ${new Date(s.expires_at).toLocaleDateString()}`}
                  </p>
                </div>
                {!s.revoked_at && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={async () => {
                      await api.delete(`/auth/sessions/${s.id}`);
                      loadSessions();
                    }}
                  >
                    Revoke
                  </Button>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function SettingsPage() {
  const { theme, toggleTheme } = useAuthStore();
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold tracking-tight">Application Settings</h1>
      <Card>
        <CardHeader><CardTitle>Interface &amp; Workspace Preferences</CardTitle></CardHeader>
        <CardContent className="flex items-center justify-between text-xs">
          <span>Active Theme: <strong className="capitalize">{theme}</strong></span>
          <Button size="sm" variant="outline" onClick={toggleTheme}>Toggle Light / Dark Mode</Button>
        </CardContent>
      </Card>
    </div>
  );
}

export function HelpPage() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold tracking-tight">Help &amp; Documentation</h1>
      <Card>
        <CardHeader><CardTitle>NetInfraX Quick Start</CardTitle></CardHeader>
        <CardContent className="space-y-2 text-xs text-muted-foreground">
          <p>1. Set up Branches, Buildings, Floors, and Departments or Computer Labs under Organization &amp; Locations.</p>
          <p>2. Open the Diagram Designer to drag and drop routers, switches, firewalls, and custom devices onto the interactive canvas and export PNG/SVG/PDF topology blueprints.</p>
          <p>3. Click any device node to inspect ports, connected cables, documents, and encrypted configuration snapshots.</p>
        </CardContent>
      </Card>
    </div>
  );
}

export function SuperAdminDashboardPage() {
  const [data, setData] = useState(null);
  useEffect(() => {
    api.get('/super-admin/overview').then((res) => setData(res.data));
  }, []);
  if (!data) return <p className="text-sm text-muted-foreground">Loading platform telemetry...</p>;
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
        <ShieldCheck className="h-6 w-6 text-primary" />
        Super Admin Dashboard
      </h1>
      <div className="grid gap-4 sm:grid-cols-4">
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Organizations</p><p className="text-2xl font-bold">{data.total_organizations}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Total Users</p><p className="text-2xl font-bold">{data.total_users}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Total Devices</p><p className="text-2xl font-bold">{data.total_devices}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Total Diagrams</p><p className="text-2xl font-bold">{data.total_diagrams}</p></CardContent></Card>
      </div>
    </div>
  );
}

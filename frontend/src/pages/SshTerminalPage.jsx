import { useCallback, useEffect, useRef, useState } from 'react';
import { KeyRound, Lock, ShieldAlert, Terminal } from 'lucide-react';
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

export function SshTerminalPage() {
  const canApprove = useAuthStore((s) => s.hasPermission('configs:approve'));
  const canVault = useAuthStore((s) => s.hasPermission('configs:propose'));
  const accessToken = useAuthStore((s) => s.accessToken);

  const [devices, setDevices] = useState([]);
  const [collectors, setCollectors] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [selectedCollectorId, setSelectedCollectorId] = useState('');
  const [credStatus, setCredStatus] = useState(null);
  const [activeSession, setActiveSession] = useState(null);
  const [commandInput, setCommandInput] = useState('');
  const [terminalLines, setTerminalLines] = useState([]);
  const [pendingApprovalCmd, setPendingApprovalCmd] = useState(null);

  const [showVaultModal, setShowVaultModal] = useState(false);
  const [vaultForm, setVaultForm] = useState({ username: '', password: '', ssh_port: 22, vendor_driver: 'cisco_ios' });

  const wsRef = useRef(null);

  const load = useCallback(async () => {
    const [dRes, cRes, sRes] = await Promise.all([
      api.get('/devices'),
      api.get('/collectors'),
      api.get('/ssh/sessions'),
    ]);
    setDevices(dRes.data);
    setCollectors(cRes.data);
    setSessions(sRes.data);
    if (dRes.data.length > 0 && !selectedDeviceId) {
      setSelectedDeviceId(dRes.data[0].id);
    }
  }, [selectedDeviceId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!selectedDeviceId) return;
    api.get(`/devices/${selectedDeviceId}/credentials/status`).then((r) => setCredStatus(r.data));
  }, [selectedDeviceId]);

  useEffect(() => {
    return () => {
      wsRef.current?.close();
    };
  }, []);

  const openSession = async () => {
    if (!selectedDeviceId) return;
    const res = await api.post('/ssh/sessions', {
      device_id: selectedDeviceId,
      collector_id: selectedCollectorId || null,
      timeout_minutes: 15,
    });
    const sess = res.data;
    setActiveSession(sess);
    setTerminalLines([
      { kind: 'system', text: `Session ${sess.id.slice(0, 8)} opened (read_only=${sess.is_read_only})` },
    ]);

    const wsBase = (import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000/api/v1').replace(/\/$/, '');
    try {
      const ws = new WebSocket(`${wsBase}/ssh/ws/${sess.id}?token=${accessToken}`);
      ws.onmessage = (evt) => {
        const msg = JSON.parse(evt.data);
        setTerminalLines((prev) => [...prev, { kind: msg.blocked ? 'warn' : 'output', text: msg.output }]);
        if (msg.requires_approval) {
          setPendingApprovalCmd(commandInput);
        }
      };
      wsRef.current = ws;
    } catch {
      wsRef.current = null;
    }
    load();
  };

  const sendCommand = async (e, approvalConfirmed = false) => {
    e?.preventDefault();
    const cmd = (approvalConfirmed ? pendingApprovalCmd : commandInput).trim();
    if (!cmd || !activeSession) return;

    setTerminalLines((prev) => [...prev, { kind: 'cmd', text: `$ ${cmd}` }]);
    setPendingApprovalCmd(null);

    const res = await api.post(`/ssh/sessions/${activeSession.id}/command`, {
      command: cmd,
      approval_confirmed: approvalConfirmed,
    });
    setTerminalLines((prev) => [
      ...prev,
      { kind: res.data.blocked ? 'warn' : 'output', text: res.data.output },
    ]);
    if (res.data.requires_approval) {
      setPendingApprovalCmd(cmd);
    }
    if (!approvalConfirmed) {
      setCommandInput('');
    }
    load();
  };

  const saveVaultCreds = async (e) => {
    e.preventDefault();
    await api.put(`/devices/${selectedDeviceId}/credentials`, vaultForm);
    setShowVaultModal(false);
    setVaultForm({ username: '', password: '', ssh_port: 22, vendor_driver: 'cisco_ios' });
    const statusRes = await api.get(`/devices/${selectedDeviceId}/credentials/status`);
    setCredStatus(statusRes.data);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Secure Browser SSH Terminal</h1>
          <p className="text-xs text-muted-foreground">
            Role-gated terminal sessions relayed via Local Collectors. Credentials stay encrypted on the backend and are never sent to the browser.
          </p>
        </div>
        {canVault && selectedDeviceId && (
          <Button variant="outline" onClick={() => setShowVaultModal(true)}>
            <KeyRound className="h-4 w-4" />
            Configure Vault Credentials
          </Button>
        )}
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-end gap-3 pt-5 text-xs">
          <div className="flex-1 min-w-[200px]">
            <Label>Target Network Device</Label>
            <Select value={selectedDeviceId} onChange={(e) => setSelectedDeviceId(e.target.value)}>
              {devices.map((d) => (
                <option key={d.id} value={d.id}>{d.name} ({d.management_ip || d.device_type})</option>
              ))}
            </Select>
          </div>
          <div className="w-56">
            <Label>Branch Collector</Label>
            <Select value={selectedCollectorId} onChange={(e) => setSelectedCollectorId(e.target.value)}>
              <option value="">Default Organization Collector</option>
              {collectors.map((c) => (
                <option key={c.id} value={c.id}>{c.name} ({c.status})</option>
              ))}
            </Select>
          </div>
          <div className="flex items-center gap-2 pb-1">
            <Badge variant={credStatus?.configured ? 'default' : 'secondary'}>
              <Lock className="h-3 w-3" />
              {credStatus?.configured ? `Vault Ready (${credStatus.protocol}:${credStatus.ssh_port})` : 'No Vault Creds'}
            </Badge>
          </div>
          <Button onClick={openSession} disabled={!selectedDeviceId}>
            <Terminal className="h-4 w-4" />
            Connect SSH Session
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm">Terminal Console</CardTitle>
            {activeSession && (
              <div className="flex items-center gap-2">
                <Badge variant={activeSession.is_read_only ? 'secondary' : 'default'}>
                  {activeSession.is_read_only ? 'Read-Only' : 'Privileged'}
                </Badge>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    await api.post(`/ssh/sessions/${activeSession.id}/close`);
                    setActiveSession(null);
                    load();
                  }}
                >
                  Close Session
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="h-80 overflow-y-auto rounded-lg border bg-slate-950 p-3 font-mono text-xs space-y-1">
              {terminalLines.length === 0 ? (
                <p className="text-slate-500">Select a device and click Connect SSH Session to begin.</p>
              ) : (
                terminalLines.map((line, i) => (
                  <pre
                    key={i}
                    className={`whitespace-pre-wrap ${
                      line.kind === 'cmd'
                        ? 'text-cyan-400'
                        : line.kind === 'warn'
                        ? 'text-amber-400'
                        : 'text-emerald-300'
                    }`}
                  >
                    {line.text}
                  </pre>
                ))
              )}
            </div>

            {pendingApprovalCmd && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 text-xs">
                <span className="flex items-center gap-1.5 text-amber-300">
                  <ShieldAlert className="h-4 w-4" />
                  Critical command <code className="font-mono">{pendingApprovalCmd}</code> requires approval.
                </span>
                {canApprove && (
                  <Button size="sm" onClick={() => sendCommand(null, true)}>
                    Approve &amp; Execute
                  </Button>
                )}
              </div>
            )}

            <form onSubmit={(e) => sendCommand(e, false)} className="flex gap-2">
              <Input
                disabled={!activeSession}
                placeholder={activeSession ? 'Type command (e.g. show version)...' : 'Open an SSH session first'}
                className="font-mono text-xs"
                value={commandInput}
                onChange={(e) => setCommandInput(e.target.value)}
              />
              <Button type="submit" disabled={!activeSession}>Run</Button>
            </form>
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader><CardTitle className="text-sm">Recent SSH Activity Logs</CardTitle></CardHeader>
          <CardContent className="max-h-96 space-y-2 overflow-y-auto text-xs">
            {sessions.slice(0, 5).map((s) => (
              <div key={s.id} className="rounded border p-2 space-y-1">
                <div className="flex justify-between">
                  <span className="font-medium">{s.user_email}</span>
                  <Badge variant="secondary">{s.status}</Badge>
                </div>
                {s.activity_logs.slice(0, 4).map((log) => (
                  <p key={log.id} className="font-mono text-[11px] text-muted-foreground">
                    $ {log.command} {log.was_blocked ? '[BLOCKED]' : ''}
                  </p>
                ))}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Modal open={showVaultModal} onClose={() => setShowVaultModal(false)} title="Encrypted Device Credential Vault">
        <form onSubmit={saveVaultCreds} className="space-y-3">
          <div>
            <Label>SSH Username</Label>
            <Input required value={vaultForm.username} onChange={(e) => setVaultForm({ ...vaultForm, username: e.target.value })} />
          </div>
          <div>
            <Label>SSH Password</Label>
            <Input type="password" placeholder="Encrypted at rest via Fernet" value={vaultForm.password} onChange={(e) => setVaultForm({ ...vaultForm, password: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>SSH Port</Label>
              <Input type="number" value={vaultForm.ssh_port} onChange={(e) => setVaultForm({ ...vaultForm, ssh_port: Number(e.target.value) })} />
            </div>
            <div>
              <Label>Vendor Driver</Label>
              <Select value={vaultForm.vendor_driver} onChange={(e) => setVaultForm({ ...vaultForm, vendor_driver: e.target.value })}>
                <option value="cisco_ios">Cisco IOS / IOS-XE</option>
                <option value="juniper_junos">Juniper Junos</option>
                <option value="mikrotik_routeros">MikroTik RouterOS</option>
                <option value="fortinet">Fortinet FortiOS</option>
                <option value="aruba_os">ArubaOS</option>
                <option value="hp_procurve">HPE Comware / ProCurve</option>
                <option value="ubiquiti_edgerouter">Ubiquiti</option>
                <option value="tplink_jetstream">TP-Link</option>
                <option value="huawei">Huawei VRP</option>
                <option value="dell_os10">Dell OS10</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowVaultModal(false)}>Cancel</Button>
            <Button type="submit">Encrypt &amp; Store</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

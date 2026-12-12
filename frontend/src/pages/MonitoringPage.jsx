import { useCallback, useEffect, useState } from 'react';
import { Activity, Cpu, FlaskConical, Gauge, Radio, Thermometer } from 'lucide-react';
import { api } from '@/api/client';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Select,
} from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';
import { DEVICE_STATUS_STYLES } from '@/utils/deviceCatalog';

export function MonitoringPage() {
  const isLab = useAuthStore((s) => s.user?.organization?.environment_mode === 'lab');
  const accessToken = useAuthStore((s) => s.accessToken);
  const [overview, setOverview] = useState(null);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [windowRange, setWindowRange] = useState('daily');
  const [history, setHistory] = useState([]);
  const [wsConnected, setWsConnected] = useState(false);

  const loadOverview = useCallback(async () => {
    const res = await api.get('/monitoring/overview');
    setOverview(res.data);
    if (res.data.devices?.length > 0 && !selectedDeviceId) {
      setSelectedDeviceId(res.data.devices[0].id);
    }
  }, [selectedDeviceId]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (!selectedDeviceId) return;
    api
      .get(`/monitoring/devices/${selectedDeviceId}/history`, { params: { window: windowRange } })
      .then((res) => setHistory(res.data));
  }, [selectedDeviceId, windowRange]);

  useEffect(() => {
    if (!accessToken) return undefined;
    const wsBase = (import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000/api/v1').replace(/\/$/, '');
    let ws;
    try {
      ws = new WebSocket(`${wsBase}/monitoring/ws?token=${accessToken}`);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onmessage = (evt) => {
        const msg = JSON.parse(evt.data);
        if (msg.type === 'metrics_update') {
          loadOverview();
        }
      };
    } catch {
      setWsConnected(false);
    }
    return () => ws?.close();
  }, [accessToken, loadOverview]);

  const sendLabSample = async () => {
    if (!overview?.devices?.length) return;
    const samples = overview.devices.map((d, idx) => ({
      device_id: d.id,
      status: idx === 3 ? 'warning' : 'online',
      cpu_percent: 25 + ((idx * 17) % 65),
      memory_percent: 40 + ((idx * 13) % 45),
      bandwidth_in_bps: (120 + idx * 45) * 1_000_000,
      bandwidth_out_bps: (80 + idx * 30) * 1_000_000,
      latency_ms: 4.5 + idx * 2.1,
      packet_loss_percent: idx === 3 ? 2.5 : 0.0,
      temperature_c: 44 + idx * 2,
      uptime_seconds: 86400 + idx * 1200,
    }));
    await api.post('/monitoring/lab/sample', { metrics: samples });
    await loadOverview();
    if (selectedDeviceId) {
      const hRes = await api.get(`/monitoring/devices/${selectedDeviceId}/history`, {
        params: { window: windowRange },
      });
      setHistory(hRes.data);
    }
  };

  if (!overview) return <p className="text-sm text-muted-foreground">Loading real-time monitoring...</p>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Live Network Monitoring</h1>
          <p className="text-xs text-muted-foreground">
            Real-time device health, CPU/memory utilization, latency, packet loss, and bandwidth trends.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={wsConnected ? 'default' : 'secondary'}>
            <Radio className="h-3 w-3" />
            {wsConnected ? 'Live Stream Connected' : 'Polling Mode'}
          </Badge>
          {isLab && overview.devices.length > 0 && (
            <Button size="sm" variant="outline" onClick={sendLabSample}>
              <FlaskConical className="h-3.5 w-3.5" />
              Record Lab Telemetry Sample
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Availability</p><p className="text-2xl font-bold text-emerald-400">{overview.availability_percent}%</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Online</p><p className="text-2xl font-bold text-emerald-400">{overview.online_devices}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Warning</p><p className="text-2xl font-bold text-amber-400">{overview.warning_devices}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Offline</p><p className="text-2xl font-bold text-red-400">{overview.offline_devices}</p></CardContent></Card>
        <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Maintenance</p><p className="text-2xl font-bold text-blue-400">{overview.maintenance_devices}</p></CardContent></Card>
      </div>

      {/* Historical Graph Panel */}
      <Card>
        <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm">
            <Gauge className="h-4 w-4 text-primary" />
            Historical Device Telemetry
          </CardTitle>
          <div className="flex items-center gap-2">
            <Select className="w-56 h-8 text-xs" value={selectedDeviceId} onChange={(e) => setSelectedDeviceId(e.target.value)}>
              {overview.devices.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </Select>
            <div className="flex rounded-md border text-xs">
              {['daily', 'weekly', 'monthly'].map((w) => (
                <button
                  key={w}
                  type="button"
                  onClick={() => setWindowRange(w)}
                  className={`px-2.5 py-1 capitalize ${
                    windowRange === w ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
                  }`}
                >
                  {w}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {history.length === 0 ? (
            <p className="text-xs text-muted-foreground">
              No historical metric samples recorded for this window yet. Telemetry streams automatically when your Local Collector is online.
            </p>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              <MetricMiniBars title="CPU Utilization (%)" points={history} valueKey="cpu_percent" maxVal={100} color="bg-blue-500" suffix="%" />
              <MetricMiniBars title="Memory Utilization (%)" points={history} valueKey="memory_percent" maxVal={100} color="bg-emerald-500" suffix="%" />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Live Device Telemetry Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Activity className="h-4 w-4 text-primary" />
            Device Telemetry &amp; Health
          </CardTitle>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-muted/40 text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Device</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">CPU / Mem</th>
                <th className="px-4 py-3">Bandwidth (In / Out)</th>
                <th className="px-4 py-3">Latency / Loss</th>
                <th className="px-4 py-3">Temp</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {overview.devices.map((d) => {
                const st = DEVICE_STATUS_STYLES[d.status] || DEVICE_STATUS_STYLES.unknown;
                return (
                  <tr key={d.id}>
                    <td className="px-4 py-3 font-medium">
                      {d.name}
                      <p className="font-mono text-[11px] text-muted-foreground">{d.management_ip || d.device_type}</p>
                    </td>
                    <td className="px-4 py-3"><Badge className={st.badgeClass}>{st.label}</Badge></td>
                    <td className="px-4 py-3 font-mono">
                      {d.cpu_percent !== null ? `${d.cpu_percent}%` : '—'} / {d.memory_percent !== null ? `${d.memory_percent}%` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {Math.round(d.bandwidth_in_bps / 1_000_000)}M / {Math.round(d.bandwidth_out_bps / 1_000_000)}M
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {d.latency_ms !== null ? `${d.latency_ms}ms` : '—'} / {d.packet_loss_percent !== null ? `${d.packet_loss_percent}%` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {d.temperature_c !== null ? (
                        <span className="inline-flex items-center gap-1">
                          <Thermometer className="h-3 w-3 text-amber-400" />
                          {d.temperature_c}°C
                        </span>
                      ) : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Collector Status */}
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2 text-sm"><Cpu className="h-4 w-4 text-primary" /> Collector Telemetry Uplinks</CardTitle></CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-3 text-xs">
          {overview.collectors.map((c) => (
            <div key={c.id} className="rounded border p-3 flex items-center justify-between">
              <span>{c.name}</span>
              <Badge variant={c.status === 'online' ? 'default' : 'secondary'}>{c.status}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

function MetricMiniBars({ title, points, valueKey, maxVal, color, suffix }) {
  const recent = points.slice(-16);
  const latest = recent[recent.length - 1]?.[valueKey];
  return (
    <div className="rounded-lg border bg-background/50 p-3 space-y-2">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium">{title}</span>
        <span className="font-mono font-bold">{latest !== null && latest !== undefined ? `${latest}${suffix}` : '—'}</span>
      </div>
      <div className="flex h-24 items-end gap-1">
        {recent.map((pt) => {
          const val = Number(pt[valueKey] || 0);
          const pct = Math.min(Math.max((val / maxVal) * 100, 4), 100);
          return (
            <div
              key={pt.id}
              title={`${val}${suffix} at ${new Date(pt.recorded_at).toLocaleTimeString()}`}
              className={`flex-1 rounded-t ${color}`}
              style={{ height: `${pct}%` }}
            />
          );
        })}
      </div>
    </div>
  );
}

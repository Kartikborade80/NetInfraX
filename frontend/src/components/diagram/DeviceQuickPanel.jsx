import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink, Server, X } from 'lucide-react';
import { api } from '@/api/client';
import { Badge, Button } from '@/components/ui/primitives';
import { DEVICE_STATUS_STYLES, getDeviceMeta } from '@/utils/deviceCatalog';

export function DeviceQuickPanel({ node, onClose, onStatusUpdated }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);

  const deviceId = node?.data?.deviceId;

  useEffect(() => {
    if (!deviceId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    api
      .get(`/devices/${deviceId}`)
      .then((res) => {
        if (!cancelled) setDetail(res.data);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [deviceId]);

  if (!node) return null;

  const device = detail?.device;
  const meta = getDeviceMeta(device?.device_type || node.data.deviceType);
  const statusStyle = DEVICE_STATUS_STYLES[device?.status || node.data.status || 'unknown'];

  const handleStatusChange = async (newStatus) => {
    if (!deviceId) return;
    const res = await api.patch(`/devices/${deviceId}`, { status: newStatus });
    setDetail((prev) => (prev ? { ...prev, device: res.data } : prev));
    onStatusUpdated?.(deviceId, newStatus);
  };

  return (
    <div className="flex h-full w-80 shrink-0 flex-col border-l bg-card">
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2 min-w-0">
          <Server className="h-4 w-4 text-primary shrink-0" />
          <div className="truncate">
            <h4 className="truncate text-sm font-semibold">{device?.name || node.data.label}</h4>
            <p className="text-[11px] text-muted-foreground">{meta.label}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-muted-foreground">Status</span>
          <Badge className={statusStyle.badgeClass}>{statusStyle.label}</Badge>
        </div>

        {deviceId ? (
          <>
            {loading && <p className="text-muted-foreground">Loading device metadata...</p>}
            {device && (
              <>
                <div className="space-y-2 rounded-lg border bg-background/60 p-3">
                  <Row label="Hostname" value={device.hostname} mono />
                  <Row label="Management IP" value={device.management_ip} mono />
                  <Row label="MAC Address" value={device.mac_address} mono />
                  <Row label="Manufacturer" value={device.manufacturer} />
                  <Row label="Model" value={device.model_number} />
                  <Row label="Serial #" value={device.serial_number} mono />
                  <Row label="Firmware / OS" value={device.firmware_version || device.os_name} />
                  <Row label="Location" value={device.location_description} />
                </div>

                <div>
                  <p className="mb-1.5 font-medium text-muted-foreground">Quick Status Update</p>
                  <div className="grid grid-cols-3 gap-1.5">
                    {['online', 'warning', 'offline', 'maintenance', 'unknown'].map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => handleStatusChange(st)}
                        className={`rounded border px-2 py-1 text-[10px] capitalize ${
                          device.status === st
                            ? 'border-primary bg-primary/15 text-primary font-semibold'
                            : 'hover:bg-accent'
                        }`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="mb-1.5 font-medium text-muted-foreground">
                    Interfaces ({detail?.interfaces?.length || 0})
                  </p>
                  <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border bg-background/60 p-2">
                    {(detail?.interfaces || []).slice(0, 12).map((iface) => (
                      <div key={iface.id} className="flex items-center justify-between text-[11px]">
                        <span className="font-mono">{iface.port_name}</span>
                        <span className="text-muted-foreground">
                          {iface.status} · {iface.speed_mbps || '-'}M
                        </span>
                      </div>
                    ))}
                    {(detail?.interfaces?.length || 0) === 0 && (
                      <p className="text-muted-foreground">No ports defined yet.</p>
                    )}
                  </div>
                </div>

                <div>
                  <p className="mb-1.5 font-medium text-muted-foreground">
                    Connected Links ({detail?.connections?.length || 0})
                  </p>
                  <div className="space-y-1.5">
                    {(detail?.connections || []).map((c) => (
                      <div key={c.id} className="rounded border bg-background/60 p-2 text-[11px]">
                        <p className="font-medium">{c.path_display}</p>
                        <p className="text-muted-foreground">
                          {c.connection_type} · {c.cable_type || 'Standard'} ·{' '}
                          {c.speed_mbps ? `${c.speed_mbps} Mbps` : 'Auto'}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            )}
          </>
        ) : (
          <div className="rounded-lg border border-dashed p-3 text-muted-foreground">
            <p className="font-medium text-foreground">Canvas Node</p>
            <p className="mt-1">
              IP: <span className="font-mono">{node.data.ip || 'Unassigned'}</span>
            </p>
            <p className="mt-2">
              Link this node to an inventory device from the Devices page to unlock all 14 configuration tabs.
            </p>
          </div>
        )}
      </div>

      {deviceId && (
        <div className="border-t p-3">
          <Link to={`/devices/${deviceId}`}>
            <Button className="w-full" size="sm">
              <ExternalLink className="h-3.5 w-3.5" />
              Open 14-Tab Device Panel
            </Button>
          </Link>
        </div>
      )}
    </div>
  );
}

function Row({ label, value, mono = false }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted-foreground">{label}</span>
      <span className={`truncate text-right ${mono ? 'font-mono' : ''}`}>{value || '—'}</span>
    </div>
  );
}

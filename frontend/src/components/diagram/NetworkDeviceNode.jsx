import { Handle, Position } from '@xyflow/react';
import { DEVICE_STATUS_STYLES, getDeviceMeta } from '@/utils/deviceCatalog';
import { cn } from '@/utils/cn';

export function NetworkDeviceNode({ data, selected }) {
  const meta = getDeviceMeta(data.deviceType);
  const Icon = meta.icon;
  const status = DEVICE_STATUS_STYLES[data.status || 'unknown'] || DEVICE_STATUS_STYLES.unknown;

  return (
    <div
      className={cn(
        'group relative min-w-[175px] rounded-xl border-2 bg-card/95 px-3 py-2.5 shadow-lg backdrop-blur transition-all',
        status.ringClass,
        selected && 'ring-4 ring-primary/40 shadow-primary/20'
      )}
    >
      <Handle
        type="target"
        position={Position.Top}
        id="top"
        className="!h-2.5 !w-2.5 !border-2 !border-background !bg-primary"
      />
      <Handle
        type="source"
        position={Position.Bottom}
        id="bottom"
        className="!h-2.5 !w-2.5 !border-2 !border-background !bg-primary"
      />
      <Handle
        type="target"
        position={Position.Left}
        id="left"
        className="!h-2.5 !w-2.5 !border-2 !border-background !bg-primary"
      />
      <Handle
        type="source"
        position={Position.Right}
        id="right"
        className="!h-2.5 !w-2.5 !border-2 !border-background !bg-primary"
      />

      <div className="flex items-start gap-2.5">
        <div
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border"
          style={{ backgroundColor: `${data.color || meta.color}20`, borderColor: `${data.color || meta.color}55` }}
        >
          <Icon className="h-5 w-5" style={{ color: data.color || meta.color }} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-1.5">
            <span className="truncate text-xs font-semibold text-foreground">{data.label || 'Unnamed Device'}</span>
            <span
              className={cn('h-2.5 w-2.5 shrink-0 rounded-full', status.dotClass)}
              title={`Status: ${status.label}`}
            />
          </div>
          <p className="truncate text-[10px] text-muted-foreground">{data.customTypeName || meta.label}</p>
          {data.ip && (
            <p className="mt-1 truncate font-mono text-[10px] text-primary">{data.ip}</p>
          )}
        </div>
      </div>

      {data.isDemo && (
        <span className="mt-1.5 inline-block rounded bg-amber-500/15 px-1.5 py-0.5 text-[9px] font-semibold text-amber-400">
          LAB / DEMO
        </span>
      )}
    </div>
  );
}

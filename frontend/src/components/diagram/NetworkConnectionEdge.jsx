import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath } from '@xyflow/react';
import { CONNECTION_STYLES } from '@/utils/deviceCatalog';

export function NetworkConnectionEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  selected,
}) {
  const [edgePath, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
  });

  const connType = data?.connectionType || 'ethernet';
  const styleMeta = CONNECTION_STYLES[connType] || CONNECTION_STYLES.ethernet;
  const speedLabel = data?.speedMbps
    ? data.speedMbps >= 1000
      ? `${data.speedMbps / 1000}G`
      : `${data.speedMbps}M`
    : null;

  const portCaption =
    data?.sourcePort || data?.targetPort
      ? `${data?.sourcePort || '?'} → ${data?.targetPort || '?'}`
      : null;

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        style={{
          stroke: selected ? '#22d3ee' : styleMeta.color,
          strokeWidth: selected ? 3.5 : 2.2,
          strokeDasharray: styleMeta.dash,
        }}
      />
      {(data?.label || speedLabel || portCaption) && (
        <EdgeLabelRenderer>
          <div
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
              pointerEvents: 'all',
            }}
            className={`nodrag nopan absolute rounded-md border px-2 py-0.5 text-[10px] shadow-md backdrop-blur ${
              selected
                ? 'border-cyan-400 bg-cyan-950/90 text-cyan-100'
                : 'border-border bg-card/90 text-foreground'
            }`}
          >
            <div className="flex items-center gap-1.5 font-medium">
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: styleMeta.color }}
              />
              <span>{data?.label || styleMeta.label}</span>
              {speedLabel && <span className="font-mono text-primary">{speedLabel}</span>}
            </div>
            {portCaption && (
              <div className="mt-0.5 font-mono text-[9px] text-muted-foreground">{portCaption}</div>
            )}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  );
}

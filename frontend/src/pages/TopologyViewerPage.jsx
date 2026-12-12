import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Background, Controls, MiniMap, ReactFlow, ReactFlowProvider } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { GitBranch, Pencil } from 'lucide-react';
import { api } from '@/api/client';
import { DeviceQuickPanel } from '@/components/diagram/DeviceQuickPanel';
import { NetworkConnectionEdge } from '@/components/diagram/NetworkConnectionEdge';
import { NetworkDeviceNode } from '@/components/diagram/NetworkDeviceNode';
import { Button, Select } from '@/components/ui/primitives';

const nodeTypes = { networkDevice: NetworkDeviceNode };
const edgeTypes = { networkConnection: NetworkConnectionEdge };

export function TopologyViewerPage() {
  const [diagrams, setDiagrams] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [selectedNode, setSelectedNode] = useState(null);

  useEffect(() => {
    api.get('/diagrams').then((res) => {
      setDiagrams(res.data);
      if (res.data.length > 0) setSelectedId(res.data[0].id);
    });
  }, []);

  const current = diagrams.find((d) => d.id === selectedId) || null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Network Topology Viewer</h1>
          <p className="text-xs text-muted-foreground">
            Interactive read-only exploration of documented and active device links.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select
            className="w-64"
            value={selectedId}
            onChange={(e) => {
              setSelectedId(e.target.value);
              setSelectedNode(null);
            }}
          >
            {diagrams.length === 0 && <option value="">No saved diagrams</option>}
            {diagrams.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.diagram_type})
              </option>
            ))}
          </Select>
          {current && (
            <Link to={`/diagrams/${current.id}`}>
              <Button size="sm">
                <Pencil className="h-3.5 w-3.5" />
                Open in Designer
              </Button>
            </Link>
          )}
        </div>
      </div>

      <div className="flex h-[calc(100vh-11rem)] overflow-hidden rounded-xl border bg-card">
        <div className="flex-1 bg-slate-950/30">
          {!current ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <GitBranch className="mb-3 h-9 w-9 text-primary" />
              <p className="text-sm font-medium">No topologies available yet</p>
              <Link to="/diagrams" className="mt-3">
                <Button size="sm">Open Diagram Designer</Button>
              </Link>
            </div>
          ) : (
            <ReactFlowProvider>
              <ReactFlow
                nodes={current.nodes_json || []}
                edges={current.edges_json || []}
                nodeTypes={nodeTypes}
                edgeTypes={edgeTypes}
                nodesDraggable={false}
                nodesConnectable={false}
                onNodeClick={(_, node) => setSelectedNode(node)}
                onPaneClick={() => setSelectedNode(null)}
                fitView
              >
                <Background gap={20} />
                <Controls />
                <MiniMap />
              </ReactFlow>
            </ReactFlowProvider>
          )}
        </div>
        {selectedNode && (
          <DeviceQuickPanel node={selectedNode} onClose={() => setSelectedNode(null)} />
        )}
      </div>
    </div>
  );
}

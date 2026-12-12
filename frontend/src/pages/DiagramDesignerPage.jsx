import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  addEdge,
  useEdgesState,
  useNodesState,
  useReactFlow,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  GitBranch,
  History,
  LayoutGrid,
  Maximize2,
  Minimize2,
  Plus,
  Redo2,
  RotateCcw,
  Save,
  Search,
  Sparkles,
  Trash2,
  Undo2,
} from 'lucide-react';
import { api } from '@/api/client';
import { DeviceQuickPanel } from '@/components/diagram/DeviceQuickPanel';
import { NetworkConnectionEdge } from '@/components/diagram/NetworkConnectionEdge';
import { NetworkDeviceNode } from '@/components/diagram/NetworkDeviceNode';
import { Badge, Button, Input, Label, Modal, Select, Textarea } from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';
import { CONNECTION_STYLES, DEVICE_CATALOG, DEVICE_STATUS_STYLES, getDeviceMeta } from '@/utils/deviceCatalog';
import { autoLayoutElements, exportDiagramImage } from '@/utils/diagramExport';

const nodeTypes = { networkDevice: NetworkDeviceNode };
const edgeTypes = { networkConnection: NetworkConnectionEdge };

function DiagramWorkspace() {
  const { diagramId } = useParams();
  const navigate = useNavigate();
  const canEdit = useAuthStore((s) => s.hasPermission('diagrams:write'));
  const reactFlow = useReactFlow();
  const canvasRef = useRef(null);
  const containerRef = useRef(null);

  const [diagrams, setDiagrams] = useState([]);
  const [activeDiagram, setActiveDiagram] = useState(null);
  const [inventoryDevices, setInventoryDevices] = useState([]);
  const [customTypes, setCustomTypes] = useState([]);
  const [versions, setVersions] = useState([]);
  const [branches, setBranches] = useState([]);

  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  const [historyPast, setHistoryPast] = useState([]);
  const [historyFuture, setHistoryFuture] = useState([]);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [paletteTab, setPaletteTab] = useState('library');
  const [paletteSearch, setPaletteSearch] = useState('');
  const [canvasSearch, setCanvasSearch] = useState('');
  const [saveState, setSaveState] = useState('Idle');
  const [isFullscreen, setIsFullscreen] = useState(false);

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showVersionDrawer, setShowVersionDrawer] = useState(false);
  const [showCustomTypeModal, setShowCustomTypeModal] = useState(false);
  const [pendingConnect, setPendingConnect] = useState(null);
  const [editingNodeModal, setEditingNodeModal] = useState(null);

  const [newDiagramForm, setNewDiagramForm] = useState({
    name: '',
    description: '',
    diagram_type: 'logical',
    branch_id: '',
  });
  const [customTypeForm, setCustomTypeForm] = useState({
    name: '',
    category: 'custom',
    color: '#6366f1',
    default_ports_count: 4,
    description: '',
  });
  const [connForm, setConnForm] = useState({
    connectionType: 'ethernet',
    cableType: 'Cat6A',
    speedMbps: 1000,
    label: '',
    sourcePort: '',
    targetPort: '',
    sourceInterfaceId: '',
    targetInterfaceId: '',
  });
  const [sourcePorts, setSourcePorts] = useState([]);
  const [targetPorts, setTargetPorts] = useState([]);
  const [versionNote, setVersionNote] = useState('');
  const [statusMessage, setStatusMessage] = useState('');

  const hydrateDiagram = useCallback(
    (diag) => {
      setActiveDiagram(diag);
      setNodes(diag.nodes_json || []);
      setEdges(diag.edges_json || []);
      setHistoryPast([]);
      setHistoryFuture([]);
      setSelectedNodeId(null);
      setSelectedEdge(null);
      setSaveState(diag.last_autosaved_at ? 'Synced' : 'Ready');
    },
    [setNodes, setEdges]
  );

  const loadWorkspace = useCallback(async () => {
    const [diagRes, devRes, typeRes, branchRes] = await Promise.all([
      api.get('/diagrams'),
      api.get('/devices'),
      api.get('/devices/types'),
      api.get('/hierarchy/branches'),
    ]);
    setDiagrams(diagRes.data);
    setInventoryDevices(devRes.data);
    setCustomTypes(typeRes.data.custom || []);
    setBranches(branchRes.data);

    if (diagRes.data.length > 0) {
      const target =
        (diagramId && diagRes.data.find((d) => d.id === diagramId)) || diagRes.data[0];
      hydrateDiagram(target);
      if (!diagramId) {
        navigate(`/diagrams/${target.id}`, { replace: true });
      }
    } else {
      setActiveDiagram(null);
      setNodes([]);
      setEdges([]);
    }
  }, [diagramId, hydrateDiagram, navigate, setEdges, setNodes]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const pushHistory = useCallback(
    (prevNodes, prevEdges) => {
      setHistoryPast((past) => [...past.slice(-24), { nodes: prevNodes, edges: prevEdges }]);
      setHistoryFuture([]);
    },
    []
  );

  // Debounced autosave when diagram content changes
  const autosaveSkipRef = useRef(true);
  useEffect(() => {
    if (!activeDiagram || !canEdit) return;
    if (autosaveSkipRef.current) {
      autosaveSkipRef.current = false;
      return;
    }
    setSaveState('Unsaved changes...');
    const timer = setTimeout(async () => {
      try {
        setSaveState('Auto-saving...');
        await api.patch(`/diagrams/${activeDiagram.id}`, {
          nodes_json: nodes,
          edges_json: edges,
          viewport_json: reactFlow.getViewport(),
          autosave: true,
        });
        setSaveState('Auto-saved');
      } catch {
        setSaveState('Auto-save failed');
      }
    }, 1500);
    return () => clearTimeout(timer);
  }, [nodes, edges, activeDiagram, canEdit, reactFlow]);

  const handleUndo = () => {
    if (historyPast.length === 0) return;
    const previous = historyPast[historyPast.length - 1];
    setHistoryFuture((f) => [{ nodes, edges }, ...f]);
    setHistoryPast((p) => p.slice(0, -1));
    setNodes(previous.nodes);
    setEdges(previous.edges);
  };

  const handleRedo = () => {
    if (historyFuture.length === 0) return;
    const next = historyFuture[0];
    setHistoryPast((p) => [...p, { nodes, edges }]);
    setHistoryFuture((f) => f.slice(1));
    setNodes(next.nodes);
    setEdges(next.edges);
  };

  const handleSaveVersion = async () => {
    if (!activeDiagram) return;
    const res = await api.patch(`/diagrams/${activeDiagram.id}`, {
      nodes_json: nodes,
      edges_json: edges,
      viewport_json: reactFlow.getViewport(),
      save_version: true,
      change_note: versionNote || undefined,
    });
    setActiveDiagram(res.data);
    setDiagrams((prev) => prev.map((d) => (d.id === res.data.id ? res.data : d)));
    setVersionNote('');
    setSaveState(`Saved v${res.data.current_version}`);
    setStatusMessage(`Saved snapshot v${res.data.current_version}`);
  };

  const handleCreateDiagram = async (e) => {
    e.preventDefault();
    const res = await api.post('/diagrams', {
      name: newDiagramForm.name,
      description: newDiagramForm.description || null,
      diagram_type: newDiagramForm.diagram_type,
      branch_id: newDiagramForm.branch_id || null,
      nodes_json: [],
      edges_json: [],
    });
    setShowCreateModal(false);
    setNewDiagramForm({ name: '', description: '', diagram_type: 'logical', branch_id: '' });
    setDiagrams((prev) => [res.data, ...prev]);
    autosaveSkipRef.current = true;
    hydrateDiagram(res.data);
    navigate(`/diagrams/${res.data.id}`);
  };

  const handleCreateCustomType = async (e) => {
    e.preventDefault();
    const res = await api.post('/devices/types/custom', customTypeForm);
    setCustomTypes((prev) => [...prev, res.data]);
    setShowCustomTypeModal(false);
    setCustomTypeForm({ name: '', category: 'custom', color: '#6366f1', default_ports_count: 4, description: '' });
  };

  const openVersions = async () => {
    if (!activeDiagram) return;
    const res = await api.get(`/diagrams/${activeDiagram.id}/versions`);
    setVersions(res.data);
    setShowVersionDrawer(true);
  };

  const handleRestoreVersion = async (versionNumber) => {
    if (!activeDiagram) return;
    const res = await api.post(`/diagrams/${activeDiagram.id}/versions/${versionNumber}/restore`);
    autosaveSkipRef.current = true;
    hydrateDiagram(res.data);
    setShowVersionDrawer(false);
    setStatusMessage(`Restored diagram from v${versionNumber} (now v${res.data.current_version})`);
  };

  const onDragStart = (event, payload) => {
    event.dataTransfer.setData('application/netinfrax-node', JSON.stringify(payload));
    event.dataTransfer.effectAllowed = 'move';
  };

  const onDragOver = useCallback((event) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    async (event) => {
      event.preventDefault();
      if (!canEdit || !activeDiagram) return;
      const raw = event.dataTransfer.getData('application/netinfrax-node');
      if (!raw) return;

      const payload = JSON.parse(raw);
      const position = reactFlow.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      });

      pushHistory(nodes, edges);

      if (payload.mode === 'inventory') {
        const dev = payload.device;
        const newNode = {
          id: dev.id,
          type: 'networkDevice',
          position,
          data: {
            deviceId: dev.id,
            label: dev.name,
            hostname: dev.hostname,
            deviceType: dev.device_type,
            ip: dev.management_ip,
            status: dev.status,
            isDemo: dev.is_demo,
          },
        };
        setNodes((nds) => [...nds.filter((n) => n.id !== dev.id), newNode]);
        return;
      }

      // Create an actual inventory device record behind every dropped library icon
      const meta = getDeviceMeta(payload.deviceType);
      const createdRes = await api.post('/devices', {
        name: payload.label || `${meta.label} ${nodes.length + 1}`,
        device_type: payload.deviceType,
        custom_device_type_id: payload.customTypeId || null,
        status: 'unknown',
        initial_port_count: payload.defaultPorts ?? meta.defaultPorts ?? 2,
      });
      const dev = createdRes.data;
      setInventoryDevices((prev) => [...prev, dev]);

      const newNode = {
        id: dev.id,
        type: 'networkDevice',
        position,
        data: {
          deviceId: dev.id,
          label: dev.name,
          hostname: dev.hostname,
          deviceType: dev.device_type,
          customTypeName: payload.customTypeName || null,
          color: payload.color || meta.color,
          ip: dev.management_ip,
          status: dev.status,
          isDemo: dev.is_demo,
        },
      };
      setNodes((nds) => [...nds, newNode]);
    },
    [activeDiagram, canEdit, edges, nodes, pushHistory, reactFlow, setNodes]
  );

  const onConnect = useCallback(
    async (params) => {
      if (!canEdit) return;
      setPendingConnect(params);
      setConnForm({
        connectionType: 'ethernet',
        cableType: 'Cat6A',
        speedMbps: 1000,
        label: '',
        sourcePort: '',
        targetPort: '',
        sourceInterfaceId: '',
        targetInterfaceId: '',
      });

      const srcNode = nodes.find((n) => n.id === params.source);
      const dstNode = nodes.find((n) => n.id === params.target);
      if (srcNode?.data?.deviceId) {
        api.get(`/devices/${srcNode.data.deviceId}/interfaces`).then((r) => setSourcePorts(r.data));
      } else {
        setSourcePorts([]);
      }
      if (dstNode?.data?.deviceId) {
        api.get(`/devices/${dstNode.data.deviceId}/interfaces`).then((r) => setTargetPorts(r.data));
      } else {
        setTargetPorts([]);
      }
    },
    [canEdit, nodes]
  );

  const confirmConnection = async (e) => {
    e.preventDefault();
    if (!pendingConnect) return;
    pushHistory(nodes, edges);

    const srcNode = nodes.find((n) => n.id === pendingConnect.source);
    const dstNode = nodes.find((n) => n.id === pendingConnect.target);

    let connectionId = null;
    if (srcNode?.data?.deviceId && dstNode?.data?.deviceId) {
      const res = await api.post('/connections', {
        diagram_id: activeDiagram?.id || null,
        source_device_id: srcNode.data.deviceId,
        source_interface_id: connForm.sourceInterfaceId || null,
        target_device_id: dstNode.data.deviceId,
        target_interface_id: connForm.targetInterfaceId || null,
        connection_type: connForm.connectionType,
        cable_type: connForm.cableType,
        speed_mbps: Number(connForm.speedMbps) || 1000,
        label: connForm.label || null,
      });
      connectionId = res.data.id;
    }

    const srcPortObj = sourcePorts.find((p) => p.id === connForm.sourceInterfaceId);
    const dstPortObj = targetPorts.find((p) => p.id === connForm.targetInterfaceId);

    const newEdge = {
      ...pendingConnect,
      id: `edge-${Date.now()}`,
      type: 'networkConnection',
      data: {
        connectionId,
        connectionType: connForm.connectionType,
        cableType: connForm.cableType,
        speedMbps: Number(connForm.speedMbps) || 1000,
        label: connForm.label || CONNECTION_STYLES[connForm.connectionType]?.label,
        sourcePort: srcPortObj?.port_name || connForm.sourcePort || '',
        targetPort: dstPortObj?.port_name || connForm.targetPort || '',
      },
    };
    setEdges((eds) => addEdge(newEdge, eds));
    setPendingConnect(null);
  };

  const handleAutoArrange = () => {
    pushHistory(nodes, edges);
    const arranged = autoLayoutElements(nodes, edges, 'TB');
    setNodes(arranged);
    setTimeout(() => reactFlow.fitView({ padding: 0.15 }), 50);
  };

  const handleCanvasSearch = (query) => {
    setCanvasSearch(query);
    if (!query.trim()) return;
    const match = nodes.find(
      (n) =>
        n.data?.label?.toLowerCase().includes(query.toLowerCase()) ||
        n.data?.ip?.toLowerCase().includes(query.toLowerCase()) ||
        n.data?.hostname?.toLowerCase().includes(query.toLowerCase())
    );
    if (match) {
      setSelectedNodeId(match.id);
      reactFlow.fitView({ nodes: [match], duration: 400, padding: 0.6 });
    }
  };

  const handleDeleteSelected = () => {
    if (!canEdit) return;
    if (selectedNodeId) {
      pushHistory(nodes, edges);
      setNodes((nds) => nds.filter((n) => n.id !== selectedNodeId));
      setEdges((eds) => eds.filter((e) => e.source !== selectedNodeId && e.target !== selectedNodeId));
      setSelectedNodeId(null);
    } else if (selectedEdge) {
      pushHistory(nodes, edges);
      setEdges((eds) => eds.filter((e) => e.id !== selectedEdge.id));
      setSelectedEdge(null);
    }
  };

  const toggleFullscreen = () => {
    if (!document.fullscreenElement && containerRef.current) {
      containerRef.current.requestFullscreen?.();
      setIsFullscreen(true);
    } else if (document.fullscreenElement) {
      document.exitFullscreen?.();
      setIsFullscreen(false);
    } else {
      setIsFullscreen((v) => !v);
    }
  };

  const handleExport = async (format) => {
    await exportDiagramImage(canvasRef.current, activeDiagram?.name || 'netinfrax-diagram', format);
    setStatusMessage(`Exported diagram as ${format.toUpperCase()}`);
  };

  const handleSaveNodeLabel = async (e) => {
    e.preventDefault();
    if (!editingNodeModal) return;
    pushHistory(nodes, edges);
    const { id, label, ip } = editingNodeModal;
    setNodes((nds) =>
      nds.map((n) => (n.id === id ? { ...n, data: { ...n.data, label, ip } } : n))
    );
    if (editingNodeModal.deviceId) {
      await api.patch(`/devices/${editingNodeModal.deviceId}`, {
        name: label,
        management_ip: ip || null,
      });
    }
    setEditingNodeModal(null);
  };

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedNodeId) || null,
    [nodes, selectedNodeId]
  );

  const filteredLibrary = DEVICE_CATALOG.filter((item) =>
    item.label.toLowerCase().includes(paletteSearch.toLowerCase())
  );
  const filteredInventory = inventoryDevices.filter(
    (d) =>
      d.name.toLowerCase().includes(paletteSearch.toLowerCase()) ||
      (d.management_ip || '').includes(paletteSearch)
  );

  return (
    <div
      ref={containerRef}
      className="flex h-[calc(100vh-5.5rem)] flex-col overflow-hidden rounded-xl border bg-card"
    >
      {/* Top Designer Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-card px-3 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <Select
            className="w-56 h-8 text-xs"
            value={activeDiagram?.id || ''}
            onChange={(e) => {
              const found = diagrams.find((d) => d.id === e.target.value);
              if (found) {
                autosaveSkipRef.current = true;
                hydrateDiagram(found);
                navigate(`/diagrams/${found.id}`);
              }
            }}
          >
            {diagrams.length === 0 && <option value="">No diagrams yet</option>}
            {diagrams.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.diagram_type} · v{d.current_version})
              </option>
            ))}
          </Select>

          {canEdit && (
            <Button size="sm" variant="outline" onClick={() => setShowCreateModal(true)}>
              <Plus className="h-3.5 w-3.5" />
              New Diagram
            </Button>
          )}

          {activeDiagram && canEdit && (
            <Select
              className="w-28 h-8 text-xs"
              value={activeDiagram.diagram_type}
              onChange={async (e) => {
                const res = await api.patch(`/diagrams/${activeDiagram.id}`, {
                  diagram_type: e.target.value,
                });
                setActiveDiagram(res.data);
              }}
            >
              <option value="logical">Logical</option>
              <option value="physical">Physical</option>
            </Select>
          )}

          <div className="relative">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
            <Input
              className="h-8 w-44 pl-8 text-xs"
              placeholder="Find device on canvas..."
              value={canvasSearch}
              onChange={(e) => handleCanvasSearch(e.target.value)}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {statusMessage && <Badge>{statusMessage}</Badge>}
          <span className="px-2 text-[11px] text-muted-foreground">{saveState}</span>

          {canEdit && (
            <>
              <Button size="sm" variant="outline" onClick={handleUndo} disabled={historyPast.length === 0} title="Undo">
                <Undo2 className="h-3.5 w-3.5" />
              </Button>
              <Button size="sm" variant="outline" onClick={handleRedo} disabled={historyFuture.length === 0} title="Redo">
                <Redo2 className="h-3.5 w-3.5" />
              </Button>
              <Button size="sm" variant="outline" onClick={handleAutoArrange} title="Auto-Arrange">
                <LayoutGrid className="h-3.5 w-3.5" />
                Auto-Arrange
              </Button>
              {(selectedNodeId || selectedEdge) && (
                <Button size="sm" variant="destructive" onClick={handleDeleteSelected}>
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              )}
              <Button size="sm" onClick={handleSaveVersion} disabled={!activeDiagram}>
                <Save className="h-3.5 w-3.5" />
                Save Version
              </Button>
            </>
          )}

          <Button size="sm" variant="outline" onClick={openVersions} disabled={!activeDiagram}>
            <History className="h-3.5 w-3.5" />
            Versions
          </Button>

          <div className="flex items-center rounded-md border">
            <button
              type="button"
              onClick={() => handleExport('png')}
              className="px-2 py-1 text-[11px] hover:bg-accent"
              title="Export PNG"
            >
              PNG
            </button>
            <button
              type="button"
              onClick={() => handleExport('svg')}
              className="border-l px-2 py-1 text-[11px] hover:bg-accent"
              title="Export SVG"
            >
              SVG
            </button>
            <button
              type="button"
              onClick={() => handleExport('pdf')}
              className="border-l px-2 py-1 text-[11px] hover:bg-accent"
              title="Export PDF"
            >
              PDF
            </button>
          </div>

          <Button size="sm" variant="outline" onClick={toggleFullscreen} title="Toggle Fullscreen">
            {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </Button>
        </div>
      </div>

      {/* Main Split Area: Device Library | Canvas | Device Inspector */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* Left Palette */}
        <div className="flex w-64 shrink-0 flex-col border-r bg-card/70">
          <div className="flex border-b p-1.5 gap-1">
            <button
              type="button"
              onClick={() => setPaletteTab('library')}
              className={`flex-1 rounded py-1 text-xs font-medium ${
                paletteTab === 'library' ? 'bg-primary/15 text-primary' : 'text-muted-foreground'
              }`}
            >
              Device Library
            </button>
            <button
              type="button"
              onClick={() => setPaletteTab('inventory')}
              className={`flex-1 rounded py-1 text-xs font-medium ${
                paletteTab === 'inventory' ? 'bg-primary/15 text-primary' : 'text-muted-foreground'
              }`}
            >
              Inventory ({inventoryDevices.length})
            </button>
          </div>

          <div className="p-2">
            <Input
              className="h-8 text-xs"
              placeholder="Search device types..."
              value={paletteSearch}
              onChange={(e) => setPaletteSearch(e.target.value)}
            />
          </div>

          <div className="flex-1 space-y-1.5 overflow-y-auto px-2 pb-3">
            {paletteTab === 'library' ? (
              <>
                {filteredLibrary.map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.key}
                      draggable={canEdit}
                      onDragStart={(e) =>
                        onDragStart(e, {
                          mode: 'library',
                          deviceType: item.key,
                          label: item.label,
                          defaultPorts: item.defaultPorts,
                          color: item.color,
                        })
                      }
                      className="flex cursor-grab items-center gap-2.5 rounded-lg border bg-background/60 px-2.5 py-2 text-xs hover:border-primary/50 hover:bg-accent"
                    >
                      <Icon className="h-4 w-4 shrink-0" style={{ color: item.color }} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-medium">{item.label}</p>
                        <p className="text-[10px] text-muted-foreground">{item.category}</p>
                      </div>
                    </div>
                  );
                })}

                {customTypes.length > 0 && (
                  <div className="pt-2">
                    <p className="mb-1 px-1 text-[10px] font-semibold uppercase text-muted-foreground">
                      Custom Devices
                    </p>
                    {customTypes.map((ct) => (
                      <div
                        key={ct.id}
                        draggable={canEdit}
                        onDragStart={(e) =>
                          onDragStart(e, {
                            mode: 'library',
                            deviceType: 'custom',
                            customTypeId: ct.id,
                            customTypeName: ct.name,
                            label: ct.name,
                            defaultPorts: ct.default_ports_count,
                            color: ct.color,
                          })
                        }
                        className="mb-1 flex cursor-grab items-center gap-2 rounded-lg border bg-background/60 px-2.5 py-2 text-xs hover:border-primary/50"
                      >
                        <Sparkles className="h-4 w-4 shrink-0" style={{ color: ct.color }} />
                        <span className="truncate font-medium">{ct.name}</span>
                      </div>
                    ))}
                  </div>
                )}

                {canEdit && (
                  <Button
                    size="sm"
                    variant="outline"
                    className="mt-2 w-full"
                    onClick={() => setShowCustomTypeModal(true)}
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Create Custom Device
                  </Button>
                )}
              </>
            ) : (
              filteredInventory.map((dev) => {
                const meta = getDeviceMeta(dev.device_type);
                const Icon = meta.icon;
                return (
                  <div
                    key={dev.id}
                    draggable={canEdit}
                    onDragStart={(e) => onDragStart(e, { mode: 'inventory', device: dev })}
                    className="flex cursor-grab items-center gap-2 rounded-lg border bg-background/60 px-2.5 py-2 text-xs hover:border-primary/50"
                  >
                    <Icon className="h-4 w-4 shrink-0" style={{ color: meta.color }} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{dev.name}</p>
                      <p className="truncate font-mono text-[10px] text-muted-foreground">
                        {dev.management_ip || dev.device_type}
                      </p>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Interactive Canvas */}
        <div className="relative flex-1 bg-slate-950/30" ref={canvasRef}>
          {!activeDiagram ? (
            <div className="flex h-full flex-col items-center justify-center p-6 text-center">
              <GitBranch className="mb-3 h-10 w-10 text-primary" />
              <h3 className="text-base font-semibold">Create Your First Network Diagram</h3>
              <p className="mt-1 max-w-md text-xs text-muted-foreground">
                Design physical or logical topologies with routers, switches, firewalls, fiber links,
                and real port-to-port cable mappings.
              </p>
              {canEdit && (
                <Button className="mt-4" onClick={() => setShowCreateModal(true)}>
                  <Plus className="h-4 w-4" />
                  Create Network Diagram
                </Button>
              )}
            </div>
          ) : (
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              edgeTypes={edgeTypes}
              onNodesChange={canEdit ? onNodesChange : undefined}
              onEdgesChange={canEdit ? onEdgesChange : undefined}
              onConnect={onConnect}
              onDrop={onDrop}
              onDragOver={onDragOver}
              onNodeClick={(_, node) => {
                setSelectedNodeId(node.id);
                setSelectedEdge(null);
              }}
              onNodeDoubleClick={(_, node) => {
                if (canEdit) {
                  setEditingNodeModal({
                    id: node.id,
                    deviceId: node.data.deviceId,
                    label: node.data.label || '',
                    ip: node.data.ip || '',
                  });
                }
              }}
              onEdgeClick={(_, edge) => {
                setSelectedEdge(edge);
                setSelectedNodeId(null);
              }}
              onPaneClick={() => {
                setSelectedNodeId(null);
                setSelectedEdge(null);
              }}
              fitView
              snapToGrid
              snapGrid={[16, 16]}
            >
              <Background gap={20} size={1} />
              <Controls />
              <MiniMap pannable zoomable />
            </ReactFlow>
          )}

          {/* Status Color Legend */}
          <div className="pointer-events-none absolute bottom-3 left-14 flex flex-wrap gap-2 rounded-lg border bg-card/85 px-3 py-1.5 text-[10px] backdrop-blur">
            {Object.entries(DEVICE_STATUS_STYLES).map(([key, item]) => (
              <span key={key} className="flex items-center gap-1">
                <span className={`h-2 w-2 rounded-full ${item.dotClass}`} />
                {item.label}
              </span>
            ))}
          </div>
        </div>

        {/* Right Device Inspector Panel */}
        {selectedNode && (
          <DeviceQuickPanel
            node={selectedNode}
            onClose={() => setSelectedNodeId(null)}
            onStatusUpdated={(deviceId, newStatus) => {
              setNodes((nds) =>
                nds.map((n) =>
                  n.data?.deviceId === deviceId
                    ? { ...n, data: { ...n.data, status: newStatus } }
                    : n
                )
              );
            }}
          />
        )}
      </div>

      {/* Create Diagram Modal */}
      <Modal
        open={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        title="Create Network Diagram"
        subtitle="Create a physical or logical canvas scoped to your organization or branch."
      >
        <form onSubmit={handleCreateDiagram} className="space-y-3">
          <div>
            <Label>Diagram Name</Label>
            <Input
              required
              placeholder="e.g. HQ Core Network Topology"
              value={newDiagramForm.name}
              onChange={(e) => setNewDiagramForm({ ...newDiagramForm, name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Diagram Type</Label>
              <Select
                value={newDiagramForm.diagram_type}
                onChange={(e) =>
                  setNewDiagramForm({ ...newDiagramForm, diagram_type: e.target.value })
                }
              >
                <option value="logical">Logical Diagram</option>
                <option value="physical">Physical Diagram</option>
              </Select>
            </div>
            <div>
              <Label>Branch (Optional)</Label>
              <Select
                value={newDiagramForm.branch_id}
                onChange={(e) =>
                  setNewDiagramForm({ ...newDiagramForm, branch_id: e.target.value })
                }
              >
                <option value="">Organization-wide</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </Select>
            </div>
          </div>
          <div>
            <Label>Description</Label>
            <Textarea
              placeholder="Notes for network engineers..."
              value={newDiagramForm.description}
              onChange={(e) =>
                setNewDiagramForm({ ...newDiagramForm, description: e.target.value })
              }
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setShowCreateModal(false)}>
              Cancel
            </Button>
            <Button type="submit">Create Diagram</Button>
          </div>
        </form>
      </Modal>

      {/* Connection & Port Mapping Modal */}
      <Modal
        open={Boolean(pendingConnect)}
        onClose={() => setPendingConnect(null)}
        title="Configure Link & Port Mapping"
        subtitle="Define cable medium, speed, label, and exact source/target interfaces."
      >
        <form onSubmit={confirmConnection} className="space-y-3">
          <div className="grid grid-cols-3 gap-2">
            <div>
              <Label>Link Medium</Label>
              <Select
                value={connForm.connectionType}
                onChange={(e) => setConnForm({ ...connForm, connectionType: e.target.value })}
              >
                <option value="ethernet">Ethernet</option>
                <option value="fiber">Fiber</option>
                <option value="wireless">Wireless</option>
              </Select>
            </div>
            <div>
              <Label>Cable Type</Label>
              <Input
                value={connForm.cableType}
                onChange={(e) => setConnForm({ ...connForm, cableType: e.target.value })}
                placeholder="Cat6A / OM4"
              />
            </div>
            <div>
              <Label>Speed (Mbps)</Label>
              <Select
                value={connForm.speedMbps}
                onChange={(e) => setConnForm({ ...connForm, speedMbps: Number(e.target.value) })}
              >
                <option value={100}>100 Mbps</option>
                <option value={1000}>1 Gbps</option>
                <option value={10000}>10 Gbps</option>
                <option value={25000}>25 Gbps</option>
                <option value={40000}>40 Gbps</option>
                <option value={100000}>100 Gbps</option>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Source Port</Label>
              {sourcePorts.length > 0 ? (
                <Select
                  value={connForm.sourceInterfaceId}
                  onChange={(e) => setConnForm({ ...connForm, sourceInterfaceId: e.target.value })}
                >
                  <option value="">Select port...</option>
                  {sourcePorts.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.port_name} ({p.status})
                    </option>
                  ))}
                </Select>
              ) : (
                <Input
                  placeholder="e.g. Gi0/1"
                  value={connForm.sourcePort}
                  onChange={(e) => setConnForm({ ...connForm, sourcePort: e.target.value })}
                />
              )}
            </div>
            <div>
              <Label>Target Port</Label>
              {targetPorts.length > 0 ? (
                <Select
                  value={connForm.targetInterfaceId}
                  onChange={(e) => setConnForm({ ...connForm, targetInterfaceId: e.target.value })}
                >
                  <option value="">Select port...</option>
                  {targetPorts.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.port_name} ({p.status})
                    </option>
                  ))}
                </Select>
              ) : (
                <Input
                  placeholder="e.g. Gi1/0/24"
                  value={connForm.targetPort}
                  onChange={(e) => setConnForm({ ...connForm, targetPort: e.target.value })}
                />
              )}
            </div>
          </div>

          <div>
            <Label>Connection Label</Label>
            <Input
              placeholder="e.g. Core Trunk Uplink"
              value={connForm.label}
              onChange={(e) => setConnForm({ ...connForm, label: e.target.value })}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setPendingConnect(null)}>
              Cancel
            </Button>
            <Button type="submit">Create Link</Button>
          </div>
        </form>
      </Modal>

      {/* Custom Device Type Modal */}
      <Modal
        open={showCustomTypeModal}
        onClose={() => setShowCustomTypeModal(false)}
        title="Create Custom Network Device Type"
      >
        <form onSubmit={handleCreateCustomType} className="space-y-3">
          <div>
            <Label>Device Type Name</Label>
            <Input
              required
              placeholder="e.g. SD-WAN Edge Appliance"
              value={customTypeForm.name}
              onChange={(e) => setCustomTypeForm({ ...customTypeForm, name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Accent Color</Label>
              <Input
                type="color"
                value={customTypeForm.color}
                onChange={(e) => setCustomTypeForm({ ...customTypeForm, color: e.target.value })}
              />
            </div>
            <div>
              <Label>Default Ports</Label>
              <Input
                type="number"
                min={0}
                max={96}
                value={customTypeForm.default_ports_count}
                onChange={(e) =>
                  setCustomTypeForm({
                    ...customTypeForm,
                    default_ports_count: Number(e.target.value),
                  })
                }
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setShowCustomTypeModal(false)}>
              Cancel
            </Button>
            <Button type="submit">Save Device Type</Button>
          </div>
        </form>
      </Modal>

      {/* Edit Node Quick Name / IP Modal (Double-click node) */}
      <Modal
        open={Boolean(editingNodeModal)}
        onClose={() => setEditingNodeModal(null)}
        title="Edit Device Label & IP"
      >
        {editingNodeModal && (
          <form onSubmit={handleSaveNodeLabel} className="space-y-3">
            <div>
              <Label>Device Name</Label>
              <Input
                required
                value={editingNodeModal.label}
                onChange={(e) => setEditingNodeModal({ ...editingNodeModal, label: e.target.value })}
              />
            </div>
            <div>
              <Label>Management IP</Label>
              <Input
                placeholder="10.0.0.1"
                value={editingNodeModal.ip}
                onChange={(e) => setEditingNodeModal({ ...editingNodeModal, ip: e.target.value })}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setEditingNodeModal(null)}>
                Cancel
              </Button>
              <Button type="submit">Update Node</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Diagram Version History Modal */}
      <Modal
        open={showVersionDrawer}
        onClose={() => setShowVersionDrawer(false)}
        title="Diagram Version History"
        subtitle="Inspect snapshots and restore previous network layouts."
        maxWidth="max-w-xl"
      >
        <div className="space-y-2.5">
          {versions.map((ver) => (
            <div
              key={ver.id}
              className="flex items-center justify-between rounded-lg border bg-background/60 p-3 text-xs"
            >
              <div>
                <p className="font-semibold">
                  Version v{ver.version_number}
                  {ver.version_number === activeDiagram?.current_version && (
                    <Badge className="ml-2">Current</Badge>
                  )}
                </p>
                <p className="text-muted-foreground">{ver.change_note || 'Snapshot'}</p>
                <p className="mt-0.5 text-[10px] text-muted-foreground">
                  {new Date(ver.created_at).toLocaleString()} · {ver.nodes_json.length} devices ·{' '}
                  {ver.edges_json.length} links
                </p>
              </div>
              {canEdit && ver.version_number !== activeDiagram?.current_version && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleRestoreVersion(ver.version_number)}
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Restore
                </Button>
              )}
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
}

export function DiagramDesignerPage() {
  return (
    <ReactFlowProvider>
      <DiagramWorkspace />
    </ReactFlowProvider>
  );
}

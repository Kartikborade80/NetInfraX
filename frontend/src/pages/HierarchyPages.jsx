import { useCallback, useEffect, useState } from 'react';
import { Building2, FlaskConical, Globe, Layers, MapPin, Plus, Trash2 } from 'lucide-react';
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

export function OrganizationManagementPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('org:write'));
  const fetchMe = useAuthStore((s) => s.fetchMe);
  const [org, setOrg] = useState(null);
  const [tree, setTree] = useState([]);
  const [form, setForm] = useState({});
  const [saved, setSaved] = useState('');

  useEffect(() => {
    Promise.all([api.get('/organizations/current'), api.get('/hierarchy/tree')]).then(
      ([orgRes, treeRes]) => {
        setOrg(orgRes.data);
        setForm({
          name: orgRes.data.name || '',
          industry: orgRes.data.industry || '',
          domain: orgRes.data.domain || '',
          contact_email: orgRes.data.contact_email || '',
          phone: orgRes.data.phone || '',
          address: orgRes.data.address || '',
        });
        setTree(treeRes.data.branches || []);
      }
    );
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await api.patch('/organizations/current', form);
    setOrg(res.data);
    await fetchMe();
    setSaved('Organization profile saved');
  };

  if (!org) return <p className="text-sm text-muted-foreground">Loading organization...</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Organization Management</h1>
          <p className="text-xs text-muted-foreground">
            Manage workspace identity, tenant profile, and structural footprint.
          </p>
        </div>
        <Badge variant={org.environment_mode === 'lab' ? 'destructive' : 'default'}>
          {org.environment_mode === 'lab' ? 'ISOLATED LAB / DEMO' : 'PRODUCTION'}
        </Badge>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-primary" />
              Organization Profile
            </CardTitle>
          </CardHeader>
          <CardContent>
            {saved && <p className="mb-3 text-xs text-emerald-400">{saved}</p>}
            <form onSubmit={handleSave} className="space-y-3">
              <div>
                <Label>Organization Name</Label>
                <Input
                  disabled={!canWrite}
                  value={form.name || ''}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <Label>Industry</Label>
                  <Input
                    disabled={!canWrite}
                    value={form.industry || ''}
                    onChange={(e) => setForm({ ...form, industry: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Primary Domain</Label>
                  <Input
                    disabled={!canWrite}
                    value={form.domain || ''}
                    onChange={(e) => setForm({ ...form, domain: e.target.value })}
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <Label>Contact Email</Label>
                  <Input
                    disabled={!canWrite}
                    value={form.contact_email || ''}
                    onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Phone</Label>
                  <Input
                    disabled={!canWrite}
                    value={form.phone || ''}
                    onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <Label>Headquarters Address</Label>
                <Textarea
                  disabled={!canWrite}
                  value={form.address || ''}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                />
              </div>
              {canWrite && <Button type="submit">Save Organization Profile</Button>}
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Hierarchy Explorer (Branch → Building → Floor → Dept/Lab)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {tree.length === 0 ? (
              <p className="text-muted-foreground">
                No branches configured yet. Create branches, buildings, floors, and departments from
                the sidebar.
              </p>
            ) : (
              tree.map((branch) => (
                <div key={branch.id} className="rounded-lg border bg-background/50 p-3">
                  <p className="font-semibold">
                    {branch.name} ({branch.code}) · {branch.device_count} devices
                  </p>
                  <div className="mt-2 space-y-1.5 pl-3 border-l">
                    {branch.buildings.map((bld) => (
                      <div key={bld.id}>
                        <p className="font-medium text-primary">
                          {bld.name} ({bld.code})
                        </p>
                        {bld.floors.map((fl) => (
                          <div key={fl.id} className="pl-3 text-muted-foreground">
                            <span>
                              Floor {fl.floor_number}: {fl.name}
                            </span>
                            {fl.departments.length > 0 && (
                              <span className="ml-2 text-[11px]">
                                [{fl.departments.map((d) => d.name).join(', ')}]
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function BranchManagementPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('hierarchy:write'));
  const [branches, setBranches] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: '', code: '', city: '', country: '', timezone: 'UTC', description: '' });

  const load = useCallback(() => api.get('/hierarchy/branches').then((r) => setBranches(r.data)), []);
  useEffect(() => {
    load();
  }, [load]);

  const create = async (e) => {
    e.preventDefault();
    await api.post('/hierarchy/branches', form);
    setOpen(false);
    setForm({ name: '', code: '', city: '', country: '', timezone: 'UTC', description: '' });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Branch Management</h1>
          <p className="text-xs text-muted-foreground">Manage campuses, regional offices, and sites.</p>
        </div>
        {canWrite && (
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Branch
          </Button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {branches.map((b) => (
          <Card key={b.id}>
            <CardHeader className="flex flex-row items-start justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-primary" />
                  {b.name}
                </CardTitle>
                <p className="mt-1 font-mono text-xs text-muted-foreground">Code: {b.code}</p>
              </div>
              {canWrite && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.delete(`/hierarchy/branches/${b.id}`);
                    load();
                  }}
                  className="rounded p-1 text-muted-foreground hover:text-red-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground space-y-1">
              <p>{[b.city, b.state, b.country].filter(Boolean).join(', ') || 'Location not specified'}</p>
              <p>Timezone: {b.timezone}</p>
              {b.description && <p className="pt-1">{b.description}</p>}
            </CardContent>
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Branch">
        <form onSubmit={create} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Branch Name</Label>
              <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Branch Code</Label>
              <Input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>City</Label>
              <Input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
            </div>
            <div>
              <Label>Country</Label>
              <Input value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Description</Label>
            <Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Branch</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function BuildingManagementPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('hierarchy:write'));
  const [branches, setBranches] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ branch_id: '', name: '', code: '', total_floors: 1, address: '' });

  const load = useCallback(async () => {
    const [bRes, bldRes] = await Promise.all([
      api.get('/hierarchy/branches'),
      api.get('/hierarchy/buildings'),
    ]);
    setBranches(bRes.data);
    setBuildings(bldRes.data);
    if (bRes.data.length > 0 && !form.branch_id) {
      setForm((f) => ({ ...f, branch_id: bRes.data[0].id }));
    }
  }, [form.branch_id]);

  useEffect(() => {
    load();
  }, [load]);

  const branchName = (id) => branches.find((b) => b.id === id)?.name || 'Unknown Branch';

  const create = async (e) => {
    e.preventDefault();
    await api.post('/hierarchy/buildings', { ...form, total_floors: Number(form.total_floors) });
    setOpen(false);
    setForm((f) => ({ ...f, name: '', code: '', total_floors: 1, address: '' }));
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Building Management</h1>
          <p className="text-xs text-muted-foreground">Manage physical buildings inside organization branches.</p>
        </div>
        {canWrite && (
          <Button onClick={() => setOpen(true)} disabled={branches.length === 0}>
            <Plus className="h-4 w-4" />
            Add Building
          </Button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {buildings.map((bld) => (
          <Card key={bld.id}>
            <CardHeader className="flex flex-row items-start justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-primary" />
                  {bld.name}
                </CardTitle>
                <p className="mt-1 text-xs text-muted-foreground">
                  {branchName(bld.branch_id)} · {bld.code}
                </p>
              </div>
              {canWrite && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.delete(`/hierarchy/buildings/${bld.id}`);
                    load();
                  }}
                  className="rounded p-1 text-muted-foreground hover:text-red-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              <p>Total Floors: {bld.total_floors}</p>
              {bld.address && <p className="mt-1">{bld.address}</p>}
            </CardContent>
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Building">
        <form onSubmit={create} className="space-y-3">
          <div>
            <Label>Parent Branch</Label>
            <Select required value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Building Name</Label>
              <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Code</Label>
              <Input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Total Floors</Label>
            <Input type="number" min={1} value={form.total_floors} onChange={(e) => setForm({ ...form, total_floors: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Building</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function FloorManagementPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('hierarchy:write'));
  const [buildings, setBuildings] = useState([]);
  const [floors, setFloors] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ building_id: '', floor_number: 1, name: '', description: '' });

  const load = useCallback(async () => {
    const [bRes, flRes] = await Promise.all([
      api.get('/hierarchy/buildings'),
      api.get('/hierarchy/floors'),
    ]);
    setBuildings(bRes.data);
    setFloors(flRes.data);
    if (bRes.data.length > 0 && !form.building_id) {
      setForm((f) => ({ ...f, building_id: bRes.data[0].id }));
    }
  }, [form.building_id]);

  useEffect(() => {
    load();
  }, [load]);

  const bldName = (id) => buildings.find((b) => b.id === id)?.name || 'Building';

  const create = async (e) => {
    e.preventDefault();
    await api.post('/hierarchy/floors', { ...form, floor_number: Number(form.floor_number) });
    setOpen(false);
    setForm((f) => ({ ...f, name: '', floor_number: 1, description: '' }));
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Floor Management</h1>
          <p className="text-xs text-muted-foreground">Organize building floors and wiring closet levels.</p>
        </div>
        {canWrite && (
          <Button onClick={() => setOpen(true)} disabled={buildings.length === 0}>
            <Plus className="h-4 w-4" />
            Add Floor
          </Button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {floors.map((fl) => (
          <Card key={fl.id}>
            <CardHeader className="flex flex-row items-start justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-primary" />
                  {fl.name}
                </CardTitle>
                <p className="mt-1 text-xs text-muted-foreground">
                  {bldName(fl.building_id)} · Level {fl.floor_number}
                </p>
              </div>
              {canWrite && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.delete(`/hierarchy/floors/${fl.id}`);
                    load();
                  }}
                  className="rounded p-1 text-muted-foreground hover:text-red-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </CardHeader>
            {fl.description && (
              <CardContent className="text-xs text-muted-foreground">{fl.description}</CardContent>
            )}
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Floor">
        <form onSubmit={create} className="space-y-3">
          <div>
            <Label>Building</Label>
            <Select required value={form.building_id} onChange={(e) => setForm({ ...form, building_id: e.target.value })}>
              {buildings.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Floor Number</Label>
              <Input type="number" required value={form.floor_number} onChange={(e) => setForm({ ...form, floor_number: e.target.value })} />
            </div>
            <div>
              <Label>Floor Name</Label>
              <Input required placeholder="1st Floor" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create Floor</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export function DepartmentManagementPage() {
  const canWrite = useAuthStore((s) => s.hasPermission('hierarchy:write'));
  const [departments, setDepartments] = useState([]);
  const [floors, setFloors] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    floor_id: '',
    name: '',
    code: '',
    location_type: 'department',
    head_name: '',
    description: '',
  });

  const load = useCallback(async () => {
    const [dRes, flRes] = await Promise.all([
      api.get('/hierarchy/departments'),
      api.get('/hierarchy/floors'),
    ]);
    setDepartments(dRes.data);
    setFloors(flRes.data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const create = async (e) => {
    e.preventDefault();
    await api.post('/hierarchy/departments', { ...form, floor_id: form.floor_id || null });
    setOpen(false);
    setForm({ floor_id: '', name: '', code: '', location_type: 'department', head_name: '', description: '' });
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Departments, Labs &amp; Server Rooms</h1>
          <p className="text-xs text-muted-foreground">
            Manage departments, computer laboratories, server rooms, and data centers.
          </p>
        </div>
        {canWrite && (
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Add Location / Dept
          </Button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {departments.map((d) => (
          <Card key={d.id}>
            <CardHeader className="flex flex-row items-start justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-primary" />
                  {d.name}
                </CardTitle>
                <div className="mt-1.5 flex items-center gap-2">
                  <Badge variant="secondary">{d.location_type.replace('_', ' ')}</Badge>
                  <span className="font-mono text-xs text-muted-foreground">{d.code}</span>
                </div>
              </div>
              {canWrite && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.delete(`/hierarchy/departments/${d.id}`);
                    load();
                  }}
                  className="rounded p-1 text-muted-foreground hover:text-red-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              )}
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {d.head_name && <p>Lead: {d.head_name}</p>}
              {d.description && <p className="mt-1">{d.description}</p>}
            </CardContent>
          </Card>
        ))}
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Create Department / Room">
        <form onSubmit={create} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Name</Label>
              <Input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Code</Label>
              <Input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label>Room / Facility Type</Label>
              <Select value={form.location_type} onChange={(e) => setForm({ ...form, location_type: e.target.value })}>
                <option value="department">Department</option>
                <option value="computer_lab">Computer Laboratory</option>
                <option value="server_room">Server Room</option>
                <option value="data_center">Data Center</option>
              </Select>
            </div>
            <div>
              <Label>Floor (Optional)</Label>
              <Select value={form.floor_id} onChange={(e) => setForm({ ...form, floor_id: e.target.value })}>
                <option value="">Unassigned</option>
                {floors.map((fl) => (
                  <option key={fl.id} value={fl.id}>{fl.name}</option>
                ))}
              </Select>
            </div>
          </div>
          <div>
            <Label>Lead / Coordinator</Label>
            <Input value={form.head_name} onChange={(e) => setForm({ ...form, head_name: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit">Create</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

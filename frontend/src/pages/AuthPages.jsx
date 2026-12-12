import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FlaskConical, Network, ShieldCheck } from 'lucide-react';
import { api } from '@/api/client';
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Select } from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

export function LoginPage() {
  const navigate = useNavigate();
  const setAuthPayload = useAuthStore((s) => s.setAuthPayload);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mfaToken, setMfaToken] = useState(null);
  const [mfaCode, setMfaCode] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/login', { email, password });
      if (res.data.mfa_required) {
        setMfaToken(res.data.mfa_token);
      } else {
        setAuthPayload(res.data);
        navigate('/dashboard');
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Sign in failed');
    } finally {
      setLoading(false);
    }
  };

  const handleMfaVerify = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/mfa/verify', { mfa_token: mfaToken, code: mfaCode });
      setAuthPayload(res.data);
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid authenticator code');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 flex h-11 w-11 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <Network className="h-6 w-6" />
          </div>
          <CardTitle className="text-xl">Sign in to NetInfraX</CardTitle>
          <CardDescription>
            Access your organization&apos;s network infrastructure workspace
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="mb-4 rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {error}
            </div>
          )}

          {!mfaToken ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <Label>Work Email</Label>
                <Input
                  type="email"
                  required
                  placeholder="engineer@company.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div>
                <Label>Password</Label>
                <Input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <Button className="w-full" disabled={loading}>
                {loading ? 'Signing in...' : 'Sign In'}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleMfaVerify} className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Enter the 6-digit verification code from your authenticator app.
              </p>
              <div>
                <Label>Authenticator Code</Label>
                <Input
                  required
                  maxLength={6}
                  placeholder="123456"
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                />
              </div>
              <Button className="w-full" disabled={loading}>
                {loading ? 'Verifying...' : 'Verify MFA & Sign In'}
              </Button>
            </form>
          )}

          <p className="mt-5 text-center text-xs text-muted-foreground">
            New organization?{' '}
            <Link to="/register" className="font-medium text-primary hover:underline">
              Create Workspace
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

export function RegisterOrganizationPage() {
  const navigate = useNavigate();
  const setAuthPayload = useAuthStore((s) => s.setAuthPayload);
  const [form, setForm] = useState({
    organization_name: '',
    industry: 'IT & Enterprise',
    domain: '',
    admin_full_name: '',
    admin_email: '',
    password: '',
    environment_mode: 'production',
    seed_lab_topology: false,
  });
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/register-organization', form);
      setAuthPayload(res.data);
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.detail || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-lg">
        <CardHeader>
          <CardTitle className="text-xl">Register Organization Workspace</CardTitle>
          <CardDescription>
            Each organization receives an isolated tenant workspace with Role-Based Access Control.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="mb-4 rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Organization Name</Label>
                <Input
                  required
                  placeholder="Acme Global Networks"
                  value={form.organization_name}
                  onChange={(e) => setForm({ ...form, organization_name: e.target.value })}
                />
              </div>
              <div>
                <Label>Industry</Label>
                <Input
                  placeholder="University / Hospital / ISP"
                  value={form.industry}
                  onChange={(e) => setForm({ ...form, industry: e.target.value })}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Administrator Name</Label>
                <Input
                  required
                  placeholder="Alex Rivera"
                  value={form.admin_full_name}
                  onChange={(e) => setForm({ ...form, admin_full_name: e.target.value })}
                />
              </div>
              <div>
                <Label>Administrator Email</Label>
                <Input
                  type="email"
                  required
                  placeholder="admin@organization.com"
                  value={form.admin_email}
                  onChange={(e) => setForm({ ...form, admin_email: e.target.value })}
                />
              </div>
            </div>

            <div>
              <Label>Password (min 8 characters)</Label>
              <Input
                type="password"
                required
                minLength={8}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>

            <div className="rounded-lg border bg-background/60 p-3 space-y-2">
              <Label>Workspace Mode</Label>
              <Select
                value={form.environment_mode}
                onChange={(e) =>
                  setForm({
                    ...form,
                    environment_mode: e.target.value,
                    seed_lab_topology: e.target.value === 'lab' ? form.seed_lab_topology : false,
                  })
                }
              >
                <option value="production">Production Environment (Clean empty inventory)</option>
                <option value="lab">Isolated Lab / Sandbox Mode (Testing &amp; Training)</option>
              </Select>

              {form.environment_mode === 'lab' ? (
                <label className="flex items-start gap-2 pt-1 text-xs text-amber-400">
                  <input
                    type="checkbox"
                    checked={form.seed_lab_topology}
                    onChange={(e) => setForm({ ...form, seed_lab_topology: e.target.checked })}
                    className="mt-0.5"
                  />
                  <span>
                    <FlaskConical className="mr-1 inline h-3.5 w-3.5" />
                    Seed clearly labeled Isolated Lab/Demo topology (4 lab devices &amp; 1 sample diagram)
                  </span>
                </label>
              ) : (
                <p className="flex items-center gap-1.5 text-[11px] text-emerald-400">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Production mode starts with zero dummy data.
                </p>
              )}
            </div>

            <Button className="w-full" disabled={loading}>
              {loading ? 'Provisioning Workspace...' : 'Create Organization'}
            </Button>
          </form>

          <p className="mt-4 text-center text-xs text-muted-foreground">
            Already registered?{' '}
            <Link to="/login" className="font-medium text-primary hover:underline">
              Sign In
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

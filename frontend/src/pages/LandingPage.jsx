import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bot,
  Lock,
  Network,
  Radar,
  Server,
  ShieldCheck,
} from 'lucide-react';
import { Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui/primitives';
import { useAuthStore } from '@/stores/authStore';

export function LandingPage() {
  const user = useAuthStore((s) => s.user);

  const pillars = [
    {
      icon: Network,
      title: 'Interactive Diagram Designer',
      desc: 'Packet Tracer–style React Flow canvas with physical/logical views, port mapping, versioning, and PDF/PNG/SVG export.',
    },
    {
      icon: Server,
      title: 'Centralized Device & Port Inventory',
      desc: 'Track routers, switches, firewalls, and servers across branches, buildings, floors, labs, and server rooms.',
    },
    {
      icon: Radar,
      title: 'Local Collector & Auto Discovery',
      desc: 'Outbound-encrypted branch collectors using SNMPv3, LLDP, CDP, and SSH without exposing devices to the internet.',
    },
    {
      icon: Activity,
      title: 'Real-Time Monitoring & Alerts',
      desc: 'Live CPU, memory, interface traffic, availability SLA, and escalation into trackable incident tickets.',
    },
    {
      icon: Bot,
      title: 'AI Network Assistant & Digital Twin',
      desc: 'Grounded RAG insights over real topology and configs plus What-If impact estimation before maintenance.',
    },
    {
      icon: ShieldCheck,
      title: 'Zero-Trust RBAC & Audit Trail',
      desc: 'Multi-tenant organization isolation, TOTP MFA, encrypted secrets, change approval gates, and immutable logs.',
    },
  ];

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b bg-card/60 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Network className="h-5 w-5" />
            </div>
            <span className="text-lg font-bold tracking-tight">NetInfraX</span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link to="/dashboard">
                <Button>
                  Go to Dashboard
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="ghost">Sign In</Button>
                </Link>
                <Link to="/register">
                  <Button>Register Organization</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-16">
        <div className="mx-auto max-w-3xl text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
            <Lock className="h-3.5 w-3.5" />
            Enterprise Network Infrastructure Platform
          </div>
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">
            Design, Document, Monitor &amp; Troubleshoot Your Entire Network
          </h1>
          <p className="mt-4 text-base text-muted-foreground">
            Give every network engineer instant visibility from physical cables and switch ports to
            live topology, encrypted configurations, and multi-branch infrastructure.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link to="/register">
              <Button size="lg">
                Create Organization Workspace
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/login">
              <Button size="lg" variant="outline">
                Engineer Sign In
              </Button>
            </Link>
          </div>
        </div>

        <div className="mt-16 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {pillars.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.title} className="bg-card/70">
                <CardHeader>
                  <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-primary/15 text-primary">
                    <Icon className="h-5 w-5" />
                  </div>
                  <CardTitle>{item.title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs leading-relaxed text-muted-foreground">{item.desc}</p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </main>
    </div>
  );
}

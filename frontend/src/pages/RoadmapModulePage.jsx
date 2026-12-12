import { Link } from 'react-router-dom';
import { Layers } from 'lucide-react';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui/primitives';

export function RoadmapModulePage({ title, phase, description }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
          <p className="text-xs text-muted-foreground">{description}</p>
        </div>
        <Badge>{phase}</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-primary" />
            Scheduled Module Integration ({phase})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-xs text-muted-foreground">
          <p>
            NetInfraX is being built incrementally by roadmap phase so that no simulated or
            placeholder metrics are ever displayed as live network telemetry. This module activates
            in <strong>{phase}</strong> with dedicated PostgreSQL models, backend APIs, and collector
            integration.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link to="/diagrams">
              <Button size="sm">Open Diagram Designer</Button>
            </Link>
            <Link to="/devices">
              <Button size="sm" variant="outline">
                View Device Inventory
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

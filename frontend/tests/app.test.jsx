import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '@/App';
import { useAuthStore } from '@/stores/authStore';
import { DEVICE_CATALOG, DEVICE_STATUS_STYLES } from '@/utils/deviceCatalog';
import { autoLayoutElements } from '@/utils/diagramExport';

describe('NetInfraX Frontend Phase 1-2 Core', () => {
  beforeEach(() => {
    localStorage.clear();
    useAuthStore.setState({
      user: null,
      accessToken: null,
      refreshToken: null,
      theme: 'dark',
    });
  });

  it('includes all 20 required network device library types and 5 status color mappings', () => {
    expect(DEVICE_CATALOG.length).toBe(20);
    expect(Object.keys(DEVICE_STATUS_STYLES)).toEqual([
      'online',
      'offline',
      'warning',
      'unknown',
      'maintenance',
    ]);
  });

  it('renders Landing Page and redirects unauthenticated dashboard visits to Login', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(screen.getByText(/Design, Document, Monitor/i)).toBeInTheDocument();

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(screen.getByText(/Sign in to NetInfraX/i)).toBeInTheDocument();
  });

  it('computes non-overlapping auto-layout positions via dagre', () => {
    const nodes = [
      { id: 'r1', position: { x: 0, y: 0 }, data: { label: 'Router' } },
      { id: 's1', position: { x: 0, y: 0 }, data: { label: 'Switch' } },
    ];
    const edges = [{ id: 'e1', source: 'r1', target: 's1' }];
    const laidOut = autoLayoutElements(nodes, edges, 'TB');
    expect(laidOut).toHaveLength(2);
    expect(laidOut[0].position.y).not.toBe(laidOut[1].position.y);
  });

  it('enforces RBAC permission checks on authStore', () => {
    useAuthStore.getState().setAuthPayload({
      access_token: 'tok',
      user: {
        email: 'ro@org.com',
        full_name: 'Viewer',
        role: { name: 'read_only', permissions: ['devices:read', 'diagrams:read'] },
      },
    });
    expect(useAuthStore.getState().hasPermission('devices:read')).toBe(true);
    expect(useAuthStore.getState().hasPermission('devices:write')).toBe(false);
  });

  it('redirects unauthenticated Phase 3 through 7 routes to Login', () => {
    for (const route of [
      '/racks',
      '/assets',
      '/ipam',
      '/vlans',
      '/collectors',
      '/discovery',
      '/troubleshooting',
      '/ssh-terminal',
      '/monitoring',
      '/alerts',
      '/incidents',
      '/backups',
      '/change-management',
      '/ai-assistant',
      '/digital-twin',
      '/reports',
    ]) {
      const { unmount } = render(
        <MemoryRouter initialEntries={[route]}>
          <AppRoutes />
        </MemoryRouter>
      );
      expect(screen.getByText(/Sign in to NetInfraX/i)).toBeInTheDocument();
      unmount();
    }
  });
});

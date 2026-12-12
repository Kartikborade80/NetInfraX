import { expect, test } from '@playwright/test';

const AUTH_ROUTES = [
  { path: '/dashboard', heading: /Infrastructure Overview/i },
  { path: '/organizations', heading: /Organization Management/i },
  { path: '/branches', heading: /Branch Management/i },
  { path: '/buildings', heading: /Building Management/i },
  { path: '/floors', heading: /Floor Management/i },
  { path: '/departments', heading: /Departments, Labs & Server Rooms/i },
  { path: '/diagrams', heading: /Lab Core Router/i },
  { path: '/topology', heading: /Network Topology Viewer/i },
  { path: '/devices', heading: /Network Device Inventory/i },
  { path: '/ports-cables', heading: /Port and Cable Management/i },
  { path: '/racks', heading: /Graphical Network Rack Management/i },
  { path: '/assets', heading: /Network Asset Management/i },
  { path: '/ipam', heading: /IP Address Management \(IPAM\)/i },
  { path: '/vlans', heading: /VLAN Management/i },
  { path: '/discovery', heading: /Automatic Network Discovery/i },
  { path: '/collectors', heading: /Local Network Collector Management/i },
  { path: '/monitoring', heading: /Live Network Monitoring/i },
  { path: '/troubleshooting', heading: /Network Troubleshooting Tools/i },
  { path: '/ssh-terminal', heading: /Secure Browser SSH Terminal/i },
  { path: '/backups', heading: /Configuration Backup & Recovery/i },
  { path: '/change-management', heading: /Configuration Change Management/i },
  { path: '/alerts', heading: /Alerts & Notifications/i },
  { path: '/incidents', heading: /Incident Management/i },
  { path: '/ai-assistant', heading: /AI Network Assistant/i },
  { path: '/digital-twin', heading: /Network Digital Twin & What-If Analysis/i },
  { path: '/reports', heading: /Reports & Documentation/i },
  { path: '/users', heading: /User Management/i },
  { path: '/roles', heading: /Roles & Permissions/i },
  { path: '/audit-logs', heading: /Audit Logs/i },
  { path: '/settings', heading: /Application Settings/i },
  { path: '/profile', heading: /User Profile & Security/i },
  { path: '/help', heading: /Help & Documentation/i },
];

test.describe('NetInfraX Enterprise E2E Suite', () => {
  test('registers isolated lab workspace, verifies all application pages, forms, and interactive features', async ({
    page,
  }) => {
    const pageErrors = [];
    const serverErrors = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));
    page.on('response', (res) => {
      if (res.status() >= 500) {
        serverErrors.push(`${res.status()} ${res.url()}`);
      }
    });

    const email = `e2e-${Date.now()}@example.com`;

    await page.goto('/');
    await expect(page.getByText(/Design, Document, Monitor/i)).toBeVisible();

    await page.goto('/login');
    await expect(page.getByText(/Sign in to NetInfraX/i)).toBeVisible();

    await page.goto('/register');
    await page.getByPlaceholder('Acme Global Networks').fill('E2E Campus Lab');
    await page.getByPlaceholder('Alex Rivera').fill('E2E Admin');
    await page.getByPlaceholder('admin@organization.com').fill(email);
    await page.locator('input[type="password"]').fill('StrongPassword!123');
    await page.locator('select').selectOption('lab');
    await page.locator('input[type="checkbox"]').check();
    await page.getByRole('button', { name: /Create Organization/i }).click();

    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.getByText(/ISOLATED LAB \/ DEMO MODE/i)).toBeVisible();

    // Test theme switcher & sidebar search filter
    await page.getByTitle(/Switch to light mode/i).click();
    await page.getByTitle(/Switch to dark mode/i).click();
    await page.getByPlaceholder('Filter modules...').fill('Digital Twin');
    await expect(page.getByRole('link', { name: 'Digital Twin' })).toBeVisible();
    await page.getByPlaceholder('Filter modules...').fill('');

    // Traverse all implemented authenticated routes
    for (const route of AUTH_ROUTES) {
      await page.goto(route.path);
      await expect(page.getByText(route.heading).first()).toBeVisible({ timeout: 10000 });
    }

    // Open device detail tabs cleanly
    await page.goto('/devices');
    await page.getByRole('link', { name: /Lab Core Router/i }).first().click();
    await expect(page).toHaveURL(/\/devices\/.+/);
    for (const tabName of ['Overview', 'Interfaces and Ports', 'Running Configuration', 'Audit Logs']) {
      await page.getByRole('button', { name: tabName, exact: true }).click();
    }

    // Interactive IPAM subnet creation form
    await page.goto('/ipam');
    await page.getByRole('button', { name: /Add Subnet/i }).click();
    await page.getByPlaceholder('Campus Lab 101').fill('E2E Test Subnet');
    await page.getByPlaceholder('10.20.0.0/24 or 2001:db8::/64').fill('10.251.0.0/24');
    await page.getByRole('button', { name: /Create Subnet/i }).click();
    await expect(page.getByText('10.251.0.0/24')).toBeVisible();

    // Interactive AI Assistant query
    await page.goto('/ai-assistant');
    await page.getByRole('button', { name: 'Which switches are connected to the main router?' }).click();
    await expect(page.getByText(/NetInfraX AI/i).first()).toBeVisible({ timeout: 10000 });

    // Interactive Digital Twin What-If simulation
    await page.goto('/digital-twin');
    await page.locator('input[type="checkbox"]').first().check();
    await page.getByRole('button', { name: /Run What-If Simulation/i }).click();
    await expect(page.getByText(/Estimated/i).first()).toBeVisible({ timeout: 10000 });

    // Interactive Report generation
    await page.goto('/reports');
    await page.getByRole('button', { name: /Generate Report/i }).click();
    await expect(page.getByText(/Generated Reports \(1\)/i)).toBeVisible({
      timeout: 10000,
    });

    // Role route guard & 404 handling
    await page.goto('/super-admin');
    await expect(page).toHaveURL(/\/dashboard/);

    await page.goto('/non-existent-module-check');
    await expect(page.getByRole('heading', { name: '404' })).toBeVisible();

    expect(pageErrors).toEqual([]);
    expect(serverErrors).toEqual([]);
  });
});

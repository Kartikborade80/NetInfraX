import {
  Activity,
  AlertTriangle,
  Archive,
  Bot,
  Boxes,
  Building2,
  Cable,
  Cpu,
  FileText,
  GitBranch,
  Globe,
  HelpCircle,
  History,
  Layers,
  LayoutDashboard,
  MapPin,
  Network,
  Radar,
  Server,
  Settings,
  Shield,
  ShieldCheck,
  Terminal,
  Ticket,
  User,
  Users,
  Wrench,
} from 'lucide-react';

export const SIDEBAR_SECTIONS = [
  {
    title: 'Overview',
    items: [
      { label: 'Main Dashboard', to: '/dashboard', icon: LayoutDashboard },
      { label: 'Super Admin', to: '/super-admin', icon: ShieldCheck, role: 'super_admin' },
    ],
  },
  {
    title: 'Organization & Locations',
    items: [
      { label: 'Organizations', to: '/organizations', icon: Globe },
      { label: 'Branches', to: '/branches', icon: MapPin },
      { label: 'Buildings', to: '/buildings', icon: Building2 },
      { label: 'Floors', to: '/floors', icon: Layers },
      { label: 'Departments & Labs', to: '/departments', icon: Boxes },
    ],
  },
  {
    title: 'Topology & Design',
    items: [
      { label: 'Diagram Designer', to: '/diagrams', icon: Network },
      { label: 'Topology Viewer', to: '/topology', icon: GitBranch },
      { label: 'Ports & Cables', to: '/ports-cables', icon: Cable },
    ],
  },
  {
    title: 'Infrastructure & IPAM',
    items: [
      { label: 'Device Inventory', to: '/devices', icon: Server },
      { label: 'Network Racks', to: '/racks', icon: Boxes },
      { label: 'Asset Management', to: '/assets', icon: Archive },
      { label: 'IP Address Mgmt', to: '/ipam', icon: Globe },
      { label: 'VLAN Management', to: '/vlans', icon: Layers },
    ],
  },
  {
    title: 'Discovery & Operations',
    items: [
      { label: 'Auto Discovery', to: '/discovery', icon: Radar },
      { label: 'Local Collectors', to: '/collectors', icon: Cpu },
      { label: 'Live Monitoring', to: '/monitoring', icon: Activity },
      { label: 'Troubleshooting', to: '/troubleshooting', icon: Wrench },
      { label: 'SSH Terminal', to: '/ssh-terminal', icon: Terminal },
    ],
  },
  {
    title: 'Governance & Incidents',
    items: [
      { label: 'Config Backups', to: '/backups', icon: Archive },
      { label: 'Change Management', to: '/change-management', icon: GitBranch },
      { label: 'Alerts', to: '/alerts', icon: AlertTriangle },
      { label: 'Incidents', to: '/incidents', icon: Ticket },
      { label: 'Audit Logs', to: '/audit-logs', icon: History },
    ],
  },
  {
    title: 'Intelligence & Reports',
    items: [
      { label: 'AI Assistant', to: '/ai-assistant', icon: Bot },
      { label: 'Digital Twin', to: '/digital-twin', icon: Cpu },
      { label: 'Reports & Docs', to: '/reports', icon: FileText },
    ],
  },
  {
    title: 'Administration',
    items: [
      { label: 'User Management', to: '/users', icon: Users },
      { label: 'Roles & Permissions', to: '/roles', icon: Shield },
      { label: 'Settings', to: '/settings', icon: Settings },
      { label: 'User Profile', to: '/profile', icon: User },
      { label: 'Help & Docs', to: '/help', icon: HelpCircle },
    ],
  },
];

import {
  Camera,
  Cloud,
  Cpu,
  Globe,
  HardDrive,
  Laptop,
  Monitor,
  Network,
  Printer,
  Radio,
  Router,
  Server,
  Shield,
  Sliders,
  Split,
  Wifi,
  Box,
} from 'lucide-react';

export const DEVICE_CATALOG = [
  { key: 'router', label: 'Router', category: 'Routing', color: '#3b82f6', defaultPorts: 4, icon: Router },
  { key: 'switch', label: 'Switch', category: 'Switching', color: '#06b6d4', defaultPorts: 24, icon: Network },
  { key: 'l2_switch', label: 'Layer 2 Switch', category: 'Switching', color: '#0ea5e9', defaultPorts: 24, icon: Network },
  { key: 'l3_switch', label: 'Layer 3 Switch', category: 'Switching', color: '#6366f1', defaultPorts: 24, icon: Split },
  { key: 'firewall', label: 'Firewall', category: 'Security', color: '#ef4444', defaultPorts: 8, icon: Shield },
  { key: 'server', label: 'Server', category: 'Compute', color: '#10b981', defaultPorts: 2, icon: Server },
  { key: 'computer', label: 'Computer', category: 'Endpoint', color: '#64748b', defaultPorts: 1, icon: Monitor },
  { key: 'laptop', label: 'Laptop', category: 'Endpoint', color: '#94a3b8', defaultPorts: 1, icon: Laptop },
  { key: 'wireless_ap', label: 'Wireless Access Point', category: 'Wireless', color: '#14b8a6', defaultPorts: 1, icon: Wifi },
  { key: 'wireless_controller', label: 'Wireless Controller', category: 'Wireless', color: '#0d9488', defaultPorts: 4, icon: Radio },
  { key: 'cctv_camera', label: 'CCTV Camera', category: 'IoT & Security', color: '#f97316', defaultPorts: 1, icon: Camera },
  { key: 'network_printer', label: 'Network Printer', category: 'Endpoint', color: '#8b5cf6', defaultPorts: 1, icon: Printer },
  { key: 'load_balancer', label: 'Load Balancer', category: 'ADC', color: '#ec4899', defaultPorts: 4, icon: Sliders },
  { key: 'modem', label: 'Modem', category: 'WAN', color: '#eab308', defaultPorts: 2, icon: Box },
  { key: 'ont', label: 'ONT Device', category: 'WAN', color: '#84cc16', defaultPorts: 4, icon: Cpu },
  { key: 'cloud', label: 'Cloud Infrastructure', category: 'External', color: '#38bdf8', defaultPorts: 2, icon: Cloud },
  { key: 'isp', label: 'Internet Service Provider', category: 'External', color: '#a855f7', defaultPorts: 2, icon: Globe },
  { key: 'nas_storage', label: 'Network Storage Device', category: 'Storage', color: '#22c55e', defaultPorts: 2, icon: HardDrive },
  { key: 'rack', label: 'Network Rack', category: 'Physical', color: '#475569', defaultPorts: 0, icon: Server },
  { key: 'iot_device', label: 'IoT Device', category: 'IoT & Security', color: '#f59e0b', defaultPorts: 1, icon: Cpu },
];

export const DEVICE_STATUS_STYLES = {
  online: {
    label: 'Online',
    dotClass: 'bg-emerald-500',
    ringClass: 'ring-emerald-500/60 border-emerald-500',
    badgeClass: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    hex: '#10b981',
  },
  offline: {
    label: 'Offline',
    dotClass: 'bg-red-500',
    ringClass: 'ring-red-500/60 border-red-500',
    badgeClass: 'bg-red-500/15 text-red-400 border-red-500/30',
    hex: '#ef4444',
  },
  warning: {
    label: 'Warning',
    dotClass: 'bg-amber-500',
    ringClass: 'ring-amber-500/60 border-amber-500',
    badgeClass: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    hex: '#f59e0b',
  },
  unknown: {
    label: 'Unknown / Unmonitored',
    dotClass: 'bg-slate-400',
    ringClass: 'ring-slate-400/50 border-slate-500',
    badgeClass: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
    hex: '#64748b',
  },
  maintenance: {
    label: 'Maintenance',
    dotClass: 'bg-blue-500',
    ringClass: 'ring-blue-500/60 border-blue-500',
    badgeClass: 'bg-blue-500/15 text-blue-400 border-blue-500/30',
    hex: '#3b82f6',
  },
};

export const CONNECTION_STYLES = {
  ethernet: { label: 'Ethernet', color: '#3b82f6', dash: undefined },
  fiber: { label: 'Fiber Optic', color: '#f59e0b', dash: undefined },
  wireless: { label: 'Wireless', color: '#14b8a6', dash: '6 4' },
};

export function getDeviceMeta(deviceType) {
  return (
    DEVICE_CATALOG.find((item) => item.key === deviceType) || {
      key: deviceType,
      label: deviceType || 'Custom Device',
      category: 'Custom',
      color: '#6366f1',
      defaultPorts: 4,
      icon: Cpu,
    }
  );
}

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class VendorAdapterSpec:
    vendor: str
    display_name: str
    netmiko_driver: str
    napalm_driver: str | None
    supports_snmpv3: bool
    supports_lldp: bool
    supports_cdp: bool
    supports_rest_api: bool
    supports_vlan_push: bool
    supports_config_backup: bool
    supports_config_restore: bool
    commands: dict[str, str]


VENDOR_ADAPTERS: dict[str, VendorAdapterSpec] = {
    "cisco": VendorAdapterSpec(
        vendor="cisco",
        display_name="Cisco (IOS / IOS-XE / NX-OS)",
        netmiko_driver="cisco_ios",
        napalm_driver="ios",
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=True,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "show version",
            "interfaces": "show ip interface brief",
            "lldp": "show lldp neighbors detail",
            "cdp": "show cdp neighbors detail",
            "running_config": "show running-config",
            "startup_config": "show startup-config",
            "vlans": "show vlan brief",
        },
    ),
    "juniper": VendorAdapterSpec(
        vendor="juniper",
        display_name="Juniper Networks (Junos OS)",
        netmiko_driver="juniper_junos",
        napalm_driver="junos",
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "show version",
            "interfaces": "show interfaces terse",
            "lldp": "show lldp neighbors",
            "running_config": "show configuration | display set",
            "vlans": "show vlans",
        },
    ),
    "mikrotik": VendorAdapterSpec(
        vendor="mikrotik",
        display_name="MikroTik (RouterOS)",
        netmiko_driver="mikrotik_routeros",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=True,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=False,
        commands={
            "version": "/system resource print",
            "interfaces": "/interface print detail",
            "lldp": "/ip neighbor print detail",
            "running_config": "/export terse",
            "vlans": "/interface vlan print",
        },
    ),
    "fortinet": VendorAdapterSpec(
        vendor="fortinet",
        display_name="Fortinet (FortiOS / FortiGate)",
        netmiko_driver="fortinet",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "get system status",
            "interfaces": "get system interface physical",
            "lldp": "diagnose lldp neighbor list",
            "running_config": "show full-configuration",
            "vlans": "show system interface",
        },
    ),
    "aruba": VendorAdapterSpec(
        vendor="aruba",
        display_name="HPE Aruba (ArubaOS-CX / AOS-Switch)",
        netmiko_driver="aruba_os",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "show version",
            "interfaces": "show interface brief",
            "lldp": "show lldp neighbor-info",
            "running_config": "show running-config",
            "vlans": "show vlan",
        },
    ),
    "hpe": VendorAdapterSpec(
        vendor="hpe",
        display_name="HPE Comware / ProCurve",
        netmiko_driver="hp_procurve",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=False,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "show version",
            "interfaces": "show interfaces brief",
            "lldp": "show lldp info remote-device",
            "running_config": "show running-config",
            "vlans": "show vlans",
        },
    ),
    "ubiquiti": VendorAdapterSpec(
        vendor="ubiquiti",
        display_name="Ubiquiti (UniFi / EdgeOS)",
        netmiko_driver="ubiquiti_edgerouter",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=False,
        supports_config_backup=True,
        supports_config_restore=False,
        commands={
            "version": "show version",
            "interfaces": "show interfaces",
            "lldp": "show lldp neighbors",
            "running_config": "show configuration",
        },
    ),
    "tp_link": VendorAdapterSpec(
        vendor="tp_link",
        display_name="TP-Link (Omada / JetStream)",
        netmiko_driver="tplink_jetstream",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=False,
        commands={
            "version": "show system-info",
            "interfaces": "show interface status",
            "lldp": "show lldp neighbor-information",
            "running_config": "show running-config",
            "vlans": "show vlan",
        },
    ),
    "huawei": VendorAdapterSpec(
        vendor="huawei",
        display_name="Huawei (VRP)",
        netmiko_driver="huawei",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "display version",
            "interfaces": "display ip interface brief",
            "lldp": "display lldp neighbor brief",
            "running_config": "display current-configuration",
            "vlans": "display vlan",
        },
    ),
    "dell": VendorAdapterSpec(
        vendor="dell",
        display_name="Dell Technologies (OS10 / PowerSwitch)",
        netmiko_driver="dell_os10",
        napalm_driver=None,
        supports_snmpv3=True,
        supports_lldp=True,
        supports_cdp=False,
        supports_rest_api=True,
        supports_vlan_push=True,
        supports_config_backup=True,
        supports_config_restore=True,
        commands={
            "version": "show version",
            "interfaces": "show interface status",
            "lldp": "show lldp neighbors",
            "running_config": "show running-configuration",
            "vlans": "show vlan",
        },
    ),
}


def list_vendor_adapters() -> list[dict]:
    return [asdict(spec) for spec in VENDOR_ADAPTERS.values()]


def resolve_vendor_adapter(manufacturer: str | None) -> dict | None:
    if not manufacturer:
        return None
    norm = manufacturer.strip().lower().replace("-", "_").replace(" ", "_")
    for key, spec in VENDOR_ADAPTERS.items():
        if key in norm or norm in key:
            return asdict(spec)
    return None

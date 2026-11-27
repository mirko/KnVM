# Network bring-up: Wi-Fi access point and, on ESP32, optional Ethernet.

from sys import platform

import network
from machine import Pin, SPI

_ETH_NOT_PINS = ("id", "phy_addr", "phy_type", "spi", "ref_clk_mode")

# rp2 (CYW43 driver) security values; MicroPython has no named constant for
# WPA2 with AES only.
_CYW43_AUTH_OPEN = 0
_CYW43_AUTH_WPA2_AES_PSK = 0x00400004
_CYW43_AP_ADDR = "192.168.4.1/24"


def start(cfg):
    # Returns the list of own IPv4 addresses.
    if platform == "rp2":
        return _start_rp2(cfg)
    return _start_esp32(cfg)


def _start_esp32(cfg):
    addrs = []
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    if cfg.AP_PASSWORD:
        ap.config(
            ssid=cfg.AP_SSID,
            channel=cfg.AP_CHANNEL,
            security=network.AUTH_WPA2_PSK,
            key=cfg.AP_PASSWORD,
        )
    else:
        ap.config(ssid=cfg.AP_SSID, channel=cfg.AP_CHANNEL, security=network.AUTH_OPEN)
    ap.ipconfig(addr4=cfg.AP_ADDR)  # restarts the DHCP server on the new subnet
    addrs.append(ap.ipconfig("addr4")[0])

    if cfg.ETH:
        try:
            lan = _ethernet(cfg)
            addrs.append(lan.ipconfig("addr4")[0])
        except Exception as e:  # Ethernet must not prevent the other interfaces
            print("ethernet:", repr(e))
    return addrs


def _start_rp2(cfg):
    # Boards with the on-board CYW43 radio (Pico W, Pico 2 W).
    ap = network.WLAN(network.AP_IF)
    if cfg.AP_PASSWORD:
        ap.config(
            ssid=cfg.AP_SSID,
            channel=cfg.AP_CHANNEL,
            security=_CYW43_AUTH_WPA2_AES_PSK,
            key=cfg.AP_PASSWORD,
        )
    else:
        ap.config(ssid=cfg.AP_SSID, channel=cfg.AP_CHANNEL, security=_CYW43_AUTH_OPEN)
    ap.active(True)
    # The driver's access point address and DHCP server are fixed.
    if cfg.AP_ADDR != _CYW43_AP_ADDR:
        print("network: AP_ADDR is fixed to", _CYW43_AP_ADDR, "on this port")
    if cfg.ETH:
        print("network: ETH is not supported on this port")
    return [ap.ipconfig("addr4")[0]]


def _ethernet(cfg):
    kw = dict(cfg.ETH)
    kw["phy_type"] = getattr(network, "PHY_" + kw["phy_type"])
    if "spi" in kw:
        spi = dict(kw["spi"])
        for k in ("sck", "mosi", "miso"):
            spi[k] = Pin(spi[k])
        kw["spi"] = SPI(spi.pop("id"), **spi)
    for k in list(kw):
        if k not in _ETH_NOT_PINS:
            kw[k] = Pin(kw[k])
    lan = network.LAN(**kw)
    lan.active(True)
    if cfg.ETH_ADDR:
        lan.ipconfig(addr4=cfg.ETH_ADDR[0], gw4=cfg.ETH_ADDR[1])
    return lan

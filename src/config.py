# Static device configuration. Edit and copy to the device; nothing is
# written back at run time.

from sys import platform  # "esp32" or "rp2"

# --- Keyboard -------------------------------------------------------------
# Layout configured on the host the device is plugged into ("us", "de").
# HID transmits key positions, so this must match the host setting.
LAYOUT = "us"

# --- USB ------------------------------------------------------------------
USB_MANUFACTURER = "esp-hid-keyboard"
USB_PRODUCT = "Serial/HTTP keyboard"
USB_VID = None  # None: firmware default
USB_PID = None
# Polling interval requested from the host. Each key needs two reports
# (press, release), so the typing rate is 500 / USB_POLL_MS keys per second.
USB_POLL_MS = 8
# Add a mouse interface (3 buttons, relative movement, wheel) for the mouse
# mode of the web page and POST /api/mouse. With False the device has the
# keyboard interface only. On ESP32-S2/S3, keyboard, mouse and USB_CDC
# together use all four IN endpoints of the USB controller.
USB_MOUSE = True
# Keep MicroPython's USB serial console next to the keyboard (composite
# device). With False the device is a plain keyboard (and mouse), which some
# BIOSes and KVM switches require; the REPL is then reachable through a UART
# console only. Do not disable this on a board without one: stock rp2
# firmware and ESP32 boards without a USB-UART bridge have none.
USB_CDC = True

# --- Serial ---------------------------------------------------------------
# Port that receives the keys to type.
#
# None: the MicroPython console. On ESP32 boards that is UART0, the port of
# the board's USB-UART bridge (115200 8N1), and with USB_CDC also the USB
# serial port towards the controlled computer. Ctrl-C on the console is
# then a key, the REPL is reachable only during BOOT_ABORT_MS after a
# reset, and the start-up is delayed by that time.
#
# Otherwise a dedicated UART: the keyword arguments of machine.UART(). The
# console then stays a MicroPython console. Dedicated pins of UART1:
#   ESP32-S2, ESP32-S3: UART = dict(id=1, baudrate=115200, tx=17, rx=18)
#   ESP32-P4:           UART = dict(id=1, baudrate=115200, tx=10, rx=11)
#
# Default: the console on ESP32. On RP2040/RP2350 the console of stock
# firmware is on USB only, that is, on the controlled computer; the default
# there is UART0 on GP0/GP1.
if platform == "rp2":
    UART = dict(id=0, baudrate=115200, tx=0, rx=1)
else:
    UART = None
# Echo typed characters back to the serial terminal.
SERIAL_ECHO = True
# Only with UART = None: time after power-up during which Ctrl-C on the
# console stops the start-up and leaves the MicroPython REPL available (for
# mpremote). After that, Ctrl-C is forwarded as a key.
BOOT_ABORT_MS = 2000

# --- Network --------------------------------------------------------------
HTTP_PORT = 80

# Wi-Fi access point; clients receive their address via DHCP.
AP_SSID = "KnVM"
AP_PASSWORD = "Keyboard-noVIdeo-Mouse"  # min. 8 characters; "" for an open network
AP_CHANNEL = 6
AP_ADDR = "192.168.4.1/24"  # ESP32 only; fixed to this value on rp2

# Ethernet (ESP32 only): None, or the keyword arguments of network.LAN() with pin numbers
# as integers, phy_type as the name of the network.PHY_* constant and, for
# SPI chips, spi as the keyword arguments of machine.SPI(). Example (W5500):
#   ETH = dict(phy_type="W5500", phy_addr=0, cs=10, int=9,
#              spi=dict(id=1, sck=12, mosi=11, miso=13))
ETH = None
# None: DHCP client. Otherwise (address/prefix, gateway), for example
#   ETH_ADDR = ("192.168.1.50/24", "192.168.1.1")
ETH_ADDR = None

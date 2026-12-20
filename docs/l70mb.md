# L70MB 5G MiFi

The L70MB is a white-label battery-powered 5G hotspot built on the Unisoc UDX710 (board marking
`L70MB_V3.3`, OEM model "YX-TM70"). It uses the same boot ABI as the SY108, so this tree builds an
OpenWrt main system and RAM Recovery for it with `--device l70mb`. The kernel comes from the `l70mb`
branch of `linux-udx710`; U-Boot from the `l70mb` branch of `sy108-uboot-spl`.

> **Status: experimental.** It runs daily on one unit. Mobile data has not been tested yet (only an
> inactive SIM was available), and the first install still needs care; read the whole page first.

## Hardware

| Part | Chip | Support |
|---|---|---|
| SoC | Unisoc UDX710, 2 × Cortex-A55, 256 MB RAM, SPI-NAND | yes |
| Modem | UDX710 5G NR/LTE, firmware `5G_MODEM_21A_W23.38.3_P6` | boots, registers; data untested |
| Wi-Fi | AIC8800D80 on PCIe, 802.11ax 1×1, 5 GHz HE80 | yes, AP mode, WPA2/WPA3 |
| USB | DWC3, USB-C | CDC-NCM management network (software NCM) |
| Charger | ETA6963 (BQ25601-compatible), I²C | yes, `bq256xx` driver |
| Fuel gauge | SC2730 PMIC coulomb counter | yes |
| LEDs | 4 signal LEDs and a Wi-Fi LED on GPIOs, RGB battery LED on the PMIC | yes |
| Buttons | power, reset (pinhole), WPS side switch | power and reset; WPS is the boot ROM switch |
| Battery | ELS80 Li-ion, labelled 6100 mAh but 19.25 Wh (5000 mAh at 3.85 V) | 5000 mAh assumed |

**Bands** (what this unit's modem reports, `AT+SPLBAND`): LTE B1, B3, B5, B8, B34, B38, B39, B40, B41;
NR n1, n3, n28, n41, n79. In Europe that leaves LTE B1/B3/B8 and NR n1/n3/n28; there is no B7, B20 or
n78. Other UDX710 hotspots report n77/n78, but enabling bands takes NV changes and factory RF
calibration, so firmware alone cannot add them.

## What the port adds for the L70MB

- **Battery** (`udx-runtime`): charge-voltage limit `udx-battery.main.charge_voltage`, 4.2 V by default
  (4.3 and 4.4 V allowed), capped by the charger's temperature zones; capacity shown relative to a full
  charge at that limit; low-battery poweroff by voltage (below 3.3 V twice in a row); status in
  `/var/run/udx-battery.json` and on the LuCI overview page.
- **LEDs**: the stock rules. Battery LED green while charging (blinking below 95 %), red below 10 %
  (blinking below 5 %); signal LEDs show 4G/5G and registration; the Wi-Fi LED is on while the AP is up.
- **Buttons**: holding power for 3 s powers off cleanly; a short reset press reboots, holding it 5 s
  resets the configuration.
- **Power saving**: PCIe L1 on the Wi-Fi link on battery only (it saves about 9 mA but costs about 22 %
  of Wi-Fi TX throughput); the radio backs off when the SIM cannot register (300 s search, then off for
  600 s, doubling to 3600 s), which saves about 0.6 W with a dead SIM or no coverage.
- **Cellular** (shared with the SY108): an APN database built from GNOME and AOSP data, clock from
  network time reports, and a data-path watchdog.
- **Travel VPN**: `udx-vpn` and **SY108 → Travel VPN** in LuCI. With travel mode on, Wi-Fi and USB
  clients reach the internet only through the WireGuard interface `vpn` and their DNS goes to a server
  inside the tunnel; if the tunnel is down they get nothing. Set the peer in Network → Interfaces → vpn
  (allowed IPs must include `0.0.0.0/0`).
- **LuCI over HTTPS** with a self-signed certificate; HTTP redirects to it.

Measured on battery, idle with the Wi-Fi AP up: about 182 mA (0.75 W) with the radio off; searching for
a network averages about 330 mA.

## Build

```sh
tools/python tools/build/firmware.py main --device l70mb
tools/python tools/build/firmware.py recovery --device l70mb
```

On an x86-64 host, `SY108_DOCKER_PLATFORM=linux/amd64` runs the builder natively instead of under
emulation; OpenWrt builds its own cross toolchain either way. U-Boot is built in `sy108-uboot-spl`
(`make LABEL=l70mb BOARD=l70mb offline`, with this unit's own stock SPL and SML; see
[独立启动器](build.md#独立启动器)).

## Install

Installing replaces the bootloader. Do it only if you can recover through the boot ROM, and back up
everything first: the NV, calibration and IMEI data are unique to each unit and cannot be recreated.

1. **Boot ROM download mode.** Disconnect the battery, hold the **WPS side switch** and plug in USB. The
   device enumerates as `1782:4d00` "SPREADTRUM"/"iWHALE2" and waits about 28 s for a loader. (The reset
   pinhole does not do this on the L70MB.) The download path uses the public UDX710 boot ROM bypass
   (CVE-2022-38694) with `spd_dump`, `exec_addr 0x3f28` and the R106 FDL1/FDL2.
2. **Back up** every MTD partition and UBI volume, `userdata` included (`sysupgrade -n` wipes it). Keep
   the backup private.
3. **Write U-Boot and Recovery.** The stock FDL2 verifies the signature of what it writes, so a
   one-instruction patched FDL1/FDL2 pair is needed. Write `uboot` (the envelope from `sy108-uboot-spl`,
   wrapped with this unit's own SML) and the `recovery` volume (`out/images/recovery/boot.bin`), then
   read both back and compare.
4. **First boot.** The stock `misc` has no boot state, so U-Boot starts Recovery: a USB network at
   `192.168.66.1` (SSH `root`/`admin`).
5. **Install the main system** from Recovery: copy `out/images/main/sysupgrade.bin` to `/tmp` and run
   `sysupgrade -n /tmp/sysupgrade.bin`. On the L70MB the root is factory volume 21 (`userdata`) and the
   overlay goes into `system`; the installer renames them `rootfs`/`rootfs_data`.

Later upgrades: `sysupgrade /tmp/sysupgrade.bin` from the main system keeps the configuration.

**Anti-rollback:** the SoC burns eFuses for boot-chain versions. The U-Boot envelope carries the stock
SML certificate's version, so it causes no new burn. Never write boot-chain images with other version
fields.

## Known issues

- Mobile data is untested; network-mode switching fails without a SIM.
- The first `sysupgrade -n` from Recovery once rebooted in stage 2 without writing; the upgrade was then
  done by running `platform_do_upgrade` by hand. Later upgrades from the main system work.
- The patched download loaders and the flashing scripts are not published yet.
- The load average reads about 8 without a data session: the IPA driver's eight threads stay parked
  until the data path starts. They use no CPU.
- The battery's real capacity is unconfirmed (see Hardware).

# SPDX-License-Identifier: GPL-2.0-only
# AIC8800D80 PCIe FullMAC Wi-Fi (L70MB), from radxa-pkg/aic8800: the driver in
# src/PCIE/driver_fw/driver/aic8800/aic8800_fdrv with the PCIe parts of that
# commit's debian/patches (patches/001), and the firmware in fw/aic8800D80.
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/kernel.mk

PKG_NAME:=aic8800-pcie
PKG_RELEASE:=2

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/radxa-pkg/aic8800.git
PKG_SOURCE_DATE:=2026-01-23
PKG_SOURCE_VERSION:=d0b8883ce132d1d80b81ba1677a62ddf1f1d2cd9
PKG_MIRROR_HASH:=a0720c580807e6dc5c4e2c9d3e2dbd8285fec5451ba389dff5ddfd35b51d3138

PKG_LICENSE:=GPL-2.0-only
PKG_LICENSE_FILES:=debian/copyright

include $(INCLUDE_DIR)/package.mk

AIC_SRC := $(PKG_BUILD_DIR)/src/PCIE/driver_fw/driver/aic8800/aic8800_fdrv
AIC_FW := $(PKG_BUILD_DIR)/src/PCIE/driver_fw/fw/aic8800D80

# Kbuild in 7.x ignores EXTRA_CFLAGS; KCFLAGS carries the vendor driver's warning relaxations.
define Build/Compile
	+$(KERNEL_MAKE) M=$(AIC_SRC) CONFIG_PLATFORM_UBUNTU=n \
		KCFLAGS="-Wno-error -Wno-missing-prototypes -Wno-missing-declarations \
			-Wno-implicit-fallthrough -Wno-int-to-pointer-cast -Wno-pointer-to-int-cast" modules
endef

define KernelPackage/aic8800-pcie
  SUBMENU:=Wireless Drivers
  TITLE:=AIC8800D80 PCIe FullMAC Wi-Fi
  DEPENDS:=@TARGET_sprd +@DRIVER_11AC_SUPPORT +@DRIVER_11AX_SUPPORT
  FILES:=$(AIC_SRC)/aic8800D80_fdrv.ko
  AUTOLOAD:=$(call AutoProbe,aic8800D80_fdrv)
endef

define KernelPackage/aic8800-pcie/install
	# The driver's compiled-in aic_fw_path (rwnx_main.c); it is not a module parameter.
	$(INSTALL_DIR) $(1)/lib/firmware/aic8800_fw/PCIE/aic8800D80
	$(INSTALL_DATA) $(AIC_FW)/* $(1)/lib/firmware/aic8800_fw/PCIE/aic8800D80/
endef
$(eval $(call KernelPackage,aic8800-pcie))

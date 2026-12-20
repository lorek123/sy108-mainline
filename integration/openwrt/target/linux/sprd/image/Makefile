# SPDX-License-Identifier: GPL-2.0-only
include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/image.mk
# Linux 7.3's bundled dtc folded this retired check into graph_port.
DTC_FLAGS := $(filter-out -Wno-graph_child_address,$(DTC_FLAGS))

SY108_CAPSULE := $(STAGING_DIR_HOST)/share/sy108-image/tools/image/capsule.py
define Image/Prepare
	# APK removes /run after package installation. Keep its standard RAM link
	# in the read-only root so factoryreset cannot remove the control path.
	$(LN) /var/run $(TARGET_DIR)/run
	$(if $(CONFIG_SY108_RECOVERY),$(INSTALL_BIN) $(GENERIC_PLATFORM_DIR)/other-files/init $(TARGET_DIR)/init)
endef
define Build/sy108-capsule
	python3 $(SY108_CAPSULE) \
		--image $@ --dtb $(KDIR)/image-$(notdir $(firstword $(DEVICE_DTS))).dtb \
		--target openwrt --output $@.capsule
	mv $@.capsule $@
endef

define Device/sy108
  DEVICE_MODEL := SY108
  DEVICE_VARIANT := UDX710
  DEVICE_DTS := sprd/udx710-sy108
  SUPPORTED_DEVICES := sprd,sy108
  KERNEL := kernel-bin | sy108-capsule
  KERNEL_INSTALL := 1
  KERNEL_NAME := Image
  IMAGES := rootfs.squashfs sysupgrade.bin
  IMAGE/rootfs.squashfs := append-rootfs
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  DEVICE_PACKAGES := udx-usb udx-runtime udx-upgrade
  ifeq ($(CONFIG_SY108_RECOVERY),y)
    DEVICE_DTS := sprd/udx710-sy108-recovery
    KERNEL := kernel-bin
    IMAGES :=
  endif
endef
TARGET_DEVICES += sy108

# L70MB 5G MiFi (UDX710_4h10): same boot ABI as the SY108, plus PCIe Wi-Fi.
define Device/l70mb
  DEVICE_MODEL := L70MB
  DEVICE_VARIANT := UDX710
  DEVICE_DTS := sprd/udx710-l70mb
  SUPPORTED_DEVICES := yx,l70mb
  # The sysupgrade tar directory (sysupgrade-sy108/) is part of the shared
  # udx-upgrade ABI; device matching uses SUPPORTED_DEVICES.
  BOARD_NAME := sy108
  KERNEL := kernel-bin | sy108-capsule
  KERNEL_INSTALL := 1
  KERNEL_NAME := Image
  IMAGES := rootfs.squashfs sysupgrade.bin
  IMAGE/rootfs.squashfs := append-rootfs
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  DEVICE_PACKAGES := udx-usb udx-runtime udx-upgrade kmod-aic8800-pcie wireless-regdb \
	wpad-basic-mbedtls iw wifi-scripts wireguard-tools luci-proto-wireguard px5g-mbedtls \
	kmod-gpio-button-hotplug
  ifeq ($(CONFIG_SY108_RECOVERY),y)
    DEVICE_DTS := sprd/udx710-l70mb-recovery
    KERNEL := kernel-bin
    IMAGES :=
    DEVICE_PACKAGES := udx-usb udx-runtime udx-upgrade
  endif
endef
TARGET_DEVICES += l70mb
$(eval $(call BuildImage))

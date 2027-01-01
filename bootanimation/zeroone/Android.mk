#
# SPDX-FileCopyrightText: 2026 ZeroOne OS
# SPDX-License-Identifier: Apache-2.0
#
# ZeroOne boot animations, fitted to the panel (TARGET_SCREEN_WIDTH/HEIGHT) by fit_bootanimation.py:
#   zeroone_bootanimation[_dark]           /product/media/bootanimation[-dark].zip, the default
#   zeroone_bootanimation_<style>[_dark]   /product/media/bootanimation-<style>[-dark].zip, played when
#                                          ZeroOne Hub sets persist.bootanim.zeroone.style
# config/zeroone.mk picks which are installed. The zips are made by generate_zeroone_bootanim.py and
# generate_zeroone_bootanim_styles.py (numpy, Pillow), not at build time.

LOCAL_PATH := $(call my-dir)

zeroone_bootanimation_width := $(if $(TARGET_SCREEN_WIDTH),$(TARGET_SCREEN_WIDTH),0)
zeroone_bootanimation_height := $(if $(TARGET_SCREEN_HEIGHT),$(TARGET_SCREEN_HEIGHT),0)
ifneq ($(filter true,$(TARGET_BOOTANIMATION_HALF_RES)),)
ifneq ($(zeroone_bootanimation_width),0)
zeroone_bootanimation_width := $(shell expr $(zeroone_bootanimation_width) / 2)
zeroone_bootanimation_height := $(shell expr $(zeroone_bootanimation_height) / 2)
endif
endif

# $(1): module, $(2): installed file name, $(3): source zip.
# ETC modules would install under etc/; bootanimation only looks in /product/media/.
define zeroone-bootanimation-module
include $$(CLEAR_VARS)
LOCAL_MODULE := $(1)
LOCAL_MODULE_CLASS := ETC
LOCAL_MODULE_TAGS := optional
LOCAL_MODULE_STEM := $(2)
LOCAL_MODULE_PATH := $$(TARGET_OUT_PRODUCT)/media
LOCAL_PRODUCT_MODULE := true
include $$(BUILD_SYSTEM)/base_rules.mk
$$(LOCAL_BUILT_MODULE): PRIVATE_SCRIPT := $(LOCAL_PATH)/fit_bootanimation.py
$$(LOCAL_BUILT_MODULE): PRIVATE_WIDTH := $(zeroone_bootanimation_width)
$$(LOCAL_BUILT_MODULE): PRIVATE_HEIGHT := $(zeroone_bootanimation_height)
$$(LOCAL_BUILT_MODULE): $(3) $(LOCAL_PATH)/fit_bootanimation.py
	@echo "Fitting $(2) to $$(PRIVATE_WIDTH)x$$(PRIVATE_HEIGHT)"
	@mkdir -p $$(dir $$@)
	$$(hide) python3 $$(PRIVATE_SCRIPT) $$< $$@ $$(PRIVATE_WIDTH) $$(PRIVATE_HEIGHT)
endef

ifneq ($(ZEROONE_BOOTANIMATION),false)
$(eval $(call zeroone-bootanimation-module,zeroone_bootanimation,bootanimation.zip,$(LOCAL_PATH)/bootanimation.zip))
$(eval $(call zeroone-bootanimation-module,zeroone_bootanimation_dark,bootanimation-dark.zip,$(LOCAL_PATH)/bootanimation-dark.zip))
endif

# $(1): style name: zeroone_bootanimation_<style> and its _dark twin
define zeroone-bootanimation-style
$(call zeroone-bootanimation-module,zeroone_bootanimation_$(1),bootanimation-$(1).zip,$(LOCAL_PATH)/styles/bootanimation-$(1).zip)
$(call zeroone-bootanimation-module,zeroone_bootanimation_$(1)_dark,bootanimation-$(1)-dark.zip,$(LOCAL_PATH)/styles/bootanimation-$(1)-dark.zip)
endef

$(foreach style,prism bloom pulse,$(eval $(call zeroone-bootanimation-style,$(style))))

zeroone_bootanimation_width :=
zeroone_bootanimation_height :=

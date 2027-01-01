#
# SPDX-FileCopyrightText: 2026 ZeroOne OS
# SPDX-License-Identifier: Apache-2.0
#
# ZeroOne OS on top of LineageOS: Google apps, the ZeroOne boot animations and the ZeroOne
# version properties (config/version.mk). Inherited from config/common.mk.

# Google apps (PixelOS's Pixel GMS, vendor/pixel/gms), the same package as the DerpFest-based
# ZeroOne so a dirty flash keeps every Google app and its data. WITH_GMS := false in the device
# makefile builds without them.
WITH_GMS ?= true
ifeq ($(WITH_GMS),true)
# Keep ZeroOne's Dialer (packages/apps/Dialer), ZeroOne Messages (packages/apps/Messaging), and
# ZeroOne Contacts (packages/apps/Contacts) instead of GoogleDialer, PrebuiltBugle, and
# GoogleContacts (Google Contacts 2-way sync remains active via PrebuiltGmsCore).
WITH_GMS_COMMS_SUITE := false
# Prebuilt Google apps are not dexpreopted (they bring their own odex where they need one)
DONT_DEXPREOPT_PREBUILTS := true
$(call inherit-product, vendor/pixel/gms/products/gms.mk)
PRODUCT_PACKAGES += \
    libprotobuf-cpp-lite-6.33.5_symlink \
    ZeroOneDialerFrameworkOverlay \
    ZeroOneDialerTelecomOverlay \
    ZeroOneDialerTeleServiceOverlay \
    ZeroOneRemovePackages
endif

# YouTube & YouTube Music ReVanced (vendor/revanced, rootless bind-mount via init.rv.rc).
# Set WITH_REVANCED := false in the device makefile to omit it.
# Inherit common-vendor.mk + init.rv.rc directly (not products/revanced.mk) so ZeroOneHub
# controls persist.sys.revan.mod and device/lineage/sepolicy supplies Android 17-clean rules.
WITH_REVANCED ?= true
ifeq ($(WITH_REVANCED),true)
ifneq ($(wildcard vendor/revanced/common/common-vendor.mk),)
$(call inherit-product, vendor/revanced/common/common-vendor.mk)
PRODUCT_COPY_FILES += \
    vendor/revanced/common/product/etc/init/init.rv.rc:$(TARGET_COPY_OUT_PRODUCT)/etc/init/init.rv.rc
PRODUCT_PRODUCT_PROPERTIES += \
    persist.sys.revan.mod=true
endif
endif

# Zero Launcher on every device. packages/apps/Launcher3 is ZeroOne's Launcher3 fork, in which
# Launcher3QuickStep (what common_mobile.mk installs) is an empty phony and ZeroLauncher is the
# app: without this, a device that does not inherit zerolauncher.mk itself has no launcher.
ifneq ($(PRODUCT_TYPE),go)
$(call inherit-product-if-exists, packages/apps/Launcher3/zerolauncher.mk)
endif

# ZeroOne Contacts (packages/apps/Contacts) and ZeroOne Gallery (packages/apps/Gallery2); ZeroOne
# Hub (packages/apps/ZeroOneHub) is built into Settings. Module names ZeroOneContacts / ZeroOneGallery
# override GoogleContacts / Photos / Glimpse directly so Soong does not drop them transitively.
# Plus 5 built-in ZeroOne status bar icon packs (loaded by ThemeEngineManagerService).
# zeroone-sdk-overlays (zeroone-sdk/overlays) has the icon packs and the overlays for the notch.
PRODUCT_PACKAGES += \
    zeroone-sdk-overlays \
    ZeroOneContacts \
    ZeroOneGallery \
    ZeroLog \
    zerologd \
    ZeroOneIconCapsule \
    ZeroOneIconHyper \
    ZeroOneIconIos \
    ZeroOneIconMatrix \
    ZeroOneIconStealth \
    ZeroOneWallpapers

# Compile the apps one uses every day, as SystemUI and the launcher are. Without a profile they
# are only verified, and every install of the ROM starts them in the interpreter again: the first
# scrolls through Settings and ZeroOne Hub stutter until the runtime has compiled what it needs.
PRODUCT_DEXPREOPT_SPEED_APPS += \
    Dialer \
    messaging \
    Settings \
    Updater \
    ZeroOneContacts \
    ZeroOneGallery

# Keep logd's kernel buffer active on user builds too so ZeroLog can stream live kernel logs
PRODUCT_SYSTEM_PROPERTIES += \
    ro.logd.kernel=true

# Boot animation (bootanimation/zeroone). ZEROONE_BOOTANIMATION := false keeps LineageOS's.
# ZEROONE_BOOTANIMATION_STYLES lists the extra styles ZeroOne Hub offers; set it to a subset, or
# empty, in the device makefile to save space.
ZEROONE_BOOTANIMATION ?= true
ZEROONE_BOOTANIMATION_STYLES ?= prism bloom pulse
ifeq ($(ZEROONE_BOOTANIMATION),true)
PRODUCT_PACKAGES += \
    zeroone_bootanimation \
    zeroone_bootanimation_dark \
    $(foreach s,$(ZEROONE_BOOTANIMATION_STYLES),zeroone_bootanimation_$(s) zeroone_bootanimation_$(s)_dark)
endif

# Features: freeform windows & floating app sidebar (LMOFreeform + LMOFreeformSidebar),
# the lock screen clock faces (LMOSystemUIClock), and the UDFPS icons and animations
PRODUCT_PACKAGES += \
    LMOFreeform \
    LMOFreeformSidebar \
    LMOSystemUIClock \
    UdfpsAnimations \
    UdfpsIcons

# Cloax (app lock, hidden apps, per app sandbox) and the app lock screen it asks through
PRODUCT_PACKAGES += \
    AppLocker \
    Cloax

# Quick Tap (ColumbusService). TARGET_SUPPORTS_QUICK_TAP := false in the device makefile drops it.
ifneq ($(TARGET_SUPPORTS_QUICK_TAP),false)
PRODUCT_PACKAGES += \
    ColumbusService
endif

# Face unlock (ParanoidSense) where the device has no face unlock HAL of its own
TARGET_FACE_UNLOCK_SUPPORTED ?= $(TARGET_SUPPORTS_64_BIT_APPS)
TARGET_PROVIDES_FACE_UNLOCK_HAL ?= false
ifeq ($(TARGET_PROVIDES_FACE_UNLOCK_HAL),false)
ifeq ($(TARGET_FACE_UNLOCK_SUPPORTED),true)
PRODUCT_PACKAGES += \
    ParanoidSense
PRODUCT_SYSTEM_EXT_PROPERTIES += \
    ro.face.sense_service=true
PRODUCT_COPY_FILES += \
    frameworks/native/data/etc/android.hardware.biometrics.face.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/permissions/android.hardware.biometrics.face.xml
endif
endif

# Window blurs (the blur settings, blurred heads-ups, shade and volume panel)
ifneq ($(TARGET_SUPPORTS_BLUR),false)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.surface_flinger.supports_background_blur=1
endif

# Reverse charging (Settings > Battery toggle and Quick Settings tile).
# Set IS_DEVICE_SUPPORT_REVERSE_CHARGING := true (before inheriting common*.mk) along with
# optional TARGET_REVERSE_CHARGING_TYPE := wired|wireless, TARGET_REVERSE_CHARGING_NODE,
# TARGET_REVERSE_CHARGING_ENABLE_VALUE, and TARGET_REVERSE_CHARGING_DISABLE_VALUE.
IS_DEVICE_SUPPORT_REVERSE_CHARGING ?= false
ifeq ($(IS_DEVICE_SUPPORT_REVERSE_CHARGING),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.reverse_charging.supported=true \
    ro.zeroone.reverse_charging.type=$(or $(TARGET_REVERSE_CHARGING_TYPE),wired)
ifneq ($(TARGET_REVERSE_CHARGING_NODE),)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.reverse_charging.node=$(TARGET_REVERSE_CHARGING_NODE) \
    ro.zeroone.reverse_charging.on_value=$(or $(TARGET_REVERSE_CHARGING_ENABLE_VALUE),1) \
    ro.zeroone.reverse_charging.off_value=$(or $(TARGET_REVERSE_CHARGING_DISABLE_VALUE),0)
endif
endif

# HD voice for Bluetooth calls (Settings > Bluetooth): LC3 and aptX Voice, both 32 kHz.
# Set IS_DEVICE_SUPPORT_BLUETOOTH_HD_CALLS := true before inheriting common*.mk, only when the audio
# HAL takes bt_lc3_swb and bt_swb and the ACDB data has both codecs for SCO.
IS_DEVICE_SUPPORT_BLUETOOTH_HD_CALLS ?= false
ifeq ($(IS_DEVICE_SUPPORT_BLUETOOTH_HD_CALLS),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.bluetooth_hd_calls.supported=true
endif

# Device maintainer name shown in Settings > About phone.
# Optional alternative to overlaying zeroone_maintainer in SettingsOverlay (RRO takes precedence
# when both are set). Set ZEROONE_MAINTAINER := YourName before inheriting common*.mk.
ifneq ($(ZEROONE_MAINTAINER),)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.maintainer=$(ZEROONE_MAINTAINER)
endif

# Qualcomm BoostFramework (perfd + QPerformance / UxPerformance in PRODUCT_BOOT_JARS).
# Optional alternative to overlaying config_supportsBoostFramework=true in FrameworkOverlay.
# Set IS_DEVICE_SUPPORT_BOOST_FRAMEWORK := true before inheriting common*.mk.
IS_DEVICE_SUPPORT_BOOST_FRAMEWORK ?= false
ifeq ($(IS_DEVICE_SUPPORT_BOOST_FRAMEWORK),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.boost_framework.supported=true
endif

# Launcher animations that are drawn from start to end when frames come late, instead of skipping
# what was in between (ZeroOne Hub > System animations > Apps). They take longer for it, so this is
# for slow phones. Shows the switch, which is off until the user turns it on.
# Set IS_DEVICE_SUPPORT_FULL_LAUNCHER_ANIMATIONS := true before inheriting common*.mk.
IS_DEVICE_SUPPORT_FULL_LAUNCHER_ANIMATIONS ?= false
ifeq ($(IS_DEVICE_SUPPORT_FULL_LAUNCHER_ANIMATIONS),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.full_launcher_animations.supported=true
endif

# Dual Ambient Light Sensor (front + rear ALS auto-brightness policy).
# Set IS_DEVICE_SUPPORT_DUAL_ALS := true (before inheriting common*.mk) along with optional:
#   TARGET_DUAL_ALS_SENSOR_TYPE      (int sensor type e.g. 33171055, or string type e.g.
#                                     xiaomi.sensor.back_lux; default 33171055)
#   TARGET_DUAL_ALS_HBM_MIN_LUX      (float lux above which every lux step counts; default 4475,
#                                     set 0 to disable HBM step bypass)
#   TARGET_DUAL_ALS_TOUCH_COVER_RECT (portrait physical px "left,top,right,bottom" to ignore
#                                     landscape finger cover over front ALS; default 0,0,1440,750,
#                                     set 0,0,0,0 to disable)
IS_DEVICE_SUPPORT_DUAL_ALS ?= false
ifeq ($(IS_DEVICE_SUPPORT_DUAL_ALS),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.dual_als.supported=true
ifneq ($(TARGET_DUAL_ALS_SENSOR_TYPE),)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.dual_als.sensor_type=$(TARGET_DUAL_ALS_SENSOR_TYPE)
endif
ifneq ($(TARGET_DUAL_ALS_HBM_MIN_LUX),)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.dual_als.hbm_min_lux=$(TARGET_DUAL_ALS_HBM_MIN_LUX)
endif
ifneq ($(TARGET_DUAL_ALS_TOUCH_COVER_RECT),)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.dual_als.touch_cover_rect=$(TARGET_DUAL_ALS_TOUCH_COVER_RECT)
endif
endif

# Smooth auto-brightness ramps in both directions (4 s up, slower down, so brief lux dips barely show).
# Set IS_DEVICE_SUPPORT_SMOOTH_DARKENING := true before inheriting common*.mk.
IS_DEVICE_SUPPORT_SMOOTH_DARKENING ?= false
ifeq ($(IS_DEVICE_SUPPORT_SMOOTH_DARKENING),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.display.smooth_darkening=true
endif

# Block Google Play Store from auto-installing Tensor-only Pixel Camera on non-Google devices
# (manual GCam mod sideloading remains allowed).
# Set TARGET_BLOCK_PLAY_GCAM := true before inheriting common*.mk.
TARGET_BLOCK_PLAY_GCAM ?= false
ifeq ($(TARGET_BLOCK_PLAY_GCAM),true)
PRODUCT_PRODUCT_PROPERTIES += \
    ro.zeroone.block_play_gcam=true
endif

# Keep the active A2DP offload codec on GAME/MEDIA context switches for offload HALs that
# fail with -19 when reconfigured mid-stream.
# Set TARGET_BT_A2DP_KEEP_CODEC_ON_CONTEXT_SWITCH := true before inheriting common*.mk.
TARGET_BT_A2DP_KEEP_CODEC_ON_CONTEXT_SWITCH ?= false
ifeq ($(TARGET_BT_A2DP_KEEP_CODEC_ON_CONTEXT_SWITCH),true)
PRODUCT_PRODUCT_PROPERTIES += \
    bluetooth.a2dp.source.keep_codec_on_context_switch=true
endif

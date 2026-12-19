TARGET := iphone:clang:latest:14.0
ARCHS = arm64 arm64e
INSTALL_TARGET_PROCESSES = FreeFire

include $(THEOS)/makefiles/common.mk

TWEAK_NAME = ffbypass
ffbypass_FILES = Tweak.x
ffbypass_CFLAGS = -fobjc-arc -Wno-unused-function
ffbypass_FRAMEWORKS = UIKit Foundation
ffbypass_LIBRARIES =

include $(THEOS_MAKE_PATH)/tweak.mk

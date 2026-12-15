LOCAL_PATH := $(call my-dir)

include $(CLEAR_VARS)

LOCAL_MODULE := cocos2djs

LOCAL_MODULE_FILENAME := libcocos2djs

ifeq ($(USE_ARM_MODE),1)
LOCAL_ARM_MODE := arm
endif

LOCAL_SRC_FILES := hellojavascript/main.cpp \
                   regcore/qing_reg_core.cpp \
                   regcore/qing_reg_portable.cpp \
                   regcore/qing_reg_aesgcm.cpp \
                   regcore/qing_reg_bridge.cpp \
                   regcore/qing_reg_platform_android.cpp \
                   regcore/qing_reg_jni.cpp \
                   gateway/qing_gateway_curve25519.c \
                   gateway/qing_gateway_table.c \
                   gateway/qing_gateway_noise.cpp \
                   gateway/qing_gateway_bridge.cpp \
                   gateway/qing_gateway_jni.cpp \
				   ../../Classes/AppDelegate.cpp \
				   ../../Classes/jsb_module_register.cpp \

LOCAL_CFLAGS += -fvisibility=hidden
LOCAL_CPPFLAGS += -fvisibility=hidden

LOCAL_C_INCLUDES := $(LOCAL_PATH)/../../Classes \
                   $(LOCAL_PATH)/regcore \
                   $(LOCAL_PATH)/gateway

LOCAL_STATIC_LIBRARIES := cocos2dx_static

include $(BUILD_SHARED_LIBRARY)

$(call import-module, cocos)

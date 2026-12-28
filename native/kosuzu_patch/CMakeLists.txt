cmake_minimum_required(VERSION 3.18)
project(kosuzu_patch CXX ASM)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

if(NOT DEFINED KOSUZU_GENERATED_DIR)
  message(FATAL_ERROR "KOSUZU_GENERATED_DIR must point to adapter-generated sources")
endif()

set(KOSUZU_CORE_SOURCES
  core/music_part.cpp
  core/story_script.cpp
  core/text_validator.cpp
  core/translation_pack.cpp
  core/utf16.cpp
)

set(KOSUZU_ANDROID_SOURCES
  platform/android/asset_loader.cpp
  platform/android/elf_guard.cpp
  platform/android/hook.cpp
  platform/android/log.cpp
  platform/android/patch_runtime.cpp
)

add_library(kosuzu_patch SHARED
  ${KOSUZU_CORE_SOURCES}
  ${KOSUZU_ANDROID_SOURCES}
  ${KOSUZU_GENERATED_DIR}/kosuzu_adapter_trampolines.S
)
target_include_directories(kosuzu_patch PRIVATE
  include
  core
  platform/android
  ${KOSUZU_GENERATED_DIR}
)
target_compile_options(kosuzu_patch PRIVATE
  -fno-exceptions -fno-rtti -fvisibility=hidden
  -Wall -Wextra -Wno-unused-parameter -O2
)
target_link_options(kosuzu_patch PRIVATE
  -nostdlib++
  -Wl,-z,max-page-size=16384
  -Wl,--no-undefined
)
target_link_libraries(kosuzu_patch PRIVATE log dl android m)

add_library(kosuzu_libmain SHARED wrapper/libmain_wrapper.cpp)
set_target_properties(kosuzu_libmain PROPERTIES OUTPUT_NAME main)
target_compile_options(kosuzu_libmain PRIVATE
  -fno-exceptions -fno-rtti -fvisibility=hidden
  -Wall -Wextra -O2
)
target_link_options(kosuzu_libmain PRIVATE
  -nostdlib++
  -Wl,-z,max-page-size=16384
)
target_link_libraries(kosuzu_libmain PRIVATE log dl)

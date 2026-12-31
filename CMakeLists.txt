cmake_minimum_required(VERSION 3.25)
project(earthbound C ASM)
if(WIN32)
  enable_language(RC)
endif()

set(CMAKE_C_STANDARD 11)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

# the first Python that has what the tools need: there may be others on the computer
function(has_packages RESULT PROGRAM)
  execute_process(COMMAND ${PROGRAM} -c "import numpy, yaml" RESULT_VARIABLE FAILED OUTPUT_QUIET ERROR_QUIET)
  if(FAILED)
    set(${RESULT} FALSE PARENT_SCOPE)
  endif()
endfunction()
find_program(Python3_EXECUTABLE NAMES python3 python NAMES_PER_DIR VALIDATOR has_packages)
if(NOT Python3_EXECUTABLE)
  message(FATAL_ERROR "No Python with the packages numpy and yaml was found. README.md says how to install them.")
endif()
message(STATUS "Python: ${Python3_EXECUTABLE}")
find_package(PkgConfig REQUIRED)
pkg_check_modules(SDL2 REQUIRED sdl2)

# the right ROM in this folder, whatever its name
execute_process(COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/rom.py
  OUTPUT_VARIABLE FOUND_ROM OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE NO_ROM ERROR_VARIABLE WHY)
if(NO_ROM)
  message(FATAL_ERROR "${WHY}")
endif()
file(TO_CMAKE_PATH "${FOUND_ROM}" ROM)

# The game's code as C. Made here and not by a build rule, because its files are only known then.
set(GEN "${CMAKE_SOURCE_DIR}/gen" CACHE PATH "Folder for the generated code")
file(GLOB C_FILES CONFIGURE_DEPENDS ${CMAKE_SOURCE_DIR}/src/*.c)     # readable C in place of recompiled functions
file(GLOB COVERAGE_FILES CONFIGURE_DEPENDS ${CMAKE_SOURCE_DIR}/tests/coverage*.txt)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${COVERAGE_FILES} ${C_FILES} ${ROM}
  ${CMAKE_SOURCE_DIR}/config/earthbound.yaml ${CMAKE_SOURCE_DIR}/tools/recomp.py ${CMAKE_SOURCE_DIR}/tools/disasm.py
  ${CMAKE_SOURCE_DIR}/tools/m65816.py ${CMAKE_SOURCE_DIR}/tools/rom.py)
execute_process(COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/recomp.py ${GEN}
  RESULT_VARIABLE FAILED)
if(FAILED)
  message(FATAL_ERROR "tools/recomp.py failed")
endif()
include(${GEN}/files.cmake)
# large, and all the work is in the functions it calls
set_source_files_properties(${GEN_SOURCES} PROPERTIES COMPILE_OPTIONS "-O1;-Wno-unused-label")

# the texts: from assets/ if it is there (tools/assets.py unpack), or the Arabic ones
set(LANGUAGE en CACHE STRING "en, or ar for the Arabic version (needs translation/ar)")
set(TEXT_OPTIONS "" CACHE STRING "for tools/textcheck.py")
set(TEXTS ${CMAKE_BINARY_DIR}/texts)
file(GLOB_RECURSE TEXT_FILES CONFIGURE_DEPENDS ${CMAKE_SOURCE_DIR}/assets/*.txt ${CMAKE_SOURCE_DIR}/assets/*.png ${CMAKE_SOURCE_DIR}/translation/ar/*.txt
  ${CMAKE_SOURCE_DIR}/config/*.txt ${CMAKE_SOURCE_DIR}/tools/editable/*.py)
add_custom_command(OUTPUT ${TEXTS}/game.sfc ${TEXTS}/texts.c
  COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/assets.py build ${TEXTS} --language ${LANGUAGE} ${TEXT_OPTIONS}
  COMMAND ${CMAKE_COMMAND} -E touch ${TEXTS}/game.sfc ${TEXTS}/texts.c
  DEPENDS ${TEXT_FILES} ${ROM} ${CMAKE_SOURCE_DIR}/tools/assets.py ${CMAKE_SOURCE_DIR}/config/texts.yaml VERBATIM)

add_executable(earthbound
  runtime/main.c runtime/cpu.c runtime/native.c runtime/ppu.c runtime/wide.c runtime/sound.c runtime/state.c runtime/settings.c runtime/testing.c runtime/fixes.c runtime/decomp.c ${C_FILES}
  runtime/apu/spc.c runtime/apu/dsp.c runtime/rom.S ${TEXTS}/texts.c ${GEN_SOURCES})
target_include_directories(earthbound PRIVATE runtime src ${SDL2_INCLUDE_DIRS})
target_compile_options(earthbound PRIVATE "$<$<COMPILE_LANGUAGE:C>:-Wall;-Wno-unused-function>")
set_source_files_properties(runtime/rom.S PROPERTIES COMPILE_DEFINITIONS "ROM_FILE=\"${TEXTS}/game.sfc\"" OBJECT_DEPENDS "${TEXTS}/game.sfc")
if(LANGUAGE STREQUAL "ar")
  target_compile_definitions(earthbound PRIVATE ARABIC=1)
  set_target_properties(earthbound PROPERTIES OUTPUT_NAME earthbound-ar)
endif()

# Ness as the icon, from the ROM
if(WIN32)
  set(ICON ${CMAKE_BINARY_DIR}/earthbound.ico)
  add_custom_command(OUTPUT ${ICON}
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tools/icon.py ${ICON} ${ROM}
    DEPENDS ${CMAKE_SOURCE_DIR}/tools/icon.py ${CMAKE_SOURCE_DIR}/tools/editable/arabic_pictures.py ${ROM}
    COMMENT "Drawing the icon" VERBATIM)
  target_sources(earthbound PRIVATE runtime/earthbound.rc)
  set_source_files_properties(runtime/earthbound.rc PROPERTIES OBJECT_DEPENDS ${ICON} COMPILE_OPTIONS "-I${CMAKE_BINARY_DIR}")
endif()

option(STATIC_SDL "Link SDL2 statically" ON)
if(STATIC_SDL)
  string(REPLACE "-mwindows" "" SDL_LIBS "${SDL2_STATIC_LDFLAGS}")
  string(REPLACE "-lSDL2main" "" SDL_LIBS "${SDL_LIBS}")
  separate_arguments(SDL_LIBS)
  target_link_libraries(earthbound PRIVATE -static ${SDL_LIBS})
else()
  target_link_libraries(earthbound PRIVATE ${SDL2_LINK_LIBRARIES})
endif()

option(WIN32_GUI "Build as a Windows GUI app (no console window)" ON)
if(WIN32_GUI)
  target_link_options(earthbound PRIVATE -mwindows)
else()
  add_executable(cputest tests/cputest.c runtime/apu/spc.c)      # see tools/cputest.py
  target_include_directories(cputest PRIVATE runtime ${GEN})
  target_compile_options(cputest PRIVATE -Wall -Wno-unused-function)
endif()

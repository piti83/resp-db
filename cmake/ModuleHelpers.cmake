# add_module(<name> SOURCES <files>... [HEADERS <files>...] [DEPS <modules>...])
#
# Static library. Files are listed explicitly (relative to the module directory).
#   include/  public headers (#include <name/header.hpp>), visible to dependants
#   src/      sources and private headers, visible only to the module
# Listing HEADERS is required for them to be picked up by format.
function(add_module name)
    cmake_parse_arguments(ARG "" "" "SOURCES;HEADERS;DEPS" ${ARGN})
    add_library(${name} STATIC ${ARG_SOURCES} ${ARG_HEADERS})
    target_include_directories(${name}
        PUBLIC  "${CMAKE_CURRENT_SOURCE_DIR}/include"
        PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
    # Use PUBLIC for a dependency that appears in public headers, PRIVATE otherwise.
    target_link_libraries(${name} PUBLIC ${ARG_DEPS} PRIVATE project_options)
endfunction()

# add_module_test(<module> SOURCES <files>...)
#
# Builds <module>_tests from the listed files and registers it with CTest.
function(add_module_test module)
    cmake_parse_arguments(ARG "" "" "SOURCES" ${ARGN})
    add_executable(${module}_tests ${ARG_SOURCES})
    target_link_libraries(${module}_tests PRIVATE ${module} project_options)
    add_test(NAME ${module}_tests COMMAND ${module}_tests)
endfunction()

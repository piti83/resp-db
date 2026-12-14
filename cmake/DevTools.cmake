# Developer targets: format, format-check, tidy, cppcheck.
# Call add_dev_targets() after all subdirectories are added: files are taken from the sources
# listed in the project's targets (no globbing).

function(_collect_targets dir out_var)
    get_property(targets DIRECTORY "${dir}" PROPERTY BUILDSYSTEM_TARGETS)
    get_property(subdirs DIRECTORY "${dir}" PROPERTY SUBDIRECTORIES)
    foreach(sub IN LISTS subdirs)
        _collect_targets("${sub}" sub_targets)
        list(APPEND targets ${sub_targets})
    endforeach()
    set(${out_var} ${targets} PARENT_SCOPE)
endfunction()

function(add_dev_targets)
    _collect_targets("${CMAKE_SOURCE_DIR}" targets)
    set(all_files "")
    set(cpp_files "")
    foreach(target IN LISTS targets)
        get_target_property(type ${target} TYPE)
        if(type STREQUAL "INTERFACE_LIBRARY")
            continue()
        endif()
        get_target_property(dir ${target} SOURCE_DIR)
        get_target_property(sources ${target} SOURCES)
        foreach(source IN LISTS sources)
            cmake_path(ABSOLUTE_PATH source BASE_DIRECTORY "${dir}" NORMALIZE OUTPUT_VARIABLE path)
            list(APPEND all_files "${path}")
            if(path MATCHES "\\.cpp$")
                list(APPEND cpp_files "${path}")
            endif()
        endforeach()
    endforeach()

    find_program(CLANG_FORMAT_PROGRAM NAMES clang-format-22 clang-format)
    find_program(CLANG_TIDY_PROGRAM NAMES clang-tidy-22 clang-tidy)
    find_program(CPPCHECK_PROGRAM cppcheck)

    if(CLANG_FORMAT_PROGRAM)
        add_custom_target(format
            COMMAND ${CLANG_FORMAT_PROGRAM} -i ${all_files}
            COMMENT "Formatting sources" COMMAND_EXPAND_LISTS VERBATIM)
        add_custom_target(format-check
            COMMAND ${CLANG_FORMAT_PROGRAM} --dry-run --Werror ${all_files}
            COMMENT "Checking formatting" COMMAND_EXPAND_LISTS VERBATIM)
    endif()

    if(CLANG_TIDY_PROGRAM)
        add_custom_target(tidy
            COMMAND ${CLANG_TIDY_PROGRAM} -p "${CMAKE_BINARY_DIR}" --quiet ${cpp_files}
            COMMENT "Running clang-tidy" COMMAND_EXPAND_LISTS USES_TERMINAL VERBATIM)
    endif()

    if(CPPCHECK_PROGRAM)
        add_custom_target(cppcheck
            COMMAND ${CPPCHECK_PROGRAM} --project=${CMAKE_BINARY_DIR}/compile_commands.json
                    --enable=warning,performance,portability --inline-suppr --error-exitcode=1 -q
            COMMENT "Running cppcheck" USES_TERMINAL VERBATIM)
    endif()
endfunction()

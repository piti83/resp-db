add_library(module2 STATIC
    src/hello.cpp
    include/module2/hello.hpp
)
target_include_directories(module2
    PUBLIC  include
    PRIVATE src
)
target_link_libraries(module2 PRIVATE project_options)

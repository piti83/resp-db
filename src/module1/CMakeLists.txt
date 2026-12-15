add_library(module1 STATIC
    src/add.cpp
    include/module1/add.hpp
)
target_include_directories(module1
    PUBLIC  include
    PRIVATE src
)
target_link_libraries(module1 PRIVATE project_options)

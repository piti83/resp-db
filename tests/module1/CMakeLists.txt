add_executable(module1_tests add_test.cpp)
target_link_libraries(module1_tests PRIVATE module1 project_options GTest::gtest_main)
gtest_discover_tests(module1_tests)

#include <gtest/gtest.h>
#include <module1/add.hpp>

TEST(Add, AddsTwoNumbers) {
    EXPECT_EQ(module1::Add(2, 3), 5);
}

#include <iostream>
#include <module1/add.hpp>
#include <module2/hello.hpp>

int main() {
    module2::Hello();
    std::cout << "1 + 2 = " << module1::Add(1, 2) << '\n';
}

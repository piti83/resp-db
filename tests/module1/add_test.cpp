#include <cstdlib>
#include <module1/add.hpp>

int main() {
    return module1::Add(2, 3) == 5 ? EXIT_SUCCESS : EXIT_FAILURE;
}

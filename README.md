# cpp-project-template

General purpose C++ project template: CMake with presets, a Docker toolchain image and a Python orchestrator (`dev.py`).
Modules are static libraries with an explicit public/private split, files are always listed explicitly (no globbing).

## Contents

- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Project layout](#project-layout)
- [Adding a module](#adding-a-module)
- [Adding a test](#adding-a-test)
- [CMake configuration](#cmake-configuration)
- [Presets](#presets)
- [dev.py](#devpy)
- [Docker image](#docker-image)
- [Code quality tools](#code-quality-tools)
- [Troubleshooting](#troubleshooting)

## Requirements

- Docker and Python 3.10+ (standard library only) - for the default workflow.
- Or, with `--local`: CMake >= 3.25, Ninja, g++ and/or clang++, optionally clang-format, clang-tidy, cppcheck, ccache.

## Quick start

```
./dev.py image    # build the Docker image (also built automatically on first use)
./dev.py test     # configure + build + run tests (preset gcc-debug)
./dev.py run      # build and run bin/app
./dev.py ci       # build, test, format-check, tidy
```

## Project layout

```
CMakeLists.txt          root: C++ standard, options, includes cmake/*, subdirectories
CMakePresets.json       compiler x build type presets
dev.py                  orchestrator (Docker by default)
Dockerfile              toolchain image
cmake/
  ProjectOptions.cmake  project_options target: warnings and sanitizers
  ModuleHelpers.cmake   add_module(), add_module_test()
  DevTools.cmake        add_dev_targets(): format, format-check, tidy, cppcheck
src/
  module1/              example module (Add)
    include/module1/    public headers   -> #include <module1/add.hpp>
    src/                sources and private headers
  module2/              example module (Hello)
  app/                  executable linking the modules
tests/
  module1/              tests, mirroring src/
```

Rules of the layout:

- Public headers live in `include/<module>/` and are included as `<module/header.hpp>`. The extra `<module>/`
  directory prevents name collisions between modules.
- Private headers live next to the sources in `src/` and are not visible to other modules.
- Tests only use the public API and mirror the structure of `src/`.
- Naming follows `.clang-tidy`: functions and types `CamelCase`, variables and namespaces `camelBack`.

## Adding a module

1. Create `src/<name>/include/<name>/<file>.hpp` and `src/<name>/src/<file>.cpp`.
2. Create `src/<name>/CMakeLists.txt`:
   ```cmake
   add_module(<name>
       SOURCES src/file.cpp
       HEADERS include/<name>/file.hpp
       DEPS other_module        # optional
   )
   ```
3. Add `add_subdirectory(<name>)` to `src/CMakeLists.txt`.
4. Link it where needed, e.g. `target_link_libraries(app PRIVATE <name> ...)` in `src/app/CMakeLists.txt`.

`add_module` details:

- Creates a static library named `<name>` linked with `project_options`.
- `include/` is a `PUBLIC` include directory, `src/` is `PRIVATE`.
- `DEPS` are linked `PUBLIC` (transitive). For a dependency used only in `.cpp` files, use
  `target_link_libraries(<name> PRIVATE dep)` in the module's `CMakeLists.txt` instead.
- All paths are relative to the module directory. List every file, including headers: `format` and `tidy`
  only process files that are listed in a target, so an unlisted file is silently skipped.

## Adding a test

Create `tests/<name>/CMakeLists.txt`:

```cmake
add_module_test(<name> SOURCES some_test.cpp)
```

and add `add_subdirectory(<name>)` to `tests/CMakeLists.txt`. This builds the executable `<name>_tests`, links it with
the module and `project_options` and registers it with CTest (`ctest` runs it; a non-zero exit code is a failure).
The example test is a plain `main` without a framework; to use GoogleTest or Catch2, change `add_module_test` in
`cmake/ModuleHelpers.cmake` (link the framework and use `gtest_discover_tests` or similar).

Tests are built when `BUILD_TESTING` is `ON` (default).

## CMake configuration

### Root `CMakeLists.txt`

- C++23, standard required, extensions off.
- Executables and test binaries go to `<build dir>/bin`.
- `compile_commands.json` is always generated (used by clang-tidy, cppcheck and clangd).
- ccache is used as a compiler launcher when found.

### Options

| Option | Default | Effect |
|---|---|---|
| `USE_ASAN` | `OFF` | AddressSanitizer |
| `USE_UBSAN` | `OFF` | UndefinedBehaviorSanitizer |
| `USE_TSAN` | `OFF` | ThreadSanitizer (cannot be combined with `USE_ASAN`: configure error) |
| `WARNINGS_AS_ERRORS` | `ON` | adds `-Werror` |
| `BUILD_TESTING` | `ON` | builds `tests/` and enables CTest |

### `project_options`

`cmake/ProjectOptions.cmake` defines an interface target that carries all project-wide flags. `add_module` and
`add_module_test` link it automatically; link it yourself in any hand-written target (as `app` does).

- Warnings: `-Wall -Wextra -Wpedantic -Wshadow -Wconversion` (+ `-Werror`).
- Sanitizers: `-fsanitize=<address|undefined|thread>` plus `-fno-omit-frame-pointer`, passed to compiler and linker.
- Flags are shared by gcc and clang. For compiler-specific flags use generator expressions such as
  `$<CXX_COMPILER_ID:GNU>`. For per-module flags use `target_compile_options` in that module's `CMakeLists.txt`.
- Debug/Release flags come from `CMAKE_BUILD_TYPE` set by the presets.

## Presets

`CMakePresets.json` contains only compiler x build type; sanitizers and other options are given on the command line
(see `dev.py`), which avoids a combinatorial explosion of presets.

| Preset | Compiler | Build type |
|---|---|---|
| `gcc-debug` | g++ | Debug |
| `gcc-release` | g++ | Release |
| `clang-debug` | clang++ | Debug |
| `clang-release` | clang++ | Release |

All presets use Ninja and the build directory `build/<preset>`. Hidden presets (`base`, `gcc`, `clang`, `debug`,
`release`) are building blocks; add a new variant by inheriting from them. Build and test presets with the same
names exist for IDEs.

Without `dev.py`:

```
cmake --preset gcc-debug
cmake --build --preset gcc-debug
ctest --preset gcc-debug
cmake --preset clang-debug -DUSE_ASAN=ON -B build/clang-debug-asan   # sanitizer in its own directory
```

## dev.py

```
./dev.py <command> [-p PRESET] [-s SANITIZER] [-D VAR=VALUE]... [--local] [-n]
```

### Commands

| Command | Action |
|---|---|
| `image` | build the Docker image |
| `configure` | `cmake --preset` |
| `build [-t TARGET]` | configure + build (optionally a single target) |
| `test` | configure + build + `ctest --output-on-failure` |
| `run [-- ARGS]` | build `app` and run `bin/app` with the arguments |
| `format` | clang-format in place |
| `format-check` | fail if formatting differs |
| `tidy` | clang-tidy (warnings are errors) |
| `cppcheck` | cppcheck |
| `ci` | test, then format-check and tidy |
| `shell` | interactive bash in the container |
| `clean [--all]` | remove the selected build directory, or all of `build/` |

### Options

- `-p, --preset` - one of the presets above; default `gcc-debug`.
- `-s, --sanitizer` - `asan`, `ubsan`, `asan-ubsan` or `tsan`. Each combination uses its own directory, e.g.
  `build/gcc-debug-asan-ubsan`, so switching never forces a rebuild.
- `-D VAR=VALUE` - extra CMake cache variable, repeatable. It persists in that build directory's cache; use `clean` to reset.
- `--local` - run on the host instead of Docker.
- `-n, --dry-run` - print the commands without running them.
- `DEV_IMAGE` environment variable - override the image name (default `cpp-project-template:dev`).

### Examples

```
./dev.py build -p clang-release
./dev.py test -p gcc-debug -s asan-ubsan
./dev.py test -p clang-debug -s tsan
./dev.py configure -p gcc-release -D WARNINGS_AS_ERRORS=OFF
./dev.py build -t module1
./dev.py run -p gcc-release -- --some-arg
./dev.py tidy -p clang-debug
./dev.py clean -p gcc-debug -s asan
./dev.py clean --all
```

### How Docker is used

Each command runs `docker run --rm` with the project mounted at `/workdir`, your uid/gid (so files in `build/` are
yours, not root's) and `CCACHE_DIR=/workdir/.cache/ccache` (cache persists between runs). The image is built
automatically if missing.

Do not mix Docker and `--local` in the same build directory: CMake caches absolute paths (`/workdir/...` vs your
host path). Use `clean` when switching.

## Docker image

`Dockerfile` is based on Ubuntu 26.04 and contains gcc 16, clang/lld/clang-tidy/clang-format 22, CMake, Ninja, ccache,
cppcheck, gcovr and gdb. Package versions are pinned via `ARG`s at the top.

Pinned versions age: when Ubuntu publishes an update the old version disappears from the archive and the build fails
with `Unable to satisfy dependencies`. Check the current version with `apt-cache madison <package>` inside
`ubuntu:26.04` and update the matching `ARG`.

## Code quality tools

Targets defined in `cmake/DevTools.cmake` by `add_dev_targets()` (called at the end of the root `CMakeLists.txt`);
a target exists only if its tool is found.

- `format`, `format-check` - clang-format over all listed sources and headers (config: `.clang-format`).
- `tidy` - clang-tidy over all listed `.cpp` files using `compile_commands.json` (config: `.clang-tidy`,
  `WarningsAsErrors: '*'`).
- `cppcheck` - warning, performance and portability checks.

The file list comes from the sources of the project's targets, not from globbing. Run them with `dev.py` or directly:
`cmake --build build/clang-debug --target tidy`.

Other configuration files: `.clangd` (editor/LSP), `.editorconfig` (LF line endings, matching `.gitattributes`),
`.gitignore` (`build/`, `.cache/`).

## Troubleshooting

- `env: 'python3\r'`: the file has CRLF line endings; this repo uses LF (see `.editorconfig`).
- `tidy` reports a deprecated check: a newer clang-tidy than the image's rejects a check listed in `.clang-tidy`;
  replace the check or use the image's version.
- `Unable to satisfy dependencies` while building the image: see [Docker image](#docker-image).
- New file not formatted or checked: it is not listed in `add_module` / `add_module_test` / `add_executable`.

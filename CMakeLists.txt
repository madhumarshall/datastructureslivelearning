cmake_minimum_required(VERSION 3.20)
project(DataStructuresVisualLearning LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_executable(dsvl_engine engine/main.cpp)
if(MSVC)
  target_compile_options(dsvl_engine PRIVATE /W4)
  target_link_libraries(dsvl_engine PRIVATE Psapi)
else()
  target_compile_options(dsvl_engine PRIVATE -Wall -Wextra -Wpedantic)
endif()

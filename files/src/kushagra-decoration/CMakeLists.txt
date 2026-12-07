cmake_minimum_required(VERSION 3.22)

project(kushagra-decoration VERSION 1.2.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_AUTOMOC ON)

find_package(ECM 6.0 REQUIRED NO_MODULE)
set(CMAKE_MODULE_PATH ${ECM_MODULE_PATH})

include(KDEInstallDirs)
include(KDECMakeSettings)
include(KDECompilerSettings NO_POLICY_SCOPE)

find_package(Qt6 REQUIRED COMPONENTS Core Gui)
find_package(KF6 REQUIRED COMPONENTS CoreAddons Config)
find_package(KDecoration3 REQUIRED)

add_library(kushagradecoration MODULE
    kushagrabutton.cpp
    kushagradecoration.cpp
)

set_target_properties(kushagradecoration PROPERTIES
    PREFIX ""
    OUTPUT_NAME "org.kushagra.decoration"
)

target_compile_options(kushagradecoration PRIVATE
    -Wall
    -Wextra
    -Werror
)

target_link_libraries(kushagradecoration
    PRIVATE
        KDecoration3::KDecoration
        KF6::CoreAddons
        KF6::ConfigCore
        Qt6::Gui
)

install(
    TARGETS kushagradecoration
    DESTINATION "${KDE_INSTALL_PLUGINDIR}/${KDECORATION_PLUGIN_DIR}"
)

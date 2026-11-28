cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr 4.5.0 REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(last_look_e84)

target_include_directories(app PRIVATE ../include ../e84)
zephyr_linker_sources(ROM_START align_rom_start.ld)
target_sources(app PRIVATE
    main.c
    ../e84/room_board.c
    ../src/desk_diff.c
    ../src/room_fsm.c
    ../src/sensor_hal.c
    ../src/protocol_json.c
)

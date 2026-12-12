idf_component_register(
    SRCS
        "main.c"
        "wifi_manager.c"
        "time_sync.c"
        "json_writer.c"
        "event_log.c"
        "settings.c"
        "demo_home.c"
        "library.c"
        "engine.c"
        "mqtt_link.c"
        "ai_watch.c"
        "button.c"
        "web_server.c"
    INCLUDE_DIRS "."
    PRIV_REQUIRES esp_app_format esp_wifi esp_netif esp_event esp_timer esp_http_server
                  esp_partition esp_driver_gpio nvs_flash
)

# Web pages are gzipped at build time and served with "Content-Encoding: gzip".
# Each one is embedded as _binary_<name>_gz_start / _end (e.g. demo_html_gz).
idf_build_get_property(python PYTHON)
function(embed_gzipped_asset src)
    get_filename_component(name "${src}" NAME)
    set(in "${CMAKE_CURRENT_SOURCE_DIR}/${src}")
    set(out "${CMAKE_CURRENT_BINARY_DIR}/${name}.gz")
    add_custom_command(OUTPUT "${out}"
        COMMAND "${python}" "${CMAKE_CURRENT_SOURCE_DIR}/../tools/gzip_asset.py" "${in}" "${out}"
        DEPENDS "${in}" "${CMAKE_CURRENT_SOURCE_DIR}/../tools/gzip_asset.py"
        VERBATIM)
    target_add_binary_data(${COMPONENT_LIB} "${out}" BINARY)
endfunction()

embed_gzipped_asset("web/demo.html")
embed_gzipped_asset("web/admin.html")
# The demo page's font, Space Grotesk (latin subset, weights 400-700; SIL Open Font License, see
# web/fonts/SpaceGrotesk-OFL.txt), served as is: WOFF2 is already compressed.
target_add_binary_data(${COMPONENT_LIB} "web/fonts/SpaceGrotesk-latin.woff2" BINARY)

# Demo home tables: demo/demo_home.json -> demo_data.c (validated by the generator).
set(demo_json "${CMAKE_CURRENT_SOURCE_DIR}/../demo/demo_home.json")
set(demo_c "${CMAKE_CURRENT_BINARY_DIR}/demo_data.c")
add_custom_command(OUTPUT "${demo_c}"
    COMMAND "${python}" "${CMAKE_CURRENT_SOURCE_DIR}/../tools/gen_demo.py" "${demo_json}" "${demo_c}"
    DEPENDS "${demo_json}" "${CMAKE_CURRENT_SOURCE_DIR}/../tools/gen_demo.py"
    VERBATIM)
target_sources(${COMPONENT_LIB} PRIVATE "${demo_c}")

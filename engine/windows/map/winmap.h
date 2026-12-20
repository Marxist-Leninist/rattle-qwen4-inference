#ifndef QW_WINMAP_H
#define QW_WINMAP_H
#include <stdint.h>
#include <stddef.h>
#ifdef _WIN32
#define QW_API __declspec(dllexport)
#else
#define QW_API
#endif
/* Non-copyable, zero-init before open, externally synchronized. */
typedef struct {
    void *file, *mapping;
    uint64_t size;
    uint32_t granularity, views;
} qw_map;
typedef struct {
    void *base;
    const uint8_t *data;
    uint64_t bytes;
    qw_map *owner;
} qw_view;
QW_API uint32_t qw_map_open(qw_map *, const uint16_t *path, uint64_t expected_bytes);
QW_API uint32_t qw_map_view(qw_map *, uint64_t offset, uint64_t bytes, qw_view *);
QW_API uint32_t qw_view_span(const qw_view *, uint64_t offset, uint64_t bytes, const uint8_t **out);
QW_API uint32_t qw_view_close(qw_view *);
QW_API uint32_t qw_map_close(qw_map *);
QW_API uint32_t qw_clock_info(uint64_t *ticks_hz);
QW_API uint32_t qw_clock_now(uint64_t *ticks);
#endif

#include "winmap.h"
#ifdef QW_SELFTEST
#include "winmock.h"
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

/* Keep both OS handles for the lifetime of read views. */
static uint32_t winerr(uint32_t fallback) {
    DWORD e = GetLastError();
    return e ? e : fallback;
}
static uint32_t close_error(HANDLE h) {
    return CloseHandle(h) ? ERROR_SUCCESS : winerr(ERROR_INVALID_HANDLE);
}
QW_API uint32_t qw_map_open(qw_map *m, const uint16_t *path, uint64_t expected) {
    if (!m || !path || !*path || m->file || m->mapping || m->views)
        return ERROR_INVALID_PARAMETER;
    SYSTEM_INFO sys;
    GetSystemInfo(&sys);
    if (!sys.dwAllocationGranularity)
        return ERROR_INVALID_DATA;
    HANDLE file = CreateFileW((const WCHAR *)path, GENERIC_READ, FILE_SHARE_READ,
        NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE)
        return winerr(ERROR_INVALID_HANDLE);
    uint32_t rc;
    LARGE_INTEGER length;
    if (GetFileType(file) != FILE_TYPE_DISK) {
        rc = ERROR_INVALID_DATA;
    } else if (!GetFileSizeEx(file,&length)) {
        rc = winerr(ERROR_INVALID_DATA);
    } else if (length.QuadPart <= 0 || (expected && (uint64_t)length.QuadPart != expected)) {
        rc = ERROR_INVALID_DATA;
    } else {
        HANDLE map = CreateFileMappingW(file,NULL,PAGE_READONLY,0,0,NULL);
        if (map) {
            m->file=file; m->mapping=map; m->size=(uint64_t)length.QuadPart;
            m->granularity=sys.dwAllocationGranularity;
            return ERROR_SUCCESS;
        }
        rc=winerr(ERROR_INVALID_DATA);
    }
    /* If cleanup itself fails, retain ownership so the caller can close/retry. */
    if (close_error(file)) m->file=file;
    return rc;
}
QW_API uint32_t qw_map_view(qw_map *m, uint64_t off, uint64_t n, qw_view *v) {
    if (!m || !v || v->base || v->data || v->owner || !m->file || !m->mapping ||
        !m->granularity || !n || m->views==UINT32_MAX)
        return ERROR_INVALID_PARAMETER;
    if (off>m->size || n>m->size-off)
        return ERROR_HANDLE_EOF;
    uint64_t delta=off % m->granularity;
    uint64_t base=off-delta;
    if (n>SIZE_MAX-delta)
        return ERROR_ARITHMETIC_OVERFLOW;
    void *p=MapViewOfFile(m->mapping,FILE_MAP_READ,(DWORD)(base>>32),(DWORD)base,(SIZE_T)(delta+n));
    if (!p)
        return winerr(ERROR_INVALID_DATA);
    v->base=p; v->data=(const uint8_t *)p+(size_t)delta; v->bytes=n; v->owner=m;
    ++m->views;
    return ERROR_SUCCESS;
}
QW_API uint32_t qw_view_span(const qw_view *v, uint64_t offset, uint64_t bytes, const uint8_t **out) {
    if (!out) return ERROR_INVALID_PARAMETER;
    *out=NULL;
    if (!v || !v->base || !v->owner || !v->data || !bytes) return ERROR_INVALID_PARAMETER;
    if (offset>v->bytes || bytes>v->bytes-offset || offset>SIZE_MAX) return ERROR_HANDLE_EOF;
    *out=v->data+(size_t)offset;
    return ERROR_SUCCESS;
}
QW_API uint32_t qw_view_close(qw_view *v) {
    if (!v) return ERROR_INVALID_PARAMETER;
    if (!v->base && !v->owner) return ERROR_SUCCESS;
    if (!v->base || !v->owner || !v->owner->views) return ERROR_INVALID_PARAMETER;
    if (!UnmapViewOfFile(v->base)) return winerr(ERROR_INVALID_DATA);
    --v->owner->views;
    v->base=NULL;v->data=NULL;v->bytes=0;v->owner=NULL;
    return ERROR_SUCCESS;
}
QW_API uint32_t qw_map_close(qw_map *m) {
    if (!m) return ERROR_INVALID_PARAMETER;
    if (m->views) return ERROR_BUSY;
    if (m->mapping) {
        uint32_t e=close_error(m->mapping);
        if (e) return e;
        m->mapping=NULL;
    }
    if (m->file) {
        uint32_t e=close_error(m->file);
        if(e) return e;
        m->file=NULL;
    }
    m->size=0; m->granularity=0;
    return ERROR_SUCCESS;
}
QW_API uint32_t qw_clock_info(uint64_t *out) {
    LARGE_INTEGER hz;
    if (!out) return ERROR_INVALID_PARAMETER;
    if (!QueryPerformanceFrequency(&hz)) return winerr(ERROR_INVALID_DATA);
    if(hz.QuadPart<=0) return ERROR_INVALID_DATA;
    *out=(uint64_t)hz.QuadPart;
    return ERROR_SUCCESS;
}
QW_API uint32_t qw_clock_now(uint64_t *out) {
    LARGE_INTEGER tick;
    if (!out) return ERROR_INVALID_PARAMETER;
    if (!QueryPerformanceCounter(&tick)) return winerr(ERROR_INVALID_DATA);
    if(tick.QuadPart<0) return ERROR_INVALID_DATA;
    *out=(uint64_t)tick.QuadPart;
    return ERROR_SUCCESS;
}

/*
 * Ounce2NX Windows shader compiler: route C/C++ allocations (uam's Mesa
 * front end and the nv50 codegen, including libstdc++'s operator new/delete)
 * through mimalloc with the linker's --wrap.
 *
 * Objects allocated by the CRT directly (for example strdup or _fullpath
 * inside msvcrt) still reach free/realloc here; mi_is_in_heap_region tells
 * those apart so they go back to the CRT's own allocator.
 */
#include <stddef.h>
#include <mimalloc.h>

void* __real_malloc(size_t size);
void* __real_calloc(size_t count, size_t size);
void* __real_realloc(void* p, size_t size);
void __real_free(void* p);
char* __real_strdup(const char* s);
char* __real__strdup(const char* s);
size_t __real__msize(void* p);

void* __wrap_malloc(size_t size)
{
    return mi_malloc(size);
}

void* __wrap_calloc(size_t count, size_t size)
{
    return mi_calloc(count, size);
}

void* __wrap_realloc(void* p, size_t size)
{
    if (p == NULL || mi_is_in_heap_region(p)) {
        return mi_realloc(p, size);
    }
    return __real_realloc(p, size);
}

void __wrap_free(void* p)
{
    if (p == NULL) {
        return;
    }
    if (mi_is_in_heap_region(p)) {
        mi_free(p);
    } else {
        __real_free(p);
    }
}

char* __wrap_strdup(const char* s)
{
    return mi_strdup(s);
}

char* __wrap__strdup(const char* s)
{
    return mi_strdup(s);
}

size_t __wrap__msize(void* p)
{
    if (p != NULL && mi_is_in_heap_region(p)) {
        return mi_usable_size(p);
    }
    return __real__msize(p);
}

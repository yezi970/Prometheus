/*
 * save_parser.c - Fast Binary Save File Parser Implementation
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * C11-compatible implementation providing endian-aware integer/floating-point
 * reading, string extraction, memory-mapped file I/O, and struct unpacking.
 *
 * Build with: gcc -std=c11 -O3 -fPIC -shared -o libsave_parser.so save_parser.c
 * Test with:  gcc -std=c11 -DTEST -o test_save_parser save_parser.c && ./test_save_parser
 */

#include "save_parser.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#endif

/* ==========================================================================
 * Internal helpers
 * ========================================================================== */

/* Return 1 if offset + size exceeds buffer, 0 if safe */
static inline int exceeds_bounds(size_t data_length, size_t offset, size_t size) {
    return (offset > data_length) || (size > data_length - offset);
}

/* ==========================================================================
 * Bounds check (public API)
 * ========================================================================== */

int sp_bounds_check(size_t data_length, size_t offset, size_t size) {
    if (data_length == 0) return 0;
    if (offset >= data_length) return 0;
    if (offset + size > data_length) return 0;
    return 1;
}

/* ==========================================================================
 * Error string
 * ========================================================================== */

const char *sp_strerror(int status) {
    switch (status) {
        case SP_OK:             return "Success";
        case SP_ERR_NULL_DATA:  return "Null data pointer";
        case SP_ERR_BOUNDS:     return "Offset out of bounds";
        case SP_ERR_FILE_OPEN:  return "Cannot open file";
        case SP_ERR_FILE_READ:  return "File read error";
        case SP_ERR_MMAP_FAIL:  return "Memory map failed";
        case SP_ERR_INVALID_ARG:return "Invalid argument";
        default:                return "Unknown error";
    }
}

/* ==========================================================================
 * Unsigned integer readers
 * ========================================================================== */

uint8_t sp_read_uint8(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 1)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return data[offset];
}

uint16_t sp_read_uint16_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 2)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return (uint16_t)data[offset]
         | ((uint16_t)data[offset + 1] << 8);
}

uint16_t sp_read_uint16_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 2)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return ((uint16_t)data[offset] << 8)
         | (uint16_t)data[offset + 1];
}

uint32_t sp_read_uint32_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 4)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return (uint32_t)data[offset]
         | ((uint32_t)data[offset + 1] << 8)
         | ((uint32_t)data[offset + 2] << 16)
         | ((uint32_t)data[offset + 3] << 24);
}

uint32_t sp_read_uint32_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 4)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return ((uint32_t)data[offset] << 24)
         | ((uint32_t)data[offset + 1] << 16)
         | ((uint32_t)data[offset + 2] << 8)
         | (uint32_t)data[offset + 3];
}

uint64_t sp_read_uint64_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 8)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return (uint64_t)data[offset]
         | ((uint64_t)data[offset + 1] << 8)
         | ((uint64_t)data[offset + 2] << 16)
         | ((uint64_t)data[offset + 3] << 24)
         | ((uint64_t)data[offset + 4] << 32)
         | ((uint64_t)data[offset + 5] << 40)
         | ((uint64_t)data[offset + 6] << 48)
         | ((uint64_t)data[offset + 7] << 56);
}

uint64_t sp_read_uint64_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    if (data == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (exceeds_bounds(length, offset, 8)) {
        if (status) *status = SP_ERR_BOUNDS;
        return 0;
    }
    if (status) *status = SP_OK;
    return ((uint64_t)data[offset] << 56)
         | ((uint64_t)data[offset + 1] << 48)
         | ((uint64_t)data[offset + 2] << 40)
         | ((uint64_t)data[offset + 3] << 32)
         | ((uint64_t)data[offset + 4] << 24)
         | ((uint64_t)data[offset + 5] << 16)
         | ((uint64_t)data[offset + 6] << 8)
         | (uint64_t)data[offset + 7];
}

/* ==========================================================================
 * Signed integer readers
 * ========================================================================== */

int8_t sp_read_int8(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int8_t)sp_read_uint8(data, length, offset, status);
}

int16_t sp_read_int16_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int16_t)sp_read_uint16_le(data, length, offset, status);
}

int16_t sp_read_int16_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int16_t)sp_read_uint16_be(data, length, offset, status);
}

int32_t sp_read_int32_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int32_t)sp_read_uint32_le(data, length, offset, status);
}

int32_t sp_read_int32_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int32_t)sp_read_uint32_be(data, length, offset, status);
}

int64_t sp_read_int64_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int64_t)sp_read_uint64_le(data, length, offset, status);
}

int64_t sp_read_int64_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    return (int64_t)sp_read_uint64_be(data, length, offset, status);
}

/* ==========================================================================
 * Floating-point readers
 * ========================================================================== */

float sp_read_float_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    int st = SP_OK;
    uint32_t raw = sp_read_uint32_le(data, length, offset, &st);
    if (status) *status = st;
    if (st != SP_OK) return 0.0f;
    float result;
    memcpy(&result, &raw, sizeof(result));
    return result;
}

float sp_read_float_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    int st = SP_OK;
    uint32_t raw = sp_read_uint32_be(data, length, offset, &st);
    if (status) *status = st;
    if (st != SP_OK) return 0.0f;
    float result;
    memcpy(&result, &raw, sizeof(result));
    return result;
}

double sp_read_double_le(const uint8_t *data, size_t length, size_t offset, int *status) {
    int st = SP_OK;
    uint64_t raw = sp_read_uint64_le(data, length, offset, &st);
    if (status) *status = st;
    if (st != SP_OK) return 0.0;
    double result;
    memcpy(&result, &raw, sizeof(result));
    return result;
}

double sp_read_double_be(const uint8_t *data, size_t length, size_t offset, int *status) {
    int st = SP_OK;
    uint64_t raw = sp_read_uint64_be(data, length, offset, &st);
    if (status) *status = st;
    if (st != SP_OK) return 0.0;
    double result;
    memcpy(&result, &raw, sizeof(result));
    return result;
}

/* ==========================================================================
 * String and raw data readers
 * ========================================================================== */

size_t sp_read_string(const uint8_t *data, size_t length, size_t offset,
                      size_t max_len, char *out_buf, int *status) {
    if (data == NULL || out_buf == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (max_len == 0) {
        out_buf[0] = '\0';
        if (status) *status = SP_OK;
        return 0;
    }
    /* Clamp copy length to what's available in buffer */
    size_t copy_len = max_len;
    if (exceeds_bounds(length, offset, copy_len)) {
        copy_len = (offset < length) ? (length - offset) : 0;
        if (status) *status = SP_ERR_BOUNDS;
    } else {
        if (status) *status = SP_OK;
    }
    if (copy_len > 0) {
        memcpy(out_buf, data + offset, copy_len);
    }
    out_buf[copy_len] = '\0';
    return copy_len;
}

size_t sp_read_cstring(const uint8_t *data, size_t length, size_t offset,
                       size_t max_len, char *out_buf, int *status) {
    if (data == NULL || out_buf == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (max_len == 0) {
        out_buf[0] = '\0';
        if (status) *status = SP_OK;
        return 0;
    }
    /* Determine safe scan limit */
    size_t scan_limit = max_len;
    size_t available = (offset < length) ? (length - offset) : 0;
    if (scan_limit > available) {
        scan_limit = available;
    }
    size_t i;
    for (i = 0; i < scan_limit; i++) {
        uint8_t byte = data[offset + i];
        out_buf[i] = (char)byte;
        if (byte == '\0') {
            if (status) *status = SP_OK;
            return i;  /* null terminator found, string copied excluding it */
        }
    }
    /* No null terminator found within scan_limit */
    out_buf[scan_limit] = '\0';
    if (status) *status = SP_OK;
    return scan_limit;
}

size_t sp_read_bytes(const uint8_t *data, size_t length, size_t offset,
                     size_t count, uint8_t *out_buf, int *status) {
    if (data == NULL || out_buf == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (count == 0) {
        if (status) *status = SP_OK;
        return 0;
    }
    if (exceeds_bounds(length, offset, count)) {
        size_t avail = (offset < length) ? (length - offset) : 0;
        if (avail > 0) memcpy(out_buf, data + offset, avail);
        if (status) *status = SP_ERR_BOUNDS;
        return avail;
    }
    memcpy(out_buf, data + offset, count);
    if (status) *status = SP_OK;
    return count;
}

/* ==========================================================================
 * Memory-mapped file I/O
 * ========================================================================== */

#ifndef _WIN32
/* POSIX implementation */

int sp_mmap_file(const char *filepath, const uint8_t **out_data, size_t *out_length) {
    if (filepath == NULL || out_data == NULL || out_length == NULL) {
        return SP_ERR_INVALID_ARG;
    }

    int fd = open(filepath, O_RDONLY);
    if (fd < 0) {
        return SP_ERR_FILE_OPEN;
    }

    struct stat st;
    if (fstat(fd, &st) < 0) {
        close(fd);
        return SP_ERR_FILE_READ;
    }

    size_t file_size = (size_t)st.st_size;
    if (file_size == 0) {
        close(fd);
        *out_data = NULL;
        *out_length = 0;
        return SP_OK;
    }

    void *mapped = mmap(NULL, file_size, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);

    if (mapped == MAP_FAILED) {
        return SP_ERR_MMAP_FAIL;
    }

    /* Advise sequential access for performance */
    madvise(mapped, file_size, MADV_SEQUENTIAL);

    *out_data = (const uint8_t *)mapped;
    *out_length = file_size;
    return SP_OK;
}

void sp_munmap(const uint8_t *data, size_t length) {
    if (data != NULL && length > 0) {
        munmap((void *)data, length);
    }
}

#else
/* Windows implementation */

int sp_mmap_file(const char *filepath, const uint8_t **out_data, size_t *out_length) {
    if (filepath == NULL || out_data == NULL || out_length == NULL) {
        return SP_ERR_INVALID_ARG;
    }

    HANDLE hFile = CreateFileA(filepath, GENERIC_READ, FILE_SHARE_READ,
                               NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (hFile == INVALID_HANDLE_VALUE) {
        return SP_ERR_FILE_OPEN;
    }

    LARGE_INTEGER liSize;
    if (!GetFileSizeEx(hFile, &liSize)) {
        CloseHandle(hFile);
        return SP_ERR_FILE_READ;
    }

    size_t file_size = (size_t)liSize.QuadPart;
    if (file_size == 0) {
        CloseHandle(hFile);
        *out_data = NULL;
        *out_length = 0;
        return SP_OK;
    }

    HANDLE hMapping = CreateFileMappingA(hFile, NULL, PAGE_READONLY, 0, 0, NULL);
    if (hMapping == NULL) {
        CloseHandle(hFile);
        return SP_ERR_MMAP_FAIL;
    }

    void *mapped = MapViewOfFile(hMapping, FILE_MAP_READ, 0, 0, file_size);
    CloseHandle(hMapping);
    CloseHandle(hFile);

    if (mapped == NULL) {
        return SP_ERR_MMAP_FAIL;
    }

    *out_data = (const uint8_t *)mapped;
    *out_length = file_size;
    return SP_OK;
}

void sp_munmap(const uint8_t *data, size_t length) {
    (void)length;
    if (data != NULL) {
        UnmapViewOfFile((void *)data);
    }
}

#endif

/* ==========================================================================
 * Struct unpacking
 * ========================================================================== */

size_t sp_unpack_struct_le(const uint8_t *data, size_t length, size_t offset,
                           const uint8_t *field_sizes, size_t num_fields,
                           uint64_t *out_values, int *status) {
    if (data == NULL || field_sizes == NULL || out_values == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (num_fields == 0) {
        if (status) *status = SP_OK;
        return 0;
    }
    size_t consumed = 0;
    for (size_t i = 0; i < num_fields; i++) {
        uint8_t fsize = field_sizes[i];
        if (fsize == 0) {
            out_values[i] = 0;
            continue;
        }
        if (exceeds_bounds(length, offset + consumed, fsize)) {
            /* partial read on bounds error */
            uint64_t val = 0;
            size_t avail = (offset + consumed < length)
                           ? (length - offset - consumed) : 0;
            for (size_t b = 0; b < avail && b < fsize; b++) {
                val |= ((uint64_t)data[offset + consumed + b]) << (b * 8);
            }
            out_values[i] = val;
            consumed += avail;
            if (status) *status = SP_ERR_BOUNDS;
            return consumed;
        }
        /* Read little-endian field */
        uint64_t val = 0;
        for (size_t b = 0; b < fsize; b++) {
            val |= ((uint64_t)data[offset + consumed + b]) << (b * 8);
        }
        out_values[i] = val;
        consumed += fsize;
    }
    if (status) *status = SP_OK;
    return consumed;
}

size_t sp_unpack_struct_be(const uint8_t *data, size_t length, size_t offset,
                           const uint8_t *field_sizes, size_t num_fields,
                           uint64_t *out_values, int *status) {
    if (data == NULL || field_sizes == NULL || out_values == NULL) {
        if (status) *status = SP_ERR_NULL_DATA;
        return 0;
    }
    if (num_fields == 0) {
        if (status) *status = SP_OK;
        return 0;
    }
    size_t consumed = 0;
    for (size_t i = 0; i < num_fields; i++) {
        uint8_t fsize = field_sizes[i];
        if (fsize == 0) {
            out_values[i] = 0;
            continue;
        }
        if (exceeds_bounds(length, offset + consumed, fsize)) {
            uint64_t val = 0;
            size_t avail = (offset + consumed < length)
                           ? (length - offset - consumed) : 0;
            for (size_t b = 0; b < avail && b < fsize; b++) {
                val = (val << 8) | (uint64_t)data[offset + consumed + b];
            }
            out_values[i] = val;
            consumed += avail;
            if (status) *status = SP_ERR_BOUNDS;
            return consumed;
        }
        /* Read big-endian field */
        uint64_t val = 0;
        for (size_t b = 0; b < fsize; b++) {
            val = (val << 8) | (uint64_t)data[offset + consumed + b];
        }
        out_values[i] = val;
        consumed += fsize;
    }
    if (status) *status = SP_OK;
    return consumed;
}

/* ==========================================================================
 * Test harness
 * ========================================================================== */

#ifdef TEST
#include <assert.h>
#include <math.h>

int main(void) {
    int status = -999;
    printf("=== save_parser Test Suite ===\n\n");

    /* Test buffer with known values */
    uint8_t buf[64] = {
        0x42,                                           /* offset 0: uint8 = 0x42 */
        0x34, 0x12,                                     /* offset 1: uint16_le = 0x1234 */
        0x12, 0x34,                                     /* offset 3: uint16_be = 0x1234 */
        0x78, 0x56, 0x34, 0x12,                         /* offset 5: uint32_le = 0x12345678 */
        0x12, 0x34, 0x56, 0x78,                         /* offset 9: uint32_be = 0x12345678 */
        0xEF, 0xCD, 0xAB, 0x89, 0x67, 0x45, 0x23, 0x01, /* offset 13: uint64_le = 0x0123456789ABCDEF */
        0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF, /* offset 21: uint64_be */
        0x00, 0x00, 0x80, 0x3F,                         /* offset 29: float_le = 1.0 */
        0x48, 0x65, 0x6C, 0x6C, 0x6F, 0x00,             /* offset 33: "Hello\0" */
        0x01, 0x00, 0x02, 0x00,                         /* offset 39: struct fields */
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00
    };
    const size_t buf_len = sizeof(buf);

    /* --- Unsigned integer tests --- */
    printf("1. Unsigned integers:\n");

    assert(sp_read_uint8(buf, buf_len, 0, &status) == 0x42 && status == SP_OK);
    printf("   uint8 @0 = 0x42  ✓\n");

    assert(sp_read_uint16_le(buf, buf_len, 1, &status) == 0x1234 && status == SP_OK);
    printf("   uint16_le @1 = 0x1234  ✓\n");

    assert(sp_read_uint16_be(buf, buf_len, 3, &status) == 0x1234 && status == SP_OK);
    printf("   uint16_be @3 = 0x1234  ✓\n");

    assert(sp_read_uint32_le(buf, buf_len, 5, &status) == 0x12345678 && status == SP_OK);
    printf("   uint32_le @5 = 0x12345678  ✓\n");

    assert(sp_read_uint32_be(buf, buf_len, 9, &status) == 0x12345678 && status == SP_OK);
    printf("   uint32_be @9 = 0x12345678  ✓\n");

    assert(sp_read_uint64_le(buf, buf_len, 13, &status) == 0x0123456789ABCDEFULL && status == SP_OK);
    printf("   uint64_le @13 = 0x0123456789ABCDEF  ✓\n");

    assert(sp_read_uint64_be(buf, buf_len, 21, &status) == 0x0123456789ABCDEFULL && status == SP_OK);
    printf("   uint64_be @21 = 0x0123456789ABCDEF  ✓\n");

    /* Signed integer tests */
    printf("\n2. Signed integers:\n");
    assert(sp_read_int8(buf, buf_len, 0, &status) == (int8_t)0x42 && status == SP_OK);
    printf("   int8 @0 = 0x42  ✓\n");

    assert(sp_read_int16_le(buf, buf_len, 1, &status) == (int16_t)0x1234 && status == SP_OK);
    printf("   int16_le @1 = 0x1234  ✓\n");

    assert(sp_read_int32_le(buf, buf_len, 5, &status) == (int32_t)0x12345678 && status == SP_OK);
    printf("   int32_le @5 = 0x12345678  ✓\n");

    /* Float tests */
    printf("\n3. Floating point:\n");
    float f_val = sp_read_float_le(buf, buf_len, 29, &status);
    assert(status == SP_OK && fabsf(f_val - 1.0f) < 0.0001f);
    printf("   float_le @29 = %f  ✓\n", (double)f_val);

    /* String test */
    printf("\n4. Strings:\n");
    char strbuf[32];
    size_t slen = sp_read_cstring(buf, buf_len, 33, 6, strbuf, &status);
    assert(status == SP_OK && strcmp(strbuf, "Hello") == 0 && slen == 5);
    printf("   cstring @33 = \"%s\" (len=%zu)  ✓\n", strbuf, slen);

    slen = sp_read_string(buf, buf_len, 33, 5, strbuf, &status);
    assert(status == SP_OK && memcmp(strbuf, "Hello", 5) == 0 && slen == 5);
    printf("   string @33 (5 bytes) = \"%s\"  ✓\n", strbuf);

    /* Raw bytes */
    printf("\n5. Raw bytes:\n");
    uint8_t rawbuf[4];
    size_t rlen = sp_read_bytes(buf, buf_len, 1, 4, rawbuf, &status);
    assert(status == SP_OK && rlen == 4);
    assert(rawbuf[0] == 0x34 && rawbuf[1] == 0x12 && rawbuf[2] == 0x12 && rawbuf[3] == 0x34);
    printf("   bytes @1 len=4 = [0x34, 0x12, 0x12, 0x34]  ✓\n");

    /* Struct unpacking */
    printf("\n6. Struct unpacking:\n");
    uint8_t fields[] = {2, 1, 2, 1};  /* 2-byte, 1-byte, 2-byte, 1-byte */
    uint64_t values[4];
    size_t consumed = sp_unpack_struct_le(buf, buf_len, 39, fields, 4, values, &status);
    assert(status == SP_OK && consumed == 6);
    assert(values[0] == 0x0001);  /* bytes: 0x01, 0x00 -> le = 1 */
    assert(values[1] == 0x02);
    assert(values[2] == 0x0000);  /* bytes: 0x00, 0x00 -> le = 0 */
    assert(values[3] == 0x00);
    printf("   unpack_le @39 consumed=%zu  ✓\n", consumed);

    /* Bounds checking */
    printf("\n7. Bounds checking:\n");
    assert(sp_bounds_check(buf_len, 0, 64) == 1);
    assert(sp_bounds_check(buf_len, 63, 1) == 1);
    assert(sp_bounds_check(buf_len, 63, 2) == 0);
    assert(sp_bounds_check(buf_len, 64, 1) == 0);
    printf("   bounds_check tests passed  ✓\n");

    /* Error cases */
    printf("\n8. Error cases:\n");
    sp_read_uint8(NULL, buf_len, 0, &status);
    assert(status == SP_ERR_NULL_DATA);
    printf("   NULL data -> SP_ERR_NULL_DATA  ✓\n");

    sp_read_uint32_le(buf, buf_len, 62, &status);
    assert(status == SP_ERR_BOUNDS);
    printf("   OOB read -> SP_ERR_BOUNDS  ✓\n");

    /* Error string */
    printf("\n9. Error strings:\n");
    assert(strcmp(sp_strerror(SP_OK), "Success") == 0);
    assert(strcmp(sp_strerror(SP_ERR_BOUNDS), "Offset out of bounds") == 0);
    printf("   strerror works  ✓\n");

    printf("\n=== All tests passed! ===\n");
    return 0;
}
#endif /* TEST */

/*
 * save_parser.h - Fast Binary Save File Parser
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * Provides high-performance binary parsing primitives for reading
 * integers, floats, strings, and raw blocks from save file buffers.
 * All functions operate on const uint8_t* data with size_t length
 * for safe bounds-checked access.
 *
 * C11 compatible. Export symbols for Python ctypes binding.
 */

#ifndef SAVE_PARSER_H
#define SAVE_PARSER_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* --- Status codes --- */
#define SP_OK                0
#define SP_ERR_NULL_DATA    -1
#define SP_ERR_BOUNDS       -2
#define SP_ERR_FILE_OPEN    -3
#define SP_ERR_FILE_READ    -4
#define SP_ERR_MMAP_FAIL    -5
#define SP_ERR_INVALID_ARG  -6

/* --- Integer reading (unsigned) --- */

/* Read unsigned 8-bit integer at offset (always safe, returns 0 on bounds) */
uint8_t sp_read_uint8(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 16-bit little-endian integer */
uint16_t sp_read_uint16_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 16-bit big-endian integer */
uint16_t sp_read_uint16_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 32-bit little-endian integer */
uint32_t sp_read_uint32_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 32-bit big-endian integer */
uint32_t sp_read_uint32_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 64-bit little-endian integer */
uint64_t sp_read_uint64_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read unsigned 64-bit big-endian integer */
uint64_t sp_read_uint64_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* --- Integer reading (signed) --- */

/* Read signed 8-bit integer */
int8_t sp_read_int8(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 16-bit little-endian integer */
int16_t sp_read_int16_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 16-bit big-endian integer */
int16_t sp_read_int16_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 32-bit little-endian integer */
int32_t sp_read_int32_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 32-bit big-endian integer */
int32_t sp_read_int32_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 64-bit little-endian integer */
int64_t sp_read_int64_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read signed 64-bit big-endian integer */
int64_t sp_read_int64_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* --- Floating-point reading --- */

/* Read 32-bit IEEE 754 float (little-endian) */
float sp_read_float_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read 32-bit IEEE 754 float (big-endian) */
float sp_read_float_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read 64-bit IEEE 754 double (little-endian) */
double sp_read_double_le(const uint8_t *data, size_t length, size_t offset, int *status);

/* Read 64-bit IEEE 754 double (big-endian) */
double sp_read_double_be(const uint8_t *data, size_t length, size_t offset, int *status);

/* --- String and raw data reading --- */

/*
 * Read a fixed-length string from the buffer.
 * Copies up to max_len bytes into out_buf, always null-terminates.
 * Returns the number of bytes copied (excluding null terminator).
 * out_buf must be at least max_len + 1 bytes.
 */
size_t sp_read_string(const uint8_t *data, size_t length, size_t offset,
                      size_t max_len, char *out_buf, int *status);

/*
 * Read a null-terminated string from the buffer.
 * Scans up to max_len bytes looking for '\0'. Always null-terminates out_buf.
 * Returns the number of bytes copied (excluding null terminator).
 */
size_t sp_read_cstring(const uint8_t *data, size_t length, size_t offset,
                       size_t max_len, char *out_buf, int *status);

/*
 * Copy raw bytes from buffer at offset into out_buf.
 * Returns number of bytes copied.
 */
size_t sp_read_bytes(const uint8_t *data, size_t length, size_t offset,
                     size_t count, uint8_t *out_buf, int *status);

/* --- Memory-mapped file reading --- */

/*
 * Memory-map a file for reading. Populates *out_data and *out_length.
 * The caller must call sp_munmap() to release the mapping.
 * Returns SP_OK on success, or an error code.
 */
int sp_mmap_file(const char *filepath, const uint8_t **out_data, size_t *out_length);

/* Release a previously memory-mapped file. */
void sp_munmap(const uint8_t *data, size_t length);

/* --- Struct unpacking --- */

/*
 * Unpack a struct-like pattern from the buffer into an array of 64-bit values.
 * Field widths are specified as an array of byte sizes (e.g., {4, 2, 1, 4}).
 * Results are stored in out_values[].
 * All fields are treated as unsigned and read in little-endian order.
 * Returns the total number of bytes consumed.
 */
size_t sp_unpack_struct_le(const uint8_t *data, size_t length, size_t offset,
                           const uint8_t *field_sizes, size_t num_fields,
                           uint64_t *out_values, int *status);

/*
 * Same as above but big-endian.
 */
size_t sp_unpack_struct_be(const uint8_t *data, size_t length, size_t offset,
                           const uint8_t *field_sizes, size_t num_fields,
                           uint64_t *out_values, int *status);

/* --- Utility --- */

/* Return a human-readable error string for a status code. */
const char *sp_strerror(int status);

/* Verify that an offset + size lies within the buffer. Returns 1 if valid, 0 if not. */
int sp_bounds_check(size_t data_length, size_t offset, size_t size);

#ifdef __cplusplus
}
#endif

#endif /* SAVE_PARSER_H */

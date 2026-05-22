/*
 * entropy.h - Entropy Calculator
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * Provides statistical analysis of binary data: Shannon entropy,
 * chi-squared test against uniform distribution, byte frequency
 * histograms, and block-level entropy analysis for detecting
 * encrypted, compressed, or structured regions within save files.
 *
 * C11 compatible. Export symbols for Python ctypes binding.
 */

#ifndef ENTROPY_H
#define ENTROPY_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* --- Status codes --- */
#define ENT_OK                0
#define ENT_ERR_NULL_DATA    -1
#define ENT_ERR_ZERO_LENGTH  -2
#define ENT_ERR_INVALID_ARG  -3

/* --- Core statistics --- */

/*
 * Compute Shannon entropy of the data.
 * H = -sum(p_i * log2(p_i)) for all byte values i.
 * Maximum entropy is 8.0 (completely random data).
 * Returns entropy in bits per byte, or -1.0 on error.
 */
double ent_shannon_entropy(const uint8_t *data, size_t length, int *status);

/*
 * Compute chi-squared statistic against a uniform distribution.
 * chi2 = sum((observed_i - expected)^2 / expected)
 * Higher values indicate less uniform data.
 * Returns chi2 value, or -1.0 on error.
 */
double ent_chi_squared(const uint8_t *data, size_t length, int *status);

/*
 * Compute chi-squared statistic against the English letter frequency
 * distribution (same table used by xor_scanner).
 * Useful for determining if data is likely plaintext.
 */
double ent_chi_squared_english(const uint8_t *data, size_t length, int *status);

/* --- Byte frequency histogram --- */

/*
 * Fill a 256-element array with byte occurrence counts.
 * histogram must be at least 256 * sizeof(size_t) bytes.
 * Returns 0 on success, error code otherwise.
 */
int ent_byte_histogram(const uint8_t *data, size_t length,
                       size_t *histogram, int *status);

/*
 * Fill a 256-element array with byte probabilities (0.0 to 1.0).
 * probs must be at least 256 * sizeof(double) bytes.
 */
int ent_byte_probabilities(const uint8_t *data, size_t length,
                           double *probs, int *status);

/*
 * Get the N most frequent bytes and their counts.
 * bytes_out and counts_out must be at least top_n elements each.
 * Sorted descending by frequency. Returns the number of bytes returned.
 */
size_t ent_top_bytes(const uint8_t *data, size_t length,
                     uint8_t *bytes_out, size_t *counts_out,
                     size_t top_n, int *status);

/*
 * Compute the number of distinct byte values present in the data.
 */
size_t ent_distinct_bytes(const uint8_t *data, size_t length, int *status);

/* --- Block-level entropy analysis --- */

/*
 * Divide data into fixed-size blocks and compute entropy for each block.
 * block_size is the number of bytes per block (0 = auto: uses sqrt(length)).
 * entropy_out must be pre-allocated with at least ceil(length / block_size) elements.
 * Returns the number of blocks analyzed.
 */
size_t ent_block_entropy(const uint8_t *data, size_t length,
                         size_t block_size, double *entropy_out, int *status);

/*
 * Analyze entropy across blocks and return statistics.
 * Populates:
 *   min_entropy_out  - lowest block entropy
 *   max_entropy_out  - highest block entropy
 *   mean_entropy_out - average block entropy
 *   variance_out     - variance of block entropies
 * Returns the number of blocks analyzed.
 */
size_t ent_block_entropy_stats(const uint8_t *data, size_t length,
                                size_t block_size,
                                double *min_entropy_out, double *max_entropy_out,
                                double *mean_entropy_out, double *variance_out,
                                int *status);

/*
 * Compute the entropy profile: a sliding window entropy calculation
 * that produces a vector of entropy values at each window position.
 * window_size is the sliding window (0 = auto: length / 16).
 * step_size is the stride between windows (0 = auto: window_size / 4).
 * entropy_out must be pre-allocated.
 * Returns the number of windows analyzed.
 */
size_t ent_sliding_entropy(const uint8_t *data, size_t length,
                           size_t window_size, size_t step_size,
                           double *entropy_out, size_t max_windows, int *status);

/*
 * Classify data based on entropy. Returns a heuristic classification:
 *   0 = likely plaintext (entropy < 4.5)
 *   1 = likely structured/mixed (4.5 <= entropy < 7.0)
 *   2 = likely compressed (7.0 <= entropy < 7.8)
 *   3 = likely encrypted/random (entropy >= 7.8)
 */
int ent_classify(double entropy);

#ifdef __cplusplus
}
#endif

#endif /* ENTROPY_H */

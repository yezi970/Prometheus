/*
 * xor_scanner.h - XOR Key Scanner
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * Provides high-performance XOR encryption detection and decryption.
 * Supports single-byte XOR key detection via frequency analysis,
 * multi-byte XOR key length detection via autocorrelation,
 * XOR decryption, and known-plaintext attack for key recovery.
 *
 * C11 compatible. Export symbols for Python ctypes binding.
 */

#ifndef XOR_SCANNER_H
#define XOR_SCANNER_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* --- Status codes --- */
#define XS_OK                0
#define XS_ERR_NULL_DATA    -1
#define XS_ERR_ZERO_LENGTH  -2
#define XS_ERR_NO_KEY_FOUND -3
#define XS_ERR_INVALID_ARG  -4

/* --- English letter frequency table (A-Z, space) --- */
/* Letter frequencies as fractions: E=0.12702, T=0.09056, A=0.08167, O=0.07507, etc. */
extern const double XS_ENGLISH_FREQ[256];

/* --- Single-byte XOR key detection --- */

/*
 * Score a potential single-byte XOR key by comparing the resulting
 * plaintext's byte frequency distribution against English letter frequencies.
 * Higher scores indicate a better match. Returns a chi-squared-like score;
 * lower is better (more likely to be correct key).
 */
double xs_score_single_xor_key(const uint8_t *data, size_t length, uint8_t key);

/*
 * Attempt to find the most likely single-byte XOR key for the given data.
 * Tests all 256 possible keys, scoring each against English frequency.
 * Returns the best key, or sets status to XS_ERR_NO_KEY_FOUND.
 */
uint8_t xs_find_single_xor_key(const uint8_t *data, size_t length, int *status);

/*
 * Find the top-N most likely single-byte XOR keys, sorted by score (best first).
 * keys_out must be at least top_n bytes. Returns the number of keys found.
 */
size_t xs_find_top_xor_keys(const uint8_t *data, size_t length,
                            uint8_t *keys_out, double *scores_out,
                            size_t top_n, int *status);

/* --- Multi-byte XOR key length detection --- */

/*
 * Estimate the XOR key length using autocorrelation analysis.
 * Computes the Index of Coincidence (IC) for each candidate key length
 * from min_len to max_len. Returns the length with the highest IC score.
 * score_out optionally receives the IC score of the best length.
 */
size_t xs_detect_key_length(const uint8_t *data, size_t length,
                            size_t min_len, size_t max_len,
                            double *score_out, int *status);

/*
 * Compute the full autocorrelation array for candidate key lengths.
 * ic_scores must be at least (max_len - min_len + 1) elements.
 * The first element corresponds to min_len.
 */
void xs_key_length_scores(const uint8_t *data, size_t length,
                          size_t min_len, size_t max_len,
                          double *ic_scores, int *status);

/* --- XOR decryption --- */

/*
 * Decrypt data using a single-byte repeating XOR key.
 * Writes result to out_data (must be pre-allocated, at least length bytes).
 * out_data may equal data for in-place decryption.
 */
void xs_xor_single_byte(const uint8_t *data, size_t length, uint8_t key,
                        uint8_t *out_data);

/*
 * Decrypt data using a multi-byte repeating XOR key.
 * key_length is the length of the key array pointed to by key.
 * out_data may equal data for in-place decryption.
 */
void xs_xor_multi_byte(const uint8_t *data, size_t length,
                       const uint8_t *key, size_t key_length,
                       uint8_t *out_data);

/*
 * Decrypt data using a multi-byte XOR key in-place (convenience wrapper).
 */
void xs_xor_inplace(uint8_t *data, size_t length,
                    const uint8_t *key, size_t key_length);

/* --- Known-plaintext attack --- */

/*
 * Given a known plaintext and its position in the ciphertext,
 * recover the XOR key bytes. The key is derived as:
 *   key[i] = ciphertext[offset + i] ^ plaintext[i]
 * Returns the number of key bytes recovered (min of plaintext_len and available
 * ciphertext bytes). key_out must be at least plaintext_len bytes.
 */
size_t xs_known_plaintext_attack(const uint8_t *ciphertext, size_t ciphertext_len,
                                  size_t offset,
                                  const uint8_t *known_plaintext, size_t plaintext_len,
                                  uint8_t *key_out, int *status);

/*
 * Given a known plaintext (possibly a common header like "PK\x03\x04" for ZIP),
 * scan the ciphertext for occurrences of the plaintext XOR'd with all 256
 * single-byte keys. For each match at position offset, the key is:
 *   key = ciphertext[offset + i] ^ known_plaintext[i]  (must be same for all i)
 * This finds positions where a SINGLE BYTE key produces the known plaintext.
 * Populates offsets_out and keys_out (both must be at least max_matches).
 * Returns the number of matches found.
 */
size_t xs_scan_known_plaintext(const uint8_t *data, size_t length,
                                const uint8_t *known_plaintext, size_t plaintext_len,
                                size_t *offsets_out, uint8_t *keys_out,
                                size_t max_matches, int *status);

#ifdef __cplusplus
}
#endif

#endif /* XOR_SCANNER_H */

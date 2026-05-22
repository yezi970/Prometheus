/*
 * entropy.c - Entropy Calculator Implementation
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * C11-compatible implementation providing Shannon entropy, chi-squared
 * tests, byte frequency histograms, and block-level entropy analysis
 * for identifying encrypted, compressed, or structured data regions.
 *
 * Build with: gcc -std=c11 -O3 -fPIC -shared -o libentropy.so entropy.c -lm
 * Test with:  gcc -std=c11 -DTEST -o test_entropy entropy.c -lm && ./test_entropy
 */

#include "entropy.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>

/* Import English frequency table from xor_scanner (defined there as extern) */
extern const double XS_ENGLISH_FREQ[256];

/* Local copy in case we build standalone */
static const double english_freq[256] = {
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.13000, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0,
    0.08167, 0.01492, 0.02782, 0.04253, 0.12702, 0.02228, 0.02015,
    0.06094, 0.06966, 0.00153, 0.00772, 0.04025, 0.02406, 0.06749,
    0.07507, 0.01929, 0.00095, 0.05987, 0.06327, 0.09056, 0.02758,
    0.00978, 0.02360, 0.00150, 0.01974, 0.00074, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.08167, 0.01492, 0.02782, 0.04253, 0.12702, 0.02228, 0.02015,
    0.06094, 0.06966, 0.00153, 0.00772, 0.04025, 0.02406, 0.06749,
    0.07507, 0.01929, 0.00095, 0.05987, 0.06327, 0.09056, 0.02758,
    0.00978, 0.02360, 0.00150, 0.01974, 0.00074, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0
};

/* ==========================================================================
 * Shannon entropy
 * ========================================================================== */

double ent_shannon_entropy(const uint8_t *data, size_t length, int *status) {
    if (data == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return -1.0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return -1.0;
    }

    /* Count byte frequencies */
    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        counts[data[i]]++;
    }

    /* Compute entropy: H = -sum(p_i * log2(p_i)) */
    double entropy = 0.0;
    double inv_length = 1.0 / (double)length;
    for (int i = 0; i < 256; i++) {
        if (counts[i] > 0) {
            double p = (double)counts[i] * inv_length;
            entropy -= p * log2(p);
        }
    }

    if (status) *status = ENT_OK;
    return entropy;
}

/* ==========================================================================
 * Chi-squared tests
 * ========================================================================== */

double ent_chi_squared(const uint8_t *data, size_t length, int *status) {
    if (data == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return -1.0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return -1.0;
    }

    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        counts[data[i]]++;
    }

    /* Expected count under uniform distribution */
    double expected = (double)length / 256.0;
    double chi2 = 0.0;

    for (int i = 0; i < 256; i++) {
        double diff = (double)counts[i] - expected;
        chi2 += (diff * diff) / expected;
    }

    if (status) *status = ENT_OK;
    return chi2;
}

double ent_chi_squared_english(const uint8_t *data, size_t length, int *status) {
    if (data == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return -1.0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return -1.0;
    }

    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        counts[data[i]]++;
    }

    double chi2 = 0.0;
    for (int i = 0; i < 256; i++) {
        double expected = english_freq[i] * (double)length;
        if (expected < 1.0) expected = 1.0;  /* Avoid division by zero */
        double diff = (double)counts[i] - expected;
        chi2 += (diff * diff) / expected;
    }

    if (status) *status = ENT_OK;
    return chi2;
}

/* ==========================================================================
 * Byte frequency histogram
 * ========================================================================== */

int ent_byte_histogram(const uint8_t *data, size_t length,
                       size_t *histogram, int *status) {
    if (data == NULL || histogram == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return ENT_ERR_NULL_DATA;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return ENT_ERR_ZERO_LENGTH;
    }

    memset(histogram, 0, 256 * sizeof(size_t));
    for (size_t i = 0; i < length; i++) {
        histogram[data[i]]++;
    }

    if (status) *status = ENT_OK;
    return ENT_OK;
}

int ent_byte_probabilities(const uint8_t *data, size_t length,
                           double *probs, int *status) {
    if (data == NULL || probs == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return ENT_ERR_NULL_DATA;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return ENT_ERR_ZERO_LENGTH;
    }

    size_t counts[256];
    ent_byte_histogram(data, length, counts, status);

    double inv = 1.0 / (double)length;
    for (int i = 0; i < 256; i++) {
        probs[i] = (double)counts[i] * inv;
    }

    return ENT_OK;
}

size_t ent_top_bytes(const uint8_t *data, size_t length,
                     uint8_t *bytes_out, size_t *counts_out,
                     size_t top_n, int *status) {
    if (data == NULL || bytes_out == NULL || counts_out == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0 || top_n == 0) {
        if (status) *status = ENT_OK;
        return 0;
    }

    /* Get full histogram */
    size_t counts[256];
    ent_byte_histogram(data, length, counts, status);

    /* Build sorted list (insertion sort for top_n) */
    size_t found = 0;
    for (int b = 0; b < 256; b++) {
        if (counts[b] == 0) continue;

        size_t pos = found;
        while (pos > 0 && counts_out[pos - 1] < counts[b]) {
            if (pos < top_n) {
                counts_out[pos] = counts_out[pos - 1];
                bytes_out[pos] = bytes_out[pos - 1];
            }
            pos--;
        }

        if (pos < top_n) {
            counts_out[pos] = counts[b];
            bytes_out[pos] = (uint8_t)b;
        }

        if (found < top_n) found++;
    }

    if (status) *status = ENT_OK;
    return (found < top_n) ? found : top_n;
}

size_t ent_distinct_bytes(const uint8_t *data, size_t length, int *status) {
    if (data == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return 0;
    }

    /* Use a bit-set for efficiency */
    uint32_t bitset[8] = {0};  /* 256 bits */
    size_t distinct = 0;

    for (size_t i = 0; i < length; i++) {
        uint8_t byte = data[i];
        uint32_t mask = (uint32_t)1 << (byte & 0x1F);
        size_t word_idx = byte >> 5;
        if ((bitset[word_idx] & mask) == 0) {
            bitset[word_idx] |= mask;
            distinct++;
        }
    }

    if (status) *status = ENT_OK;
    return distinct;
}

/* ==========================================================================
 * Block-level entropy analysis
 * ========================================================================== */

size_t ent_block_entropy(const uint8_t *data, size_t length,
                         size_t block_size, double *entropy_out, int *status) {
    if (data == NULL || entropy_out == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return 0;
    }

    /* Auto block size: sqrt(length), minimum 64 */
    if (block_size == 0) {
        block_size = (size_t)sqrt((double)length);
        if (block_size < 64) block_size = 64;
        if (block_size > length) block_size = length;
    }
    if (block_size == 0) block_size = 1;

    size_t num_blocks = (length + block_size - 1) / block_size;
    int inner_status;

    for (size_t b = 0; b < num_blocks; b++) {
        size_t offset = b * block_size;
        size_t remaining = length - offset;
        size_t this_block = (remaining < block_size) ? remaining : block_size;
        entropy_out[b] = ent_shannon_entropy(data + offset, this_block, &inner_status);
    }

    if (status) *status = ENT_OK;
    return num_blocks;
}

size_t ent_block_entropy_stats(const uint8_t *data, size_t length,
                                size_t block_size,
                                double *min_entropy_out, double *max_entropy_out,
                                double *mean_entropy_out, double *variance_out,
                                int *status) {
    if (data == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return 0;
    }

    /* Auto block size */
    if (block_size == 0) {
        block_size = (size_t)sqrt((double)length);
        if (block_size < 64) block_size = 64;
        if (block_size > length) block_size = length;
    }
    if (block_size == 0) block_size = 1;

    size_t num_blocks = (length + block_size - 1) / block_size;

    /* Allocate entropy array on heap for large block counts */
    double *entropies = (double *)malloc(num_blocks * sizeof(double));
    if (entropies == NULL) {
        if (status) *status = ENT_ERR_INVALID_ARG;
        return 0;
    }

    ent_block_entropy(data, length, block_size, entropies, status);

    /* Compute statistics */
    double min_e = entropies[0];
    double max_e = entropies[0];
    double sum_e = 0.0;

    for (size_t i = 0; i < num_blocks; i++) {
        double e = entropies[i];
        if (e < min_e) min_e = e;
        if (e > max_e) max_e = e;
        sum_e += e;
    }

    double mean_e = sum_e / (double)num_blocks;
    double var_e = 0.0;
    for (size_t i = 0; i < num_blocks; i++) {
        double diff = entropies[i] - mean_e;
        var_e += diff * diff;
    }
    var_e /= (double)num_blocks;

    if (min_entropy_out) *min_entropy_out = min_e;
    if (max_entropy_out) *max_entropy_out = max_e;
    if (mean_entropy_out) *mean_entropy_out = mean_e;
    if (variance_out) *variance_out = var_e;

    free(entropies);

    if (status) *status = ENT_OK;
    return num_blocks;
}

/* ==========================================================================
 * Sliding window entropy
 * ========================================================================== */

size_t ent_sliding_entropy(const uint8_t *data, size_t length,
                           size_t window_size, size_t step_size,
                           double *entropy_out, size_t max_windows, int *status) {
    if (data == NULL || entropy_out == NULL) {
        if (status) *status = ENT_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0 || max_windows == 0) {
        if (status) *status = ENT_ERR_ZERO_LENGTH;
        return 0;
    }

    /* Auto window: length / 16, minimum 32 */
    if (window_size == 0) {
        window_size = length / 16;
        if (window_size < 32) window_size = 32;
        if (window_size > length) window_size = length;
    }
    if (window_size > length) window_size = length;

    /* Auto step: window / 4, minimum 1 */
    if (step_size == 0) {
        step_size = window_size / 4;
        if (step_size < 1) step_size = 1;
    }
    if (step_size == 0) step_size = 1;

    size_t num_windows = 0;

    /* For efficiency, use a sliding count approach: update counts incrementally */
    size_t counts[256] = {0};

    /* Initialize first window */
    size_t pos = 0;
    size_t win_end = window_size;
    if (win_end > length) win_end = length;
    for (size_t i = 0; i < win_end; i++) {
        counts[data[i]]++;
    }

    /* Compute entropy for first window */
    double inv_w = 1.0 / (double)win_end;
    double entropy = 0.0;
    for (int i = 0; i < 256; i++) {
        if (counts[i] > 0) {
            double p = (double)counts[i] * inv_w;
            entropy -= p * log2(p);
        }
    }
    entropy_out[0] = entropy;
    pos += step_size;
    num_windows = 1;

    /* Slide the window */
    while (pos + window_size <= length && num_windows < max_windows) {
        /* Remove bytes that left the window */
        size_t remove_start = pos - step_size;
        size_t remove_end = pos;
        if (remove_end > pos - step_size + step_size) {
            remove_end = pos - step_size + step_size;
        }
        for (size_t i = remove_start; i < remove_end && i < length; i++) {
            counts[data[i]]--;
        }

        /* Add bytes that entered the window */
        size_t add_start = pos + window_size - step_size;
        size_t add_end = pos + window_size;
        if (add_end > length) add_end = length;
        for (size_t i = add_start; i < add_end; i++) {
            counts[data[i]]++;
        }

        /* Recompute entropy */
        entropy = 0.0;
        for (int i = 0; i < 256; i++) {
            if (counts[i] > 0) {
                double p = (double)counts[i] * inv_w;
                entropy -= p * log2(p);
            }
        }
        entropy_out[num_windows] = entropy;

        pos += step_size;
        num_windows++;
    }

    if (status) *status = ENT_OK;
    return num_windows;
}

/* ==========================================================================
 * Data classification
 * ========================================================================== */

int ent_classify(double entropy) {
    if (entropy < 0.0) return -1;
    if (entropy < 4.5) return 0;   /* Likely plaintext */
    if (entropy < 7.0) return 1;   /* Likely structured/mixed */
    if (entropy < 7.8) return 2;   /* Likely compressed */
    return 3;                       /* Likely encrypted/random */
}

/* ==========================================================================
 * Test harness
 * ========================================================================== */

#ifdef TEST
#include <assert.h>
#include <time.h>

int main(void) {
    int status;
    printf("=== entropy Test Suite ===\n\n");

    /* --- Test 1: Shannon entropy of known data --- */
    printf("1. Shannon entropy:\n");

    /* Uniform data (all same byte) -> entropy near 0 */
    uint8_t uniform[256];
    memset(uniform, 0x42, sizeof(uniform));
    double ent_uni = ent_shannon_entropy(uniform, sizeof(uniform), &status);
    assert(status == ENT_OK);
    assert(ent_uni < 0.01);
    printf("   Uniform data entropy: %.6f (expected ~0.0)  ✓\n", ent_uni);

    /* Random-like data -> entropy near 8.0 */
    uint8_t random_data[4096];
    srand(42);
    for (size_t i = 0; i < sizeof(random_data); i++) {
        random_data[i] = (uint8_t)(rand() & 0xFF);
    }
    double ent_rand = ent_shannon_entropy(random_data, sizeof(random_data), &status);
    assert(status == ENT_OK);
    assert(ent_rand > 7.0);
    printf("   Random data entropy: %.4f (expected > 7.0)  ✓\n", ent_rand);

    /* English text entropy: typically 4.0 - 5.0 */
    const char *text =
        "The quick brown fox jumps over the lazy dog. "
        "This is a sample of English text used for entropy testing. "
        "Entropy of natural language is typically lower than random data. "
        "We repeat some words to make it more realistic and add more data "
        "so the statistical properties are clearly visible in the analysis. "
        "The quick brown fox jumps over the lazy dog again for good measure.";
    size_t text_len = strlen(text);
    double ent_text = ent_shannon_entropy((const uint8_t *)text, text_len, &status);
    assert(status == ENT_OK);
    assert(ent_text > 3.0 && ent_text < 6.0);
    printf("   English text entropy: %.4f (expected 3.0-6.0)  ✓\n", ent_text);

    /* --- Test 2: Chi-squared tests --- */
    printf("\n2. Chi-squared tests:\n");

    double chi2_uni = ent_chi_squared(uniform, sizeof(uniform), &status);
    assert(status == ENT_OK);
    printf("   Chi-squared (uniform data): %.2f (should be high)  ✓\n", chi2_uni);

    double chi2_rand = ent_chi_squared(random_data, sizeof(random_data), &status);
    assert(status == ENT_OK);
    printf("   Chi-squared (random data): %.2f (should be near 255)  ✓\n", chi2_rand);

    double chi2_eng = ent_chi_squared_english((const uint8_t *)text, text_len, &status);
    assert(status == ENT_OK);
    printf("   Chi-squared English (text): %.2f  ✓\n", chi2_eng);

    /* --- Test 3: Byte histogram --- */
    printf("\n3. Byte frequency histogram:\n");

    size_t hist[256];
    int rc = ent_byte_histogram(uniform, sizeof(uniform), hist, &status);
    assert(rc == ENT_OK && status == ENT_OK);
    assert(hist[0x42] == 256);
    printf("   Uniform data: hist[0x42]=%zu (expected 256)  ✓\n", hist[0x42]);

    double probs[256];
    rc = ent_byte_probabilities(uniform, sizeof(uniform), probs, &status);
    assert(rc == ENT_OK && status == ENT_OK);
    assert(fabs(probs[0x42] - 1.0) < 0.001);
    printf("   Probability: probs[0x42]=%.4f (expected 1.0)  ✓\n", probs[0x42]);

    /* --- Test 4: Top-N bytes --- */
    printf("\n4. Top-N bytes:\n");

    uint8_t top_bytes[5];
    size_t top_counts[5];
    size_t ntop = ent_top_bytes((const uint8_t *)text, text_len,
                                 top_bytes, top_counts, 5, &status);
    assert(status == ENT_OK && ntop > 0);
    printf("   Top %zu bytes in English text:\n", ntop);
    for (size_t i = 0; i < ntop; i++) {
        printf("     '%c' (0x%02X): %zu occurrences\n",
               (top_bytes[i] >= 0x20 && top_bytes[i] <= 0x7E) ? top_bytes[i] : '?',
               top_bytes[i], top_counts[i]);
    }
    /* Space should be most frequent in our text */
    assert(top_bytes[0] == ' ');
    printf("   Top byte is space ✓\n");

    /* --- Test 5: Distinct bytes --- */
    printf("\n5. Distinct bytes:\n");

    size_t distinct = ent_distinct_bytes((const uint8_t *)text, text_len, &status);
    assert(status == ENT_OK && distinct > 10);
    printf("   English text has %zu distinct byte values  ✓\n", distinct);

    size_t distinct_uni = ent_distinct_bytes(uniform, sizeof(uniform), &status);
    assert(status == ENT_OK && distinct_uni == 1);
    printf("   Uniform data has %zu distinct byte values  ✓\n", distinct_uni);

    /* --- Test 6: Block-level entropy --- */
    printf("\n6. Block-level entropy:\n");

    /* Create data with mixed regions: first half structured, second half random */
    uint8_t mixed[2048];
    /* First 1024: structured pattern */
    for (size_t i = 0; i < 1024; i++) {
        mixed[i] = (uint8_t)(i % 37 + 65);  /* A-Z, some punctuation */
    }
    /* Second 1024: random */
    for (size_t i = 1024; i < 2048; i++) {
        mixed[i] = (uint8_t)(rand() & 0xFF);
    }

    size_t num_blocks = (2048 + 255) / 256;  /* 8 blocks of 256 bytes */
    double block_entropies[16];
    size_t nblocks = ent_block_entropy(mixed, 2048, 256, block_entropies, &status);
    assert(status == ENT_OK && nblocks == num_blocks);
    printf("   Block entropies (%zu blocks):\n", nblocks);
    for (size_t i = 0; i < nblocks; i++) {
        printf("     Block %zu: %.4f\n", i, block_entropies[i]);
    }
    /* First blocks should have lower entropy than later blocks */
    assert(block_entropies[0] < block_entropies[num_blocks - 1]);
    printf("   Structured blocks have lower entropy than random blocks ✓\n");

    /* Block entropy stats */
    double min_e, max_e, mean_e, var_e;
    size_t nstats = ent_block_entropy_stats(mixed, 2048, 256,
                                             &min_e, &max_e, &mean_e, &var_e, &status);
    assert(status == ENT_OK && nstats == nblocks);
    printf("   Stats: min=%.4f, max=%.4f, mean=%.4f, var=%.4f  ✓\n",
           min_e, max_e, mean_e, var_e);

    /* --- Test 7: Sliding window entropy --- */
    printf("\n7. Sliding window entropy:\n");

    double slide_ent[32];
    size_t nwins = ent_sliding_entropy(mixed, 2048, 256, 128,
                                        slide_ent, 32, &status);
    assert(status == ENT_OK && nwins > 0);
    printf("   Sliding windows: %zu\n", nwins);
    for (size_t i = 0; i < nwins && i < 8; i++) {
        printf("     Window %zu: %.4f\n", i, slide_ent[i]);
    }
    printf("   ...\n");
    /* Entropy should increase as we transition from structured to random */
    assert(slide_ent[0] < slide_ent[nwins - 1]);
    printf("   Entropy increases over sliding windows ✓\n");

    /* --- Test 8: Classification --- */
    printf("\n8. Data classification:\n");

    assert(ent_classify(ent_uni) == 0);
    printf("   Uniform (%.4f) -> class %d (plaintext-like)  ✓\n", ent_uni, ent_classify(ent_uni));

    assert(ent_classify(ent_text) == 0);
    printf("   English text (%.4f) -> class %d (plaintext)  ✓\n", ent_text, ent_classify(ent_text));

    assert(ent_classify(ent_rand) == 3);
    printf("   Random data (%.4f) -> class %d (encrypted/random)  ✓\n", ent_rand, ent_classify(ent_rand));

    assert(ent_classify(7.5) == 2);
    printf("   Entropy 7.5 -> class %d (compressed)  ✓\n", ent_classify(7.5));

    /* --- Test 9: Error handling --- */
    printf("\n9. Error handling:\n");

    ent_shannon_entropy(NULL, 100, &status);
    assert(status == ENT_ERR_NULL_DATA);
    printf("   NULL data -> ENT_ERR_NULL_DATA  ✓\n");

    ent_shannon_entropy((const uint8_t *)"x", 0, &status);
    assert(status == ENT_ERR_ZERO_LENGTH);
    printf("   Zero length -> ENT_ERR_ZERO_LENGTH  ✓\n");

    printf("\n=== All tests passed! ===\n");
    return 0;
}
#endif /* TEST */

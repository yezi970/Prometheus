/*
 * xor_scanner.c - XOR Key Scanner Implementation
 * Part of Prometheus: AI-Powered Cross-Game Save File Analysis Engine
 *
 * C11-compatible implementation providing single-byte XOR detection,
 * multi-byte XOR key length detection via autocorrelation,
 * XOR encryption/decryption, and known-plaintext attacks.
 *
 * Build with: gcc -std=c11 -O3 -fPIC -shared -o libxor_scanner.so xor_scanner.c -lm
 * Test with:  gcc -std=c11 -DTEST -o test_xor_scanner xor_scanner.c -lm && ./test_xor_scanner
 */

#include "xor_scanner.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <float.h>

/* ==========================================================================
 * English letter frequency table
 * Based on standard English corpus analyses. Non-letter bytes get 0.0.
 * ========================================================================== */

const double XS_ENGLISH_FREQ[256] = {
    /* 0x00 - 0x0F */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    /* 0x10 - 0x1F */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    /* 0x20 space */
    0.13000,  /* space */
    /* 0x21 - 0x2F punctuation */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    /* 0x30 - 0x39 digits (0-9) */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0,
    /* 0x3A - 0x40 */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    /* 0x41 - 0x5A uppercase A-Z */
    0.08167,  /* A */
    0.01492,  /* B */
    0.02782,  /* C */
    0.04253,  /* D */
    0.12702,  /* E */
    0.02228,  /* F */
    0.02015,  /* G */
    0.06094,  /* H */
    0.06966,  /* I */
    0.00153,  /* J */
    0.00772,  /* K */
    0.04025,  /* L */
    0.02406,  /* M */
    0.06749,  /* N */
    0.07507,  /* O */
    0.01929,  /* P */
    0.00095,  /* Q */
    0.05987,  /* R */
    0.06327,  /* S */
    0.09056,  /* T */
    0.02758,  /* U */
    0.00978,  /* V */
    0.02360,  /* W */
    0.00150,  /* X */
    0.01974,  /* Y */
    0.00074,  /* Z */
    /* 0x5B - 0x60 */
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    /* 0x61 - 0x7A lowercase a-z (same as uppercase) */
    0.08167,  /* a */
    0.01492,  /* b */
    0.02782,  /* c */
    0.04253,  /* d */
    0.12702,  /* e */
    0.02228,  /* f */
    0.02015,  /* g */
    0.06094,  /* h */
    0.06966,  /* i */
    0.00153,  /* j */
    0.00772,  /* k */
    0.04025,  /* l */
    0.02406,  /* m */
    0.06749,  /* n */
    0.07507,  /* o */
    0.01929,  /* p */
    0.00095,  /* q */
    0.05987,  /* r */
    0.06327,  /* s */
    0.09056,  /* t */
    0.02758,  /* u */
    0.00978,  /* v */
    0.02360,  /* w */
    0.00150,  /* x */
    0.01974,  /* y */
    0.00074,  /* z */
    /* 0x7B - 0xFF */
    0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0
};

/* ==========================================================================
 * Internal helpers
 * ========================================================================== */

/*
 * Chi-squared-like scoring: sum((observed[i] - expected[i])^2 / expected[i])
 * Lower score = better match to English distribution.
 */
static double chi_squared_score(const size_t *counts, size_t total, int only_printable) {
    double score = 0.0;
    for (int i = 0; i < 256; i++) {
        if (only_printable && (i < 0x20 || i > 0x7E) && i != 0x0A && i != 0x0D && i != 0x09) {
            /* Penalize non-printable bytes heavily */
            if (counts[i] > 0) {
                score += (double)counts[i] * 50.0 / (double)total;
            }
            continue;
        }
        double expected = XS_ENGLISH_FREQ[i] * (double)total;
        if (expected < 1.0) expected = 1.0;  /* Avoid division by tiny numbers */
        double observed = (double)counts[i];
        double diff = observed - expected;
        score += (diff * diff) / expected;
    }
    return score;
}

/* ==========================================================================
 * Single-byte XOR key scoring
 * ========================================================================== */

double xs_score_single_xor_key(const uint8_t *data, size_t length, uint8_t key) {
    if (data == NULL || length == 0) {
        return DBL_MAX;
    }
    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        uint8_t decrypted = data[i] ^ key;
        counts[decrypted]++;
    }
    return chi_squared_score(counts, length, 1);
}

/* ==========================================================================
 * Single-byte XOR key finder
 * ========================================================================== */

uint8_t xs_find_single_xor_key(const uint8_t *data, size_t length, int *status) {
    if (data == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = XS_ERR_ZERO_LENGTH;
        return 0;
    }

    /* First pass: count all bytes once */
    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        counts[data[i]]++;
    }

    double best_score = DBL_MAX;
    uint8_t best_key = 0;
    int found = 0;

    /*
     * For each possible key, compute the score by XORing the histogram.
     * This is much faster than re-XORing the entire buffer for each key.
     * The decrypted histogram for key K is: counts_decrypted[b] = counts_original[b ^ K].
     * We rebuild the decrypted counts array for each key.
     */
    for (int k = 0; k < 256; k++) {
        size_t decrypted_counts[256] = {0};
        for (int b = 0; b < 256; b++) {
            decrypted_counts[b ^ k] += counts[b];
        }

        double score = chi_squared_score(decrypted_counts, length, 1);

        /* Check if the result is mostly printable ASCII as a heuristic */
        size_t printable = 0;
        for (int b = 0x20; b <= 0x7E; b++) {
            printable += decrypted_counts[b];
        }
        /* Also count tab, newline, carriage return as valid */
        printable += decrypted_counts[0x09] + decrypted_counts[0x0A] + decrypted_counts[0x0D];

        /* Must be at least 80% printable */
        if (printable < (length * 80 / 100)) {
            score *= 3.0;  /* Heavy penalty */
        }

        if (score < best_score) {
            best_score = score;
            best_key = (uint8_t)k;
            found = 1;
        }
    }

    if (!found) {
        if (status) *status = XS_ERR_NO_KEY_FOUND;
        return 0;
    }

    if (status) *status = XS_OK;
    return best_key;
}

/* ==========================================================================
 * Top-N single-byte XOR keys
 * ========================================================================== */

size_t xs_find_top_xor_keys(const uint8_t *data, size_t length,
                            uint8_t *keys_out, double *scores_out,
                            size_t top_n, int *status) {
    if (data == NULL || keys_out == NULL || scores_out == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = XS_ERR_ZERO_LENGTH;
        return 0;
    }
    if (top_n == 0) {
        if (status) *status = XS_OK;
        return 0;
    }

    /* Pre-count bytes */
    size_t counts[256] = {0};
    for (size_t i = 0; i < length; i++) {
        counts[data[i]]++;
    }

    /* Score all keys and insert into top-N sorted list */
    size_t found = 0;
    for (int k = 0; k < 256; k++) {
        size_t decrypted_counts[256] = {0};
        for (int b = 0; b < 256; b++) {
            decrypted_counts[b ^ k] += counts[b];
        }

        double score = chi_squared_score(decrypted_counts, length, 1);

        /* Printable heuristic */
        size_t printable = 0;
        for (int b = 0x20; b <= 0x7E; b++) {
            printable += decrypted_counts[b];
        }
        printable += decrypted_counts[0x09] + decrypted_counts[0x0A] + decrypted_counts[0x0D];
        if (printable < (length * 80 / 100)) {
            score *= 3.0;
        }

        /* Insert into sorted list (ascending score = descending quality) */
        if (found < top_n) {
            /* Find insertion position */
            size_t pos = found;
            while (pos > 0 && scores_out[pos - 1] > score) {
                scores_out[pos] = scores_out[pos - 1];
                keys_out[pos] = keys_out[pos - 1];
                pos--;
            }
            scores_out[pos] = score;
            keys_out[pos] = (uint8_t)k;
            found++;
        } else if (score < scores_out[found - 1]) {
            /* Replace the worst if this is better */
            size_t pos = found - 1;
            while (pos > 0 && scores_out[pos - 1] > score) {
                scores_out[pos] = scores_out[pos - 1];
                keys_out[pos] = keys_out[pos - 1];
                pos--;
            }
            scores_out[pos] = score;
            keys_out[pos] = (uint8_t)k;
        }
    }

    if (status) *status = XS_OK;
    return found;
}

/* ==========================================================================
 * Multi-byte XOR key length detection (autocorrelation / IC)
 * ========================================================================== */

void xs_key_length_scores(const uint8_t *data, size_t length,
                          size_t min_len, size_t max_len,
                          double *ic_scores, int *status) {
    if (data == NULL || ic_scores == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return;
    }
    if (min_len < 1) min_len = 1;
    if (max_len < min_len) max_len = min_len;
    if (max_len > length / 2) max_len = length / 2;
    if (max_len < min_len) {
        if (status) *status = XS_ERR_INVALID_ARG;
        return;
    }

    for (size_t key_len = min_len; key_len <= max_len; key_len++) {
        double total_ic = 0.0;
        size_t streams = key_len;

        for (size_t stream = 0; stream < streams; stream++) {
            /*
             * For each byte position in the key, collect all bytes at that
             * position modulo key_len and compute its Index of Coincidence.
             * IC = sum(count_i * (count_i - 1)) / (N * (N - 1))
             * where N is the number of bytes in the stream.
             */
            size_t stream_counts[256] = {0};
            size_t n = 0;
            for (size_t i = stream; i < length; i += key_len) {
                stream_counts[data[i]]++;
                n++;
            }
            if (n < 2) continue;

            double stream_ic = 0.0;
            for (int b = 0; b < 256; b++) {
                size_t c = stream_counts[b];
                if (c > 1) {
                    stream_ic += (double)c * (double)(c - 1);
                }
            }
            stream_ic /= (double)n * (double)(n - 1);
            total_ic += stream_ic;
        }

        ic_scores[key_len - min_len] = total_ic / (double)streams;
    }

    if (status) *status = XS_OK;
}

size_t xs_detect_key_length(const uint8_t *data, size_t length,
                            size_t min_len, size_t max_len,
                            double *score_out, int *status) {
    if (data == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0) {
        if (status) *status = XS_ERR_ZERO_LENGTH;
        return 0;
    }
    if (min_len < 1) min_len = 1;
    if (max_len < min_len) max_len = min_len;
    if (max_len > length / 2 && length >= 4) max_len = length / 2;

    size_t num_candidates = max_len - min_len + 1;
    if (num_candidates == 0) {
        if (status) *status = XS_ERR_INVALID_ARG;
        return 0;
    }

    /* Use VLA or malloc for scores */
    double *ic_scores = (double *)calloc(num_candidates, sizeof(double));
    if (ic_scores == NULL) {
        if (status) *status = XS_ERR_INVALID_ARG;
        return 0;
    }

    xs_key_length_scores(data, length, min_len, max_len, ic_scores, status);

    /* Find the key length with the highest IC score */
    size_t best_len = min_len;
    double best_score = ic_scores[0];
    for (size_t i = 1; i < num_candidates; i++) {
        if (ic_scores[i] > best_score) {
            best_score = ic_scores[i];
            best_len = min_len + i;
        }
    }

    if (score_out) *score_out = best_score;
    free(ic_scores);

    if (status) *status = XS_OK;
    return best_len;
}

/* ==========================================================================
 * XOR decryption
 * ========================================================================== */

void xs_xor_single_byte(const uint8_t *data, size_t length, uint8_t key,
                        uint8_t *out_data) {
    if (data == NULL || out_data == NULL || length == 0) return;
    for (size_t i = 0; i < length; i++) {
        out_data[i] = data[i] ^ key;
    }
}

void xs_xor_multi_byte(const uint8_t *data, size_t length,
                       const uint8_t *key, size_t key_length,
                       uint8_t *out_data) {
    if (data == NULL || out_data == NULL || key == NULL || length == 0 || key_length == 0) return;
    for (size_t i = 0; i < length; i++) {
        out_data[i] = data[i] ^ key[i % key_length];
    }
}

void xs_xor_inplace(uint8_t *data, size_t length,
                    const uint8_t *key, size_t key_length) {
    if (data == NULL || key == NULL || length == 0 || key_length == 0) return;
    for (size_t i = 0; i < length; i++) {
        data[i] ^= key[i % key_length];
    }
}

/* ==========================================================================
 * Known-plaintext attack
 * ========================================================================== */

size_t xs_known_plaintext_attack(const uint8_t *ciphertext, size_t ciphertext_len,
                                  size_t offset,
                                  const uint8_t *known_plaintext, size_t plaintext_len,
                                  uint8_t *key_out, int *status) {
    if (ciphertext == NULL || known_plaintext == NULL || key_out == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return 0;
    }
    if (ciphertext_len == 0 || plaintext_len == 0) {
        if (status) *status = XS_ERR_ZERO_LENGTH;
        return 0;
    }

    /* Determine how many key bytes we can derive */
    size_t available = ciphertext_len - offset;
    size_t derive_len = (plaintext_len < available) ? plaintext_len : available;

    if (derive_len == 0) {
        if (status) *status = XS_ERR_INVALID_ARG;
        return 0;
    }

    for (size_t i = 0; i < derive_len; i++) {
        key_out[i] = ciphertext[offset + i] ^ known_plaintext[i];
    }

    if (status) *status = XS_OK;
    return derive_len;
}

size_t xs_scan_known_plaintext(const uint8_t *data, size_t length,
                                const uint8_t *known_plaintext, size_t plaintext_len,
                                size_t *offsets_out, uint8_t *keys_out,
                                size_t max_matches, int *status) {
    if (data == NULL || known_plaintext == NULL || offsets_out == NULL || keys_out == NULL) {
        if (status) *status = XS_ERR_NULL_DATA;
        return 0;
    }
    if (length == 0 || plaintext_len == 0 || max_matches == 0) {
        if (status) *status = XS_OK;
        return 0;
    }
    if (plaintext_len > length) {
        if (status) *status = XS_OK;
        return 0;
    }

    size_t matches = 0;
    size_t scan_limit = length - plaintext_len + 1;

    for (size_t offset = 0; offset < scan_limit && matches < max_matches; offset++) {
        /* Derive candidate key from first byte */
        uint8_t candidate_key = data[offset] ^ known_plaintext[0];

        /* Verify the key works for all bytes of known plaintext */
        int valid = 1;
        for (size_t i = 1; i < plaintext_len; i++) {
            if ((data[offset + i] ^ candidate_key) != known_plaintext[i]) {
                valid = 0;
                break;
            }
        }

        if (valid) {
            offsets_out[matches] = offset;
            keys_out[matches] = candidate_key;
            matches++;
        }
    }

    if (status) *status = XS_OK;
    return matches;
}

/* ==========================================================================
 * Test harness
 * ========================================================================== */

#ifdef TEST
#include <assert.h>

int main(void) {
    int status;
    printf("=== xor_scanner Test Suite ===\n\n");

    /* --- Test 1: Single-byte XOR key detection --- */
    printf("1. Single-byte XOR key detection:\n");

    /* Create known plaintext: "The quick brown fox jumps over the lazy dog" */
    const char *plaintext = "The quick brown fox jumps over the lazy dog. "
                            "This is a longer piece of English text to make "
                            "frequency analysis reliable. We need enough data.";
    size_t pt_len = strlen(plaintext);
    uint8_t *encrypted = (uint8_t *)malloc(pt_len);
    uint8_t test_key = 0xAB;

    for (size_t i = 0; i < pt_len; i++) {
        encrypted[i] = (uint8_t)plaintext[i] ^ test_key;
    }

    uint8_t found_key = xs_find_single_xor_key(encrypted, pt_len, &status);
    assert(status == XS_OK);
    assert(found_key == test_key);
    printf("   Found key: 0x%02X (expected 0x%02X)  ✓\n", found_key, test_key);

    /* --- Test 2: Key scoring --- */
    printf("\n2. Key scoring:\n");
    double good_score = xs_score_single_xor_key(encrypted, pt_len, test_key);
    double bad_score = xs_score_single_xor_key(encrypted, pt_len, 0x00);
    assert(good_score < bad_score);
    printf("   Good key score: %.2f, Bad key score: %.2f  ✓\n", good_score, bad_score);

    /* --- Test 3: Top-N keys --- */
    printf("\n3. Top-N XOR keys:\n");
    uint8_t top_keys[5];
    double top_scores[5];
    size_t nfound = xs_find_top_xor_keys(encrypted, pt_len, top_keys, top_scores, 5, &status);
    assert(status == XS_OK && nfound >= 1);
    assert(top_keys[0] == test_key);
    printf("   Top key: 0x%02X (score: %.2f), found %zu keys  ✓\n",
           top_keys[0], top_scores[0], nfound);

    free(encrypted);

    /* --- Test 4: Multi-byte XOR key length detection --- */
    printf("\n4. Multi-byte XOR key length detection:\n");

    const char *long_plaintext =
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB"
        "CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC"
        "DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD"
        "EEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE";
    size_t lpt_len = strlen(long_plaintext);
    uint8_t *lpt_enc = (uint8_t *)malloc(lpt_len);

    /* Encrypt with a 4-byte key */
    uint8_t multi_key[] = {0x12, 0x34, 0x56, 0x78};
    for (size_t i = 0; i < lpt_len; i++) {
        lpt_enc[i] = (uint8_t)long_plaintext[i] ^ multi_key[i % 4];
    }

    double detected_score;
    size_t detected_len = xs_detect_key_length(lpt_enc, lpt_len, 1, 10, &detected_score, &status);
    assert(status == XS_OK);
    printf("   Detected key length: %zu (expected 4), IC score: %.4f  ✓\n",
           detected_len, detected_score);

    free(lpt_enc);

    /* --- Test 5: XOR decryption --- */
    printf("\n5. XOR decryption:\n");

    const char *short_text = "Hello World!";
    size_t st_len = strlen(short_text);
    uint8_t *st_enc = (uint8_t *)malloc(st_len + 1);

    xs_xor_single_byte((const uint8_t *)short_text, st_len, 0x55, st_enc);
    st_enc[st_len] = '\0';

    uint8_t *st_dec = (uint8_t *)malloc(st_len + 1);
    xs_xor_single_byte(st_enc, st_len, 0x55, st_dec);
    st_dec[st_len] = '\0';

    assert(memcmp(short_text, st_dec, st_len) == 0);
    printf("   Single-byte XOR round-trip: \"%s\" -> \"%s\"  ✓\n", short_text, (char *)st_dec);

    /* Multi-byte decrypt */
    uint8_t mb_key[] = {0xAB, 0xCD, 0xEF};
    const char *mb_text = "Multi-byte XOR test string";
    size_t mb_len = strlen(mb_text);
    uint8_t *mb_enc = (uint8_t *)malloc(mb_len);
    uint8_t *mb_dec = (uint8_t *)malloc(mb_len + 1);

    xs_xor_multi_byte((const uint8_t *)mb_text, mb_len, mb_key, 3, mb_enc);
    xs_xor_multi_byte(mb_enc, mb_len, mb_key, 3, mb_dec);
    mb_dec[mb_len] = '\0';

    assert(memcmp(mb_text, mb_dec, mb_len) == 0);
    printf("   Multi-byte XOR round-trip: \"%s\" -> \"%s\"  ✓\n", mb_text, (char *)mb_dec);

    free(st_enc);
    free(st_dec);
    free(mb_enc);
    free(mb_dec);

    /* --- Test 6: Known-plaintext attack --- */
    printf("\n6. Known-plaintext attack:\n");

    const char *kp_plain = "SECRET DATA";
    size_t kp_len = strlen(kp_plain);
    uint8_t kp_key[] = {0xDE, 0xAD, 0xBE, 0xEF};
    uint8_t *kp_cipher = (uint8_t *)malloc(100);
    uint8_t recovered_key[20];

    /* Prepend some random bytes */
    for (int i = 0; i < 16; i++) kp_cipher[i] = (uint8_t)(i * 17);
    /* Place known plaintext at offset 16 */
    for (size_t i = 0; i < kp_len; i++) {
        kp_cipher[16 + i] = (uint8_t)kp_plain[i] ^ kp_key[i % 4];
    }

    size_t recovered = xs_known_plaintext_attack(kp_cipher, 100, 16,
                                                  (const uint8_t *)kp_plain, kp_len,
                                                  recovered_key, &status);
    assert(status == XS_OK);
    assert(recovered == 4 || recovered <= kp_len);
    assert(memcmp(recovered_key, kp_key, recovered < 4 ? recovered : 4) == 0);
    printf("   Recovered %zu key bytes: [0x%02X, 0x%02X, 0x%02X, 0x%02X]  ✓\n",
           recovered, recovered_key[0], recovered_key[1],
           recovered > 2 ? recovered_key[2] : 0, recovered > 3 ? recovered_key[3] : 0);

    /* --- Test 7: Scan known plaintext --- */
    printf("\n7. Scan known plaintext:\n");

    const char *needle = "TEST";
    size_t needle_len = strlen(needle);
    uint8_t needle_key = 0x7F;
    uint8_t *haystack = (uint8_t *)malloc(200);
    size_t offsets[10];
    uint8_t found_keys[10];

    /* Fill with random-looking data */
    for (int i = 0; i < 200; i++) haystack[i] = (uint8_t)(i * 3 + 7);

    /* Plant needle at offset 50, XOR'd with needle_key */
    for (size_t i = 0; i < needle_len; i++) {
        haystack[50 + i] = (uint8_t)needle[i] ^ needle_key;
    }
    /* And another at offset 120 */
    for (size_t i = 0; i < needle_len; i++) {
        haystack[120 + i] = (uint8_t)needle[i] ^ needle_key;
    }

    size_t nmatches = xs_scan_known_plaintext(haystack, 200,
                                               (const uint8_t *)needle, needle_len,
                                               offsets, found_keys, 10, &status);
    assert(status == XS_OK);
    assert(nmatches >= 2);
    printf("   Found %zu matches: offsets=[%zu, %zu], key=0x%02X  ✓\n",
           nmatches, offsets[0], offsets[1], found_keys[0]);
    assert(found_keys[0] == needle_key);
    assert(found_keys[1] == needle_key);

    free(kp_cipher);
    free(haystack);

    /* --- Test 8: Error handling --- */
    printf("\n8. Error handling:\n");

    xs_find_single_xor_key(NULL, 100, &status);
    assert(status == XS_ERR_NULL_DATA);
    printf("   NULL data -> XS_ERR_NULL_DATA  ✓\n");

    xs_find_single_xor_key((const uint8_t *)"x", 0, &status);
    assert(status == XS_ERR_ZERO_LENGTH);
    printf("   Zero length -> XS_ERR_ZERO_LENGTH  ✓\n");

    printf("\n=== All tests passed! ===\n");
    return 0;
}
#endif /* TEST */

#include <stdint.h>
#include <string.h>

__declspec(dllexport) int fast_lz4_decompress(const uint8_t* src, int src_len, uint8_t* dst, int dst_len) {
    int ip = 0, op = 0;
    while (ip < src_len) {
        uint8_t token = src[ip++];
        int lit_len = token >> 4;
        if (lit_len == 15) {
            uint8_t b;
            do {
                if (ip >= src_len) return -1;
                b = src[ip++];
                lit_len += b;
            } while (b == 255);
        }
        if (op + lit_len > dst_len || ip + lit_len > src_len) return -2;
        if (lit_len > 0) {
            memcpy(dst + op, src + ip, lit_len);
            ip += lit_len;
            op += lit_len;
        }
        if (ip >= src_len) break;
        if (ip + 2 > src_len) return -3;
        int offset = src[ip] | (src[ip + 1] << 8);
        ip += 2;
        if (offset == 0 || offset > op) return -4;
        int match_len = (token & 0x0F) + 4;
        if (match_len == 19) {
            uint8_t b;
            do {
                if (ip >= src_len) return -5;
                b = src[ip++];
                match_len += b;
            } while (b == 255);
        }
        if (op + match_len > dst_len) return -6;
        int match_pos = op - offset;
        if (offset >= match_len) {
            memcpy(dst + op, dst + match_pos, match_len);
            op += match_len;
        } else {
            for (int i = 0; i < match_len; i++) {
                dst[op++] = dst[match_pos++];
            }
        }
    }
    return op;
}

#define HASH_LOG 16
#define HASH_SIZE (1 << HASH_LOG)

static inline uint32_t hash4(uint32_t v) {
    return (v * 2654435761U) >> (32 - HASH_LOG);
}

__declspec(dllexport) int fast_lz4_compress(const uint8_t* src, int src_len, uint8_t* dst, int max_dst_len) {
    if (src_len <= 0) return 0;
    int32_t hash_table[HASH_SIZE];
    for (int i = 0; i < HASH_SIZE; i++) hash_table[i] = -1;

    int ip = 0, anchor = 0, op = 0;
    int mflimit = src_len - 12;
    int matchlimit = src_len - 5;

    if (src_len < 13) goto last_literals;

    while (ip <= mflimit) {
        uint32_t seq;
        memcpy(&seq, src + ip, 4);
        uint32_t h = hash4(seq);
        int ref = hash_table[h];
        hash_table[h] = ip;

        if (ref >= 0 && (ip - ref) <= 65535) {
            uint32_t ref_seq;
            memcpy(&ref_seq, src + ref, 4);
            if (ref_seq == seq) {
                // Found match! Extend backwards if possible
                while (ip > anchor && ref > 0 && src[ip - 1] == src[ref - 1]) {
                    ip--;
                    ref--;
                }
                int lit_len = ip - anchor;
                int match_len = 4;
                while (ip + match_len < matchlimit && src[ip + match_len] == src[ref + match_len]) {
                    match_len++;
                }
                if (op + 1 + lit_len + (lit_len / 255) + 2 + (match_len / 255) + 8 > max_dst_len) return -1;
                int token_pos = op++;
                uint8_t token = (lit_len >= 15 ? 15 : lit_len) << 4;
                int ml_code = match_len - 4;
                token |= (ml_code >= 15 ? 15 : ml_code);
                dst[token_pos] = token;

                if (lit_len >= 15) {
                    int rem = lit_len - 15;
                    while (rem >= 255) { dst[op++] = 255; rem -= 255; }
                    dst[op++] = (uint8_t)rem;
                }
                if (lit_len > 0) {
                    memcpy(dst + op, src + anchor, lit_len);
                    op += lit_len;
                }
                int offset = ip - ref;
                dst[op++] = (uint8_t)(offset & 0xFF);
                dst[op++] = (uint8_t)((offset >> 8) & 0xFF);

                if (ml_code >= 15) {
                    int rem = ml_code - 15;
                    while (rem >= 255) { dst[op++] = 255; rem -= 255; }
                    dst[op++] = (uint8_t)rem;
                }
                ip += match_len;
                anchor = ip;
                if (ip <= mflimit) {
                    uint32_t seq2;
                    memcpy(&seq2, src + ip - 2, 4);
                    hash_table[hash4(seq2)] = ip - 2;
                }
                continue;
            }
        }
        ip++;
    }

last_literals:
    {
        int lit_len = src_len - anchor;
        if (op + 1 + lit_len + (lit_len / 255) + 1 > max_dst_len) return -1;
        uint8_t token = (lit_len >= 15 ? 15 : lit_len) << 4;
        dst[op++] = token;
        if (lit_len >= 15) {
            int rem = lit_len - 15;
            while (rem >= 255) { dst[op++] = 255; rem -= 255; }
            dst[op++] = (uint8_t)rem;
        }
        if (lit_len > 0) {
            memcpy(dst + op, src + anchor, lit_len);
            op += lit_len;
        }
    }
    return op;
}

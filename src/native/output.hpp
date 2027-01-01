#ifndef CJSON5_OUTPUT_HPP
#define CJSON5_OUTPUT_HPP

// Writer layer shared by the two-stage render (encoder.cpp) and the fused
// default-encode walker (python.cpp): one source of truth for escaping,
// number formatting, separator policy and identifier quoting.

#include "encoder.hpp"
#include "parser.hpp"
#include "unicode.hpp"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>

namespace cjson5 {

constexpr unsigned char max_places = 19;  // 10^19 fits in unsigned long long.
static_assert(std::numeric_limits<unsigned long long>::digits10 >= max_places,
              "Decimal scale needs at least 64 bits");

// Exact-decimal decision shared by Builtins::try_fixed and the fused encoder
// walk in python.cpp. Restricts the fast path to binary64 values in Python's
// fixed notation range whose denominator and decimal remainders fit in 64 bits.
inline bool fixed_decimal(double value, unsigned long long& coefficient, bool& negative,
                          unsigned& places) {
    constexpr auto unit = 1ULL << 53;
    const auto x = std::fabs(value);
    if (!std::numeric_limits<double>::is_iec559 || std::numeric_limits<double>::digits != 53 ||
        !(x == 0 || (x >= 1.0 / 256 && x < unit))) return false;
    int exponent;
    const auto m = static_cast<unsigned long long>(std::frexp(x, &exponent) * unit);
    const auto shift = 53 - exponent;  // 0..60, including zero's exponent 0.
    const auto denominator = 1ULL << shift;
    coefficient = m >> shift;
    auto remainder = m & (denominator - 1);
    auto scale = 1ULL;
    // Generate exact digits of m / denominator. A decimal rounds back to
    // this value within half a binary step, including ties for even m. At
    // powers of two the lower step is smaller, so wait for exact division
    // (at most eight places in this range). Always emit at least ".0".
    //
    // remainder < denominator <= 2^60, so multiplying by ten is safe.
    // The first scale above denominator must succeed, since twice the
    // distance to the nearest integer is at most denominator. Thus scale
    // never exceeds 10 * denominator and coefficient stays below 10 * 2^53.
    for (unsigned char p = 1; p <= max_places; ++p) {
        scale *= 10;
        remainder *= 10;
        coefficient = coefficient * 10 + (remainder >> shift);
        remainder &= denominator - 1;
        if (m == unit / 2 && remainder) continue;
        const auto distance = 2 * std::min(remainder, denominator - remainder);
        if (distance > scale || (distance == scale && (m & 1))) continue;
        // Pick the nearest of equally short decimals, breaking ties to even.
        if (2 * remainder > denominator ||
            (2 * remainder == denominator && (coefficient & 1))) ++coefficient;
        negative = std::signbit(value) != 0;
        places = p;
        return true;
    }
    return false;
}

inline bool formatting_space(char32_t c) {
    return c == U' ' || c == U'\t' || c == U'\r' || c == U'\n';
}
inline bool identifier(TextView text, bool ascii, const std::atomic<bool>* cancel) {
    if (!text.size || !identifier_start(text.data[0])) return false;
    for (std::size_t i = 0; i < text.size; ++i) {
        if (i % 65536 == 0) check_cancel(cancel);
        const auto c = text.data[i];
        if (!identifier_part(c) || (ascii && c > 0xffff)) return false;
    }
    return true;
}
// Keep writable units inside the native string's initialized size, and track
// the produced prefix separately. Bulk growth amortizes string-library calls;
// finish shrinks to that prefix and moves it without a second output copy.
// Preserve the existing UTF-8 writer specialization on its established hot path.
class ByteBuffer {
    std::string storage;
    std::size_t used = 0;
    const std::size_t limit = storage.max_size();
    void grow(std::size_t required) {
        if (required > limit) throw std::bad_alloc();
        const auto capacity = storage.size();
        const auto doubled = capacity > limit - capacity ? limit : capacity * 2;
        storage.resize(std::max(required, doubled));
    }
    void room(std::size_t count) {
        if (count > limit - used) throw std::bad_alloc();
        if (count > storage.size() - used) grow(used + count);
    }
public:
    ByteBuffer() { storage.resize(storage.capacity()); }
    std::size_t size() const { return used; }
    std::size_t max_size() const { return limit; }
    void reserve(std::size_t count) { if (count > storage.size()) grow(count); }
    void push_back(char value) { room(1); storage[used++] = value; }
    void append(const char* data, std::size_t count) {
        room(count);
        if (count) std::memcpy(&storage[used], data, count);
        used += count;
    }
    void append(std::size_t count, char value) {
        room(count);
        if (count) std::memset(&storage[used], value, count);
        used += count;
    }
    bool quoted_ascii(const char* data, std::size_t count, char quote) {
        if (count > limit || 2 > limit - count) throw std::bad_alloc();
        room(count + 2);
        auto* field = &storage[used];
        field[0] = quote;
        unsigned special = 0;
        for (std::size_t i = 0; i < count; ++i) {
            const auto c = static_cast<unsigned char>(data[i]);
            special |= (c < 0x20) | (c > 0x7f) | (c == quote) | (c == '\\');
            field[i + 1] = static_cast<char>(c);
        }
        // Commit only safe spelling; the ordinary escaper overwrites the
        // tentative suffix on a miss. All storage is initialized and owned.
        if (special) return false;
        field[count + 1] = quote;
        used += count + 2;
        return true;
    }
    std::string finish() { storage.resize(used); return std::move(storage); }
};
template<class Text>
class UnitBuffer {
    using Unit = typename Text::value_type;
    Text storage;
    std::size_t used = 0;
    const std::size_t limit = storage.max_size();
    void grow(std::size_t required) {
        if (required > limit) throw std::bad_alloc();
        const auto capacity = storage.size();
        const auto doubled = capacity > limit - capacity ? limit : capacity * 2;
        storage.resize(std::max(required, doubled));
    }
    void room(std::size_t count) {
        if (count > limit - used) throw std::bad_alloc();
        if (count > storage.size() - used) grow(used + count);
    }
public:
    UnitBuffer() { storage.resize(storage.capacity()); }
    std::size_t size() const { return used; }
    std::size_t max_size() const { return limit; }
    void reserve(std::size_t count) { if (count > storage.size()) grow(count); }
    void push_back(Unit value) { room(1); storage[used++] = value; }
    void append(const Unit* data, std::size_t count) {
        room(count);
        if (count) std::memcpy(&storage[used], data, count * sizeof(Unit));
        used += count;
    }
    void append(std::size_t count, Unit value) {
        room(count);
        if (count) std::fill_n(storage.begin() + used, count, value);
        used += count;
    }
    void append_ascii(const char* data, std::size_t count) {
        room(count);
        std::copy_n(data, count, storage.begin() + used);
        used += count;
    }
    void append_units(const char32_t* data, std::size_t count) {
        room(count);
        const auto maximum = std::numeric_limits<typename std::make_unsigned<Unit>::type>::max();
        for (std::size_t i = 0; i < count; ++i) {
            if (data[i] > maximum) throw std::invalid_argument("Character exceeds native output width");
            storage[used + i] = static_cast<Unit>(data[i]);
        }
        used += count;
    }
    bool quoted_units(TextView input, char32_t quote, bool ascii) {
        if (input.size > limit || 2 > limit - input.size) throw std::bad_alloc();
        room(input.size + 2);
        auto* field = &storage[used];
        field[0] = static_cast<Unit>(quote);
        const auto maximum = std::numeric_limits<typename std::make_unsigned<Unit>::type>::max();
        unsigned special = 0;
        for (std::size_t i = 0; i < input.size; ++i) {
            const auto c = input.data[i];
            special |= (c < 0x20) | (c == quote) | (c == U'\\') |
                (c >= 0xd800 && c <= 0xdfff) | (c == 0x2028) | (c == 0x2029) |
                (c > 0x10ffff) | (c > maximum) | (ascii && c > 0x7f);
            field[i + 1] = static_cast<Unit>(c);
        }
        if (special) return false;
        field[input.size + 1] = static_cast<Unit>(quote);
        used += input.size + 2;
        return true;
    }
    bool quoted_ascii(const char* data, std::size_t count, char quote) {
        if (count > limit || 2 > limit - count) throw std::bad_alloc();
        room(count + 2);
        auto* field = &storage[used];
        field[0] = quote;
        unsigned special = 0;
        for (std::size_t i = 0; i < count; ++i) {
            const auto c = static_cast<unsigned char>(data[i]);
            special |= (c < 0x20) | (c > 0x7f) | (c == quote) | (c == '\\');
            field[i + 1] = static_cast<char>(c);
        }
        // Commit only safe spelling; the ordinary escaper overwrites the
        // tentative suffix on a miss. All storage is initialized and owned.
        if (special) return false;
        field[count + 1] = quote;
        used += count + 2;
        return true;
    }
    Text finish() { storage.resize(used); return std::move(storage); }
};
inline bool try_quoted_ascii(ByteBuffer& text, const char* data, std::size_t count, char quote) {
    return text.quoted_ascii(data, count, quote);
}
template<class Text>
inline bool try_quoted_ascii(UnitBuffer<Text>& text, const char* data, std::size_t count, char quote) {
    return text.quoted_ascii(data, count, quote);
}
template<class Text>
inline bool try_quoted_ascii(Text&, const char*, std::size_t, char) { return false; }
template<class Text>
inline bool try_quoted_units(UnitBuffer<Text>& text, TextView input, char32_t quote, bool ascii) {
    return text.quoted_units(input, quote, ascii);
}
template<class Text>
inline bool try_quoted_units(Text&, TextView, char32_t, bool) { return false; }
inline std::string finish_output(ByteBuffer&& text) { return text.finish(); }
template<class Text>
inline Text finish_output(UnitBuffer<Text>&& text) { return text.finish(); }
template<class Text>
inline Text finish_output(Text&& text) { return std::move(text); }
inline void append_ascii(ByteBuffer& text, const char* data, std::size_t count) {
    text.append(data, count);
}
template<class Text>
inline void append_ascii(UnitBuffer<Text>& text, const char* data, std::size_t count) {
    text.append_ascii(data, count);
}
inline void append_ascii(std::string& text, const char* data, std::size_t count) {
    text.append(data, count);
}
template<class Unit>
inline void append_ascii(std::basic_string<Unit>& text, const char* data, std::size_t count) {
    const auto start = text.size();
    text.resize(start + count);
    std::copy_n(data, count, text.begin() + start);
}
template<class Text>
inline void append_units(UnitBuffer<Text>& text, const char32_t* data, std::size_t count) {
    text.append_units(data, count);
}
inline void append_units(std::u32string& text, const char32_t* data, std::size_t count) {
    text.append(data, count);
}
template<class Unit>
inline void append_units(std::basic_string<Unit>& text, const char32_t* data, std::size_t count) {
    if (count > text.max_size() - text.size()) throw std::bad_alloc();
    const auto start = text.size();
    text.resize(start + count);
    const auto maximum = std::numeric_limits<typename std::make_unsigned<Unit>::type>::max();
    for (std::size_t i = 0; i < count; ++i) {
        if (data[i] > maximum) throw std::invalid_argument("Character exceeds native output width");
        text[start + i] = static_cast<Unit>(data[i]);
    }
}
template<class ByteText>
inline void append_range(ByteText& text, const char32_t* data, std::size_t count) {
    char bytes[4096];
    std::size_t used = 0;
    auto flush = [&] {
        if (used > text.max_size() - text.size()) throw std::bad_alloc();
        text.append(bytes, used);
        used = 0;
    };
    for (std::size_t i = 0; i < count; ++i) {
        if (used + 4 > sizeof(bytes)) flush();
        const auto c = data[i];
        if (c <= 0x7f) bytes[used++] = static_cast<char>(c);
        else {
            if (c <= 0x7ff) bytes[used++] = static_cast<char>(0xc0 | (c >> 6));
            else {
                if (c <= 0xffff) bytes[used++] = static_cast<char>(0xe0 | (c >> 12));
                else {
                    bytes[used++] = static_cast<char>(0xf0 | (c >> 18));
                    bytes[used++] = static_cast<char>(0x80 | ((c >> 12) & 0x3f));
                }
                bytes[used++] = static_cast<char>(0x80 | ((c >> 6) & 0x3f));
            }
            bytes[used++] = static_cast<char>(0x80 | (c & 0x3f));
        }
    }
    flush();
}
template<class Text>
inline void append_text(Text& text, const char32_t* data, std::size_t count, std::true_type) {
    append_units(text, data, count);
}
template<class Text>
inline void append_text(Text& text, const char32_t* data, std::size_t count, std::false_type) {
    append_range(text, data, count);
}
template<class Text, bool Prechecked = false,
         bool NativeUnits = !std::is_same<Text, std::string>::value>
class Output {
    using Unit = typename Text::value_type;
    const EncodeOptions& opts;
    using Buffer = typename std::conditional<NativeUnits, UnitBuffer<Text>, ByteBuffer>::type;
    typename std::conditional<Prechecked, Buffer, Text>::type text;
    std::size_t characters = 0;
    const std::atomic<bool>* cancel;
    std::size_t until_check = 0;
    void poll(std::size_t count) {
        if (Prechecked) return;
        if (count >= until_check) { check_cancel(cancel); until_check = 65536; }
        until_check -= std::min(count, until_check);
    }
    void room(std::size_t count) const {
        if (Prechecked) return;
        if (count > opts.max_size - characters) throw OutputSizeError(opts.max_size);
        if (count > text.max_size() - text.size()) throw std::bad_alloc();
    }
public:
    Output(const EncodeOptions& options, const std::atomic<bool>* token)
        : opts(options), cancel(token) {}
    void reserve(const Builtins& doc) {
        // Allow room for escapes and short numbers without a sizing pass.
        // Limit the initial reservation to 8 MiB. Growth is still checked.
        const auto cap = std::min<std::size_t>(opts.max_size, 8 * 1024 * 1024 / sizeof(Unit));
        if (doc.tokens.size() < 128 && doc.text.size() < 4096) return;
        std::size_t estimate = std::min(doc.ascii.size(), cap);
        estimate += 2 * std::min(doc.text.size(), (cap - estimate) / 2);
        estimate += 10 * std::min(doc.tokens.size(), (cap - estimate) / 10);
        text.reserve(estimate);
    }
    // Structural characters, generated escapes and decimal digits are ASCII
    // in both transports. Only copied ranges need UTF-8 transcoding.
    void ascii(char32_t c) {
        poll(1); room(1);
        text.push_back(static_cast<Unit>(c));
        if (!Prechecked) ++characters;
    }
    void ascii(const Unit* data, std::size_t count) {
        poll(count); room(count);
        text.append(data, count);
        if (!Prechecked) characters += count;
    }
    void add(const char32_t* data, std::size_t size) {
        room(size);
        for (std::size_t at = 0; at < size; at += 65536) {
            check_cancel(cancel);
            append_text(text, data + at, std::min<std::size_t>(65536, size - at),
                        std::integral_constant<bool, NativeUnits>{});
        }
        if (!Prechecked) characters += size;
    }
    void add(const std::u32string& s) { add(s.data(), s.size()); }
    void separator(const std::u32string& s) {
        if (s.size() <= 2) {
            ascii(s[0]);
            if (s.size() == 2) ascii(s[1]);
        } else add(s);
    }
    template<std::size_t N>
    void add(const char32_t (&s)[N]) {
        Unit units[N - 1];
        for (std::size_t i = 0; i < N - 1; ++i) units[i] = static_cast<Unit>(s[i]);
        ascii(units, N - 1);
    }
    void hex(char32_t c) {
        static constexpr char32_t digits[] = U"0123456789abcdef";
        Unit escaped[6] = {U'\\', U'u', 0, 0, 0, 0};
        for (std::size_t i = 0; i < 4; ++i)
            escaped[i + 2] = static_cast<Unit>(digits[(c >> (12 - i * 4)) & 15]);
        ascii(escaped, 6);
    }
    // Small ASCII fields can be checked and narrowed in one pass. Commit
    // only after the entire field proves safe, otherwise use normal escaping.
    template<class Char>
    bool short_ascii(const Char* data, std::size_t size, char32_t quote) {
        constexpr std::size_t limit = Builtins::short_limit;
        if (size > limit) return false;
        Unit field[limit + 2];
        field[0] = static_cast<Unit>(quote);
        for (std::size_t i = 0; i < size; ++i) {
            const auto c = static_cast<char32_t>(data[i]);
            if (c < 0x20 || c > 0x7f || c == quote || c == U'\\') return false;
            field[i + 1] = static_cast<Unit>(c);
        }
        field[size + 1] = field[0];
        ascii(field, size + 2);
        return true;
    }
    void quoted_ascii(const char* data, std::size_t size) {
        const auto quote = opts.single_quotes ? '\'' : '"';
        if (Prechecked && try_quoted_ascii(text, data, size, quote)) return;
        if (short_ascii(data, size, quote)) return;
        ascii(quote);
        auto run = [&](const char* start, std::size_t count) {
            poll(count); room(count);
            append_ascii(text, start, count);
            if (!Prechecked) characters += count;
        };
        for (std::size_t base = 0; base < size;) {
            check_cancel(cancel);
            const auto count = std::min<std::size_t>(65536, size - base);
            const auto* chunk = data + base;
            // No early exits: compilers can vectorize this validation. Most
            // response text needs only one scan and a bulk byte copy.
            unsigned special = 0;
            for (std::size_t i = 0; i < count; ++i) {
                const auto c = static_cast<unsigned char>(chunk[i]);
                special |= (c < 0x20) | (c > 0x7f) | (c == quote) | (c == '\\');
            }
            if (!special) run(chunk, count);
            else {
                std::size_t start = 0;
                for (std::size_t i = 0; i < count; ++i) {
                    const auto c = static_cast<unsigned char>(chunk[i]);
                    if (c > 0x7f) throw std::invalid_argument("Invalid ASCII field");
                    if (c >= 0x20 && c != quote && c != '\\') continue;
                    if (i != start) run(chunk + start, i - start);
                    if (c == quote || c == '\\') { ascii('\\'); ascii(c); }
                    else if (c == '\b') add(U"\\b");
                    else if (c == '\f') add(U"\\f");
                    else if (c == '\n') add(U"\\n");
                    else if (c == '\r') add(U"\\r");
                    else if (c == '\t') add(U"\\t");
                    else hex(c);
                    start = i + 1;
                }
                if (start != count) run(chunk + start, count - start);
            }
            base += count;
        }
        ascii(quote);
    }
    void quoted(TextView s, bool bare = false) {
        const auto quote = opts.single_quotes ? U'\'' : U'"';
        if (NativeUnits && Prechecked && !bare && try_quoted_units(text, s, quote, opts.ensure_ascii)) return;
        if (!bare && short_ascii(s.data, s.size, quote)) return;
        if (!bare) ascii(quote);
        std::size_t start = 0;
        for (std::size_t i = 0; i < s.size; ++i) {
            if (i % 65536 == 0) check_cancel(cancel);
            const auto c = s.data[i];
            const bool escape = (!bare && (c == quote || c == U'\\')) ||
                c < 0x20 || (c >= 0xd800 && c <= 0xdfff) || c == 0x2028 || c == 0x2029 ||
                (opts.ensure_ascii && c > 0x7f);
            if (!escape && c <= 0x10ffff) continue;
            if (i != start) add(s.data + start, i - start);
            if (c > 0x10ffff) throw std::invalid_argument("Invalid Unicode code point");
            if (!bare && (c == quote || c == U'\\')) { ascii(U'\\'); ascii(c); }
            else if (c == U'\b') add(U"\\b");
            else if (c == U'\f') add(U"\\f");
            else if (c == U'\n') add(U"\\n");
            else if (c == U'\r') add(U"\\r");
            else if (c == U'\t') add(U"\\t");
            else if (c < 0x20 || (c >= 0xd800 && c <= 0xdfff) ||
                     c == 0x2028 || c == 0x2029 || (opts.ensure_ascii && c > 0x7f)) {
                if (c > 0xffff) {
                    hex(0xd800 + ((c - 0x10000) >> 10));
                    hex(0xdc00 + ((c - 0x10000) & 1023));
                } else hex(c);
            }
            start = i + 1;
        }
        if (start != s.size) add(s.data + start, s.size - start);
        if (!bare) ascii(quote);
    }
    void newline(std::size_t depth) {
        ascii(U'\n');
        const auto unit = opts.indent_spaces ? opts.indent_spaces : opts.indent.size();
        if (unit && depth > (opts.max_size - characters) / unit)
            throw OutputSizeError(opts.max_size);
        room(depth * unit);
        if (opts.indent_spaces) {
            for (std::size_t left = depth * unit; left;) {
                check_cancel(cancel);
                const auto count = std::min<std::size_t>(left, 65536);
                text.append(count, ' ');
                if (!Prechecked) characters += count;
                left -= count;
            }
        }
        else if (unit) for (std::size_t i = 0; i < depth; ++i) add(opts.indent);
    }
    void decimal(unsigned long long magnitude, bool negative, unsigned places) {
        // Up to 19 decimal places, a leading zero, a point and a sign.
        Unit digits[std::numeric_limits<unsigned long long>::digits10 + 3];
        auto* end = digits + sizeof(digits) / sizeof(*digits);
        auto* p = end;
        if (places) {
            for (unsigned i = 0; i < places; ++i) {
                *--p = static_cast<Unit>('0' + magnitude % 10);
                magnitude /= 10;
            }
            *--p = '.';
        }
        do {
            *--p = static_cast<Unit>('0' + magnitude % 10);
            magnitude /= 10;
        } while (magnitude);
        if (negative) *--p = '-';
        ascii(p, static_cast<std::size_t>(end - p));
    }
    void integer(long long value) {
        // Unsigned subtraction also handles the most negative signed value.
        const auto bits = static_cast<unsigned long long>(value);
        decimal(value < 0 ? 0ULL - bits : bits, value < 0, 0);
    }
    void item(bool first, std::size_t depth) {
        if (!first) separator(opts.item_separator);
        if (opts.pretty) newline(depth);
    }
    void key(TextView name) {
        quoted(name, !opts.quote_keys && identifier(name, opts.ensure_ascii, cancel));
        separator(opts.key_separator);
    }
    void close(bool object, bool empty, std::size_t depth) {
        if (!empty) {
            if (opts.trailing_commas) ascii(U',');
            if (opts.pretty) newline(depth);
        }
        ascii(object ? U'}' : U']');
    }
    Text finish() { return finish_output(std::move(text)); }
};
inline void validate_format(const EncodeOptions& opts, const std::atomic<bool>* cancel) {
    std::size_t formatting_units = 0;
    auto space = [&](char32_t c) {
        if (formatting_units++ % 65536 == 0) check_cancel(cancel);
        return formatting_space(c);
    };
    for (const auto c : opts.indent)
        if (!space(c)) throw std::invalid_argument("Invalid indent");
    for (const auto* sep : {&opts.item_separator, &opts.key_separator}) {
        const auto first = sep == &opts.item_separator ? U',' : U':';
        if (sep->empty() || (*sep)[0] != first ||
            !std::all_of(sep->begin() + 1, sep->end(), space))
            throw std::invalid_argument("Invalid separator");
    }
}

}  // namespace cjson5

#endif  // CJSON5_OUTPUT_HPP

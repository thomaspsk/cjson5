#ifndef CJSON5_ENCODER_HPP
#define CJSON5_ENCODER_HPP
#include "parser.hpp"
#include <deque>
#include <initializer_list>
#include <limits>
#include <utility>

namespace cjson5 {
// Encoder snapshots are built top down and own independently supplied strings.
struct Node {
    Kind kind;
    std::u32string text;
    std::vector<std::size_t> children;
    std::vector<std::u32string> keys;
};
struct Document {
    // Blocks avoid moving all existing nodes and retaining both buffers during
    // growth of expanded graphs. Indexes remain the native graph's references.
    std::deque<Node> nodes;
};
// Exact builtins arrive in preorder. Object keys are string tokens immediately
// before their values. Text is concatenated in token order, without terminators.
struct Builtins {
    // Ordinary tags are Kind values. ASCII strings have their own
    // tag. Fixed decimal tags include their sign and number of places.
    enum : unsigned { ascii_tag = 8, positive_decimal = 32, negative_decimal = 64 };
    static_assert(static_cast<unsigned>(Kind::null) < ascii_tag, "Overlapping builtin tags");
    struct Token {
        unsigned tag;
        long long value;
        Token(unsigned type, long long payload) : tag(type), value(payload) {}
        Token(Kind kind, long long payload) : Token(static_cast<unsigned>(kind), payload) {}
    };
    // Only payloads outside the inline range need a full-width slot. The
    // lowest signed 24-bit value marks the next slot in overflow, even when
    // the value itself equals the marker. Entries never cross a process ABI.
    struct Entry {
        unsigned tag : 8;
        signed int payload : 24;
    };
    static constexpr int extended = -(1 << 23);
    std::vector<Entry> tokens;
    std::vector<long long> overflow;
    std::string ascii;
    std::u32string text;
    // Binding hint for non-ASCII source fields: 0 (none), 1, 2 or 4 bytes.
    // Native output still validates every character independently of this hint.
    unsigned text_width = 0;
    static constexpr std::size_t short_limit = 32;
    Builtins() = default;
    Builtins(std::initializer_list<Token> values, std::u32string strings)
        : text(std::move(strings)) {
        for (auto token : values) append(token);
    }
    void append(Token token) {
        if (token.tag > 255) throw std::invalid_argument("Invalid builtin tag");
        auto value = token.value;
        if (value <= extended || value >= -extended) {
            overflow.push_back(value);
            value = extended;
        }
        tokens.push_back({token.tag, static_cast<int>(value)});
    }
    // False leaves the snapshot unchanged for the binding's repr fallback.
    bool try_fixed(double value);
};
// For native parse/render round trips and storage measurements.
Document snapshot(const ParsedDocument& parsed);

struct EncodeOptions {
    bool ensure_ascii = true, quote_keys = true, single_quotes = false;
    bool trailing_commas = false, pretty = false;
    std::u32string indent, item_separator = U", ", key_separator = U": ";
    // A numeric indent remains a count instead of allocating that many spaces.
    std::size_t indent_spaces = 0;
    std::size_t max_size = std::numeric_limits<std::size_t>::max();
};
struct OutputSizeError : std::runtime_error {
    std::size_t limit;
    explicit OutputSizeError(std::size_t cap)
        : std::runtime_error("Maximum output size exceeded"), limit(cap) {}
};
// Validate an owned flat tree and render without recursion or Python access.
std::u32string render(const Document& doc, const EncodeOptions& options,
                      const std::atomic<bool>* cancel = nullptr);
// Synchronous binding transport. Unicode surrogates remain escaped according
// to the shared formatting policy, so the result is well-formed UTF-8.
std::string render_utf8(const Document& doc, const EncodeOptions& options,
                        const std::atomic<bool>* cancel = nullptr);
// Native-width text transports, one output unit per Unicode character. Output
// that cannot fit the chosen width is rejected; astral values need render().
std::string render_latin1(const Builtins& doc, const EncodeOptions& options);
std::u16string render_bmp(const Builtins& doc, const EncodeOptions& options);
std::string render_utf8(const Builtins& doc, const EncodeOptions& options);
std::u32string render(const Builtins& doc, const EncodeOptions& options);
}  // namespace cjson5
#endif

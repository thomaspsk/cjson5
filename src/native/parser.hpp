#ifndef CJSON5_PARSER_HPP
#define CJSON5_PARSER_HPP

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace cjson5 {
enum class Kind { object, array, string, integer, floating, constant, boolean, null };
struct Key {
    std::size_t pos = std::u32string::npos;
    std::size_t length = 0;
};
// Children precede their parent in source-order postorder. Each object member
// carries its key, so conversion only needs a stack of completed values.
struct ParsedNode {
    Kind kind;
    std::size_t pos;
    std::size_t size;  // Direct child count for containers, text length otherwise.
    Key key;
    bool container() const { return kind == Kind::object || kind == Kind::array; }
};
template<class Char> struct BasicTextView {
    const Char* data;
    std::size_t size;
};
using TextView = BasicTextView<char32_t>;
struct ParseError : std::runtime_error {
    std::size_t pos;
    ParseError(const char* message, std::size_t position)
        : std::runtime_error(message), pos(position) {}
};
// Narrow scans decode escapes in place. Code points beyond the chosen width
// request a wider retry before any Python conversion or callbacks occur.
struct RequiresUnicode : std::invalid_argument {
    RequiresUnicode() : std::invalid_argument("Escaped code point requires Unicode storage") {}
};
struct DepthError : ParseError {
    std::size_t observed;
    DepthError(std::size_t position, std::size_t depth)
        : ParseError("Maximum depth exceeded", position), observed(depth) {}
};
struct ParsedDocument {
    std::u32string source;
    std::vector<ParsedNode> nodes;
    std::size_t raw_separator = std::u32string::npos;
    // Views borrow from this document only. Stored offsets survive moves,
    // including moves of short strings held inline by the standard library.
    TextView text(const ParsedNode& node) const;
    TextView key(const ParsedNode& node) const;
};
// Default synchronous conversion needs only a forward walk. Store object
// keys as string entries immediately before their values. Positions point
// to the first decoded character for strings and the token start otherwise.
template<class Char> struct CompactDocument {
    static constexpr std::size_t max_length = (1u << 29) - 1;
    struct Entry {
        std::uint32_t pos;
        unsigned tag : 3;
        unsigned size : 29;
        Kind kind() const { return static_cast<Kind>(tag); }
    };
    std::basic_string<Char> source;
    std::vector<Entry> nodes;
    std::size_t raw_separator = std::u32string::npos;
    // A one-byte document decoded no non-ASCII string/key escape. Combined
    // with an independently proven ASCII source, all decoded spans are ASCII.
    bool ascii_escapes = true;
    static BasicTextView<Char> text(BasicTextView<Char> input, const Entry& node) {
        if (node.pos > input.size || node.size > input.size - node.pos)
            throw std::out_of_range("Invalid compact text span");
        return {input.data + node.pos, node.size};
    }
    BasicTextView<Char> text(const Entry& node) const {
        return text({source.data(), source.size()}, node);
    }
};
CompactDocument<char> parse_latin1(std::string&& source, std::size_t max_depth = 512,
                                    bool strict_json = false);
// Borrow immutable, unescaped Latin-1 input for this scan. The returned source
// is empty; entry spans refer to the caller's input, which must outlive conversion.
CompactDocument<char> parse_unescaped(BasicTextView<char> source, std::size_t max_depth = 512,
                                      bool strict_json = false);
CompactDocument<char16_t> parse_bmp(std::u16string&& source, std::size_t max_depth = 512,
                                   bool strict_json = false);
CompactDocument<char32_t> parse_compact(std::u32string&& source, std::size_t max_depth = 512, bool strict_json = false);
// ASCII source with Latin-1 decoded spans. Wider escapes request a retry.
CompactDocument<char> parse_ascii(std::string&& source, std::size_t max_depth = 512, bool strict_json = false);
struct Cancelled : std::runtime_error {
    Cancelled() : std::runtime_error("Native operation cancelled") {}
};
inline void check_cancel(const std::atomic<bool>* cancel) {
    if (cancel && cancel->load(std::memory_order_relaxed)) throw Cancelled();
}
// Owned flat storage and explicit stacks avoid native recursion, even at high caps.
ParsedDocument parse(std::u32string&& source, std::size_t max_depth = 512,
                     const std::atomic<bool>* cancel = nullptr, bool strict_json = false);
ParsedDocument parse(const std::u32string& source, std::size_t max_depth = 512,
                     const std::atomic<bool>* cancel = nullptr, bool strict_json = false);
// Validate one complete non-string scalar using the parser's scanner. Borrows
// immutable text for this call and does not allocate a document or copy tokens.
void validate_literal(const std::u32string& source, const std::atomic<bool>* cancel = nullptr);
}  // namespace cjson5
#endif

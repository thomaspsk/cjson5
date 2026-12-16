#ifndef CJSON5_PARSER_HPP
#define CJSON5_PARSER_HPP

#include <atomic>
#include <cstddef>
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
struct TextView {
    const char32_t* data;
    std::size_t size;
};
struct ParseError : std::runtime_error {
    std::size_t pos;
    ParseError(const char* message, std::size_t position)
        : std::runtime_error(message), pos(position) {}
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
struct Cancelled : std::runtime_error {
    Cancelled() : std::runtime_error("Native operation cancelled") {}
};
inline void check_cancel(const std::atomic<bool>* cancel) {
    if (cancel && cancel->load(std::memory_order_relaxed)) throw Cancelled();
}
// Owned flat storage and explicit stacks avoid native recursion, even at high caps.
ParsedDocument parse(std::u32string&& source, std::size_t max_depth = 512,
                     const std::atomic<bool>* cancel = nullptr);
ParsedDocument parse(const std::u32string& source, std::size_t max_depth = 512,
                     const std::atomic<bool>* cancel = nullptr);
}  // namespace cjson5
#endif

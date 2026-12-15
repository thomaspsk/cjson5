#ifndef CJSON5_PARSER_HPP
#define CJSON5_PARSER_HPP

#include <atomic>
#include <cstddef>
#include <stdexcept>
#include <string>
#include <vector>

namespace cjson5 {
enum class Kind { object, array, string, integer, floating, constant, boolean, null };
struct Node {
    Kind kind;
    std::size_t pos;
    std::u32string text;
    std::vector<std::size_t> children;
    std::vector<std::u32string> keys;
    std::vector<std::size_t> key_positions;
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
struct Document {
    std::vector<Node> nodes;
    // Source-order postorder ensures left siblings' callbacks complete first.
    std::vector<std::size_t> completed;
    std::size_t raw_separator = std::u32string::npos;
};
struct Cancelled : std::runtime_error {
    Cancelled() : std::runtime_error("Native operation cancelled") {}
};
inline void check_cancel(const std::atomic<bool>* cancel) {
    if (cancel && cancel->load(std::memory_order_relaxed)) throw Cancelled();
}
// Owned flat storage and explicit stacks avoid native recursion, even at high caps.
Document parse(const std::u32string& source, std::size_t max_depth = 512,
               const std::atomic<bool>* cancel = nullptr);
}  // namespace cjson5
#endif

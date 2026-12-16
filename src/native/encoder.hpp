#ifndef CJSON5_ENCODER_HPP
#define CJSON5_ENCODER_HPP
#include "parser.hpp"
#include <limits>

namespace cjson5 {
// Encoder snapshots are built top down and own independently supplied strings.
struct Node {
    Kind kind;
    std::u32string text;
    std::vector<std::size_t> children;
    std::vector<std::u32string> keys;
};
struct Document {
    std::vector<Node> nodes;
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
}  // namespace cjson5
#endif

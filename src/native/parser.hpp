#ifndef CJSON5_PARSER_HPP
#define CJSON5_PARSER_HPP

#include <cstddef>
#include <stdexcept>
#include <string>
#include <vector>

namespace cjson5 {

// M0 only: containers and unescaped quoted keys. M1 extends this arena.
enum class Kind { object, array };
struct Node {
    Kind kind;
    std::vector<std::size_t> children;
    std::vector<std::u32string> keys;
};
struct ParseError : std::runtime_error {
    std::size_t pos;
    ParseError(const char* message, std::size_t position)
        : std::runtime_error(message), pos(position) {}
};
struct Unsupported : ParseError { using ParseError::ParseError; };
struct DepthError : ParseError { using ParseError::ParseError; };

// Own all source/node storage. Node indices avoid recursive destruction.
std::vector<Node> parse(const std::u32string& source);

}  // namespace cjson5
#endif

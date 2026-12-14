#include "parser.hpp"
#include <utility>

namespace cjson5 {
namespace {
enum class Phase { first, key, colon, value, comma };
struct Frame { std::size_t node; Phase phase; };

bool line_end(char32_t c) {
    return c == U'\r' || c == U'\n' || c == 0x2028 || c == 0x2029;
}

class Parser {
    const std::u32string& source;
    std::size_t pos = 0;
    std::vector<Node> nodes;
    std::vector<Frame> stack;

    void trivia() {
        while (pos < source.size()) {
            const auto c = source[pos];
            if (c == U' ' || c == U'\t' || c == U'\v' || c == U'\f' ||
                line_end(c) || c == 0xfeff) {
                ++pos;
            } else if (c == U'/' && source.size() - pos >= 2) {
                if (source[pos + 1] == U'/') {
                    pos += 2;
                    while (pos < source.size() && !line_end(source[pos])) ++pos;
                } else if (source[pos + 1] == U'*') {
                    pos += 2;
                    while (source.size() - pos >= 2 &&
                           !(source[pos] == U'*' && source[pos + 1] == U'/')) ++pos;
                    if (source.size() - pos < 2)
                        throw ParseError("Unterminated comment", source.size());
                    pos += 2;
                } else {
                    break;
                }
            } else {
                break;
            }
        }
    }

    void container() {
        if (pos == source.size()) throw ParseError("Expected value", pos);
        const auto c = source[pos];
        if (c != U'{' && c != U'[') {
            if (c == U'\'' || c == U'"' || c == U'+' || c == U'-' || c == U'.' ||
                (c >= U'0' && c <= U'9') || c == U't' || c == U'f' ||
                c == U'n' || c == U'I' || c == U'N')
                throw Unsupported("Scalar values are not implemented yet (M1)", pos);
            throw ParseError("Expected container", pos);
        }
        if (stack.size() >= 512) throw DepthError("Maximum depth exceeded", pos);
        const auto index = nodes.size();
        nodes.push_back(Node{c == U'{' ? Kind::object : Kind::array, {}, {}});
        if (!stack.empty()) nodes[stack.back().node].children.push_back(index);
        stack.push_back(Frame{index, Phase::first});
        ++pos;
    }

    std::u32string key() {
        const auto quote = source[pos];
        if (quote != U'\'' && quote != U'"')
            throw Unsupported("Unquoted keys are not implemented yet (M1)", pos);
        ++pos;
        std::u32string result;
        while (pos < source.size() && source[pos] != quote) {
            if (source[pos] == U'\r' || source[pos] == U'\n')
                throw ParseError("Unescaped line break in key", pos);
            if (source[pos] == U'\\' || source[pos] == 0x2028 || source[pos] == 0x2029)
                throw Unsupported("Key escapes/separator warnings are not implemented yet (M1)", pos);
            result.push_back(source[pos++]);
        }
        if (pos == source.size()) throw ParseError("Unterminated key", pos);
        ++pos;
        return result;
    }

public:
    explicit Parser(const std::u32string& text) : source(text) {}
    std::vector<Node> run() {
        trivia();
        container();
        while (!stack.empty()) {
            trivia();
            if (pos == source.size()) throw ParseError("Unclosed container", pos);
            const auto index = stack.back().node;
            const auto phase = stack.back().phase;
            const bool object = nodes[index].kind == Kind::object;
            const auto close = object ? U'}' : U']';
            const auto c = source[pos];
            if (phase == Phase::first || phase == Phase::key) {
                if (c == close) { ++pos; stack.pop_back(); continue; }
                if (c == U',' || c == U'}' || c == U']')
                    throw ParseError("Expected key or value", pos);
                if (object) {
                    nodes[index].keys.push_back(key());
                    stack.back().phase = Phase::colon;
                } else {
                    stack.back().phase = Phase::comma;
                    container();
                }
            } else if (phase == Phase::colon) {
                if (c != U':') throw ParseError("Expected ':'", pos);
                ++pos;
                stack.back().phase = Phase::value;
            } else if (phase == Phase::value) {
                stack.back().phase = Phase::comma;
                container();
            } else {
                if (c == close) { ++pos; stack.pop_back(); }
                else if (c == U',') { ++pos; stack.back().phase = Phase::key; }
                else throw ParseError("Expected ',' or closing delimiter", pos);
            }
        }
        trivia();
        if (pos != source.size()) throw ParseError("Extra data", pos);
        return std::move(nodes);
    }
};
}  // namespace

std::vector<Node> parse(const std::u32string& source) { return Parser(source).run(); }
}  // namespace cjson5

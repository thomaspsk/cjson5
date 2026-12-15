#include "parser.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <utility>

namespace cjson5 {
namespace {
enum class Phase { first, key, colon, value, comma };
struct Frame { std::size_t node; Phase phase; };
bool digit(char32_t c) { return c >= U'0' && c <= U'9'; }
int hex(char32_t c) {
    if (digit(c)) return static_cast<int>(c - U'0');
    if (c >= U'a' && c <= U'f') return static_cast<int>(c - U'a' + 10);
    if (c >= U'A' && c <= U'F') return static_cast<int>(c - U'A' + 10);
    return -1;
}
class Parser {
    const std::u32string& source;
    const std::size_t max_depth;
    const std::atomic<bool>* cancel;
    std::size_t next_check = 0;
    void poll() {
        if (pos >= next_check) {
            check_cancel(cancel);
            next_check = pos + 65536;
        }
    }
    std::size_t pos = 0;
    Document doc;
    std::vector<Frame> stack;

    char32_t peek() const { return pos < source.size() ? source[pos] : U'\0'; }
    bool take(char32_t c) {
        if (pos < source.size() && source[pos] == c) { ++pos; return true; }
        return false;
    }
    void trivia() {
        while (pos < source.size()) {
            poll();
            const auto c = source[pos];
            if (whitespace(c)) ++pos;
            else if (c == U'/' && source.size() - pos >= 2) {
                if (source[pos + 1] == U'/') {
                    pos += 2;
                    while (pos < source.size() && !line_end(source[pos])) { poll(); ++pos; }
                } else if (source[pos + 1] == U'*') {
                    pos += 2;
                    while (source.size() - pos >= 2 &&
                           !(source[pos] == U'*' && source[pos + 1] == U'/')) { poll(); ++pos; }
                    if (source.size() - pos < 2)
                        throw ParseError("Unterminated comment", source.size());
                    pos += 2;
                } else break;
            } else break;
        }
    }
    char32_t hex_escape(std::size_t count) {
        char32_t result = 0;
        for (std::size_t i = 0; i < count; ++i) {
            if (pos == source.size() || hex(source[pos]) < 0)
                throw ParseError("Invalid hexadecimal escape", pos);
            result = result * 16 + static_cast<char32_t>(hex(source[pos++]));
        }
        return result;
    }
    std::u32string string() {
        const auto quote = source[pos++];
        std::u32string result;
        while (pos < source.size()) {
            poll();
            const auto at = pos;
            auto c = source[pos++];
            if (c == quote) return result;
            if (c == U'\r' || c == U'\n') throw ParseError("Unescaped line break", at);
            if (c != U'\\') {
                if ((c == 0x2028 || c == 0x2029) && doc.raw_separator == std::u32string::npos)
                    doc.raw_separator = at;
                result.push_back(c);
                continue;
            }
            if (pos == source.size()) throw ParseError("Incomplete escape", pos);
            c = source[pos++];
            if (line_end(c)) {
                if (c == U'\r') take(U'\n');
                continue;
            }
            switch (c) {
                case U'b': c = U'\b'; break;
                case U'f': c = U'\f'; break;
                case U'n': c = U'\n'; break;
                case U'r': c = U'\r'; break;
                case U't': c = U'\t'; break;
                case U'v': c = U'\v'; break;
                case U'0':
                    if (digit(peek())) throw ParseError("Digit after zero escape", pos);
                    c = U'\0'; break;
                case U'x': c = hex_escape(2); break;
                case U'u': {
                    c = hex_escape(4);
                    // Combine only adjacent escaped UTF-16 surrogate pairs.
                    if (c >= 0xd800 && c <= 0xdbff && source.size() - pos >= 6 &&
                        source[pos] == U'\\' && source[pos + 1] == U'u') {
                        char32_t low = 0;
                        bool valid = true;
                        for (std::size_t j = 2; j < 6; ++j) {
                            const int h = hex(source[pos + j]);
                            if (h < 0) { valid = false; break; }
                            low = low * 16 + static_cast<char32_t>(h);
                        }
                        if (valid && low >= 0xdc00 && low <= 0xdfff) {
                            c = 0x10000 + (c - 0xd800) * 0x400 + low - 0xdc00;
                            pos += 6;
                        }
                    }
                    break;
                }
                default:
                    if (digit(c)) throw ParseError("Invalid decimal escape", pos - 1);
            }
            result.push_back(c);
        }
        throw ParseError("Unterminated string", pos);
    }
    std::u32string key() {
        if (peek() == U'\'' || peek() == U'"') return string();
        std::u32string result;
        while (pos < source.size()) {
            poll();
            const auto at = pos;
            auto c = source[pos];
            if (c == U'\\') {
                ++pos;
                if (!take(U'u')) throw ParseError("Expected identifier Unicode escape", pos);
                c = hex_escape(4);
                if (!(result.empty() ? identifier_start(c) : identifier_part(c)))
                    throw ParseError("Invalid escaped identifier character", at);
            } else {
                if (!(result.empty() ? identifier_start(c) : identifier_part(c))) break;
                ++pos;
            }
            result.push_back(c);
        }
        if (result.empty()) throw ParseError("Expected object key", pos);
        return result;
    }
    bool word(const std::u32string& text) {
        if (source.compare(pos, text.size(), text) != 0) {
            const auto remaining = source.size() - pos;
            if (remaining && remaining < text.size() &&
                text.compare(0, remaining, source, pos, remaining) == 0)
                throw ParseError("Incomplete token", source.size());
            return false;
        }
        pos += text.size();
        return true;
    }
    Kind number() {
        if (!take(U'+')) take(U'-');
        if (word(U"Infinity") || word(U"NaN")) return Kind::constant;
        if (take(U'0')) {
            if (take(U'x') || take(U'X')) {
                const auto start = pos;
                while (pos < source.size() && hex(source[pos]) >= 0) { poll(); ++pos; }
                if (pos == start) throw ParseError("Expected hexadecimal digit", pos);
                return Kind::integer;
            }
            if (digit(peek())) throw ParseError("Leading decimal zero", pos);
        } else {
            const auto start = pos;
            while (pos < source.size() && digit(source[pos])) { poll(); ++pos; }
            if (start == pos && peek() != U'.') throw ParseError("Expected number", pos);
        }
        bool floating = false;
        if (take(U'.')) {
            floating = true;
            const auto start = pos;
            while (pos < source.size() && digit(source[pos])) { poll(); ++pos; }
            // A leading dot requires a following decimal digit.
            if (start == pos && (start < 2 || !digit(source[start - 2])))
                throw ParseError("Expected fractional digit", pos);
        }
        if (take(U'e') || take(U'E')) {
            floating = true;
            if (!take(U'+')) take(U'-');
            const auto start = pos;
            while (pos < source.size() && digit(source[pos])) { poll(); ++pos; }
            if (start == pos) throw ParseError("Expected exponent digit", pos);
        }
        return floating ? Kind::floating : Kind::integer;
    }
    std::u32string lexeme(std::size_t start) {
        std::u32string text;
        for (auto at = start; at < pos; at += 65536) {
            check_cancel(cancel);
            text.append(source, at, std::min<std::size_t>(65536, pos - at));
        }
        return text;
    }
    void value() {
        if (pos == source.size()) throw ParseError("Expected value", pos);
        const auto start = pos;
        const auto c = peek();
        const auto index = doc.nodes.size();
        if (index % 256 == 0) check_cancel(cancel);
        Node node{Kind::null, start, {}, {}, {}, {}};
        const bool container = c == U'{' || c == U'[';
        if (container) {
            if (stack.size() >= max_depth) throw DepthError(pos, stack.size() + 1);
            node.kind = c == U'{' ? Kind::object : Kind::array;
            ++pos;
        } else if (c == U'\'' || c == U'"') {
            node.kind = Kind::string;
            node.text = string();
        } else if (word(U"true") || word(U"false")) {
            node.kind = Kind::boolean;
            node.text = lexeme(start);
        } else if (word(U"null")) node.kind = Kind::null;
        else if (c == U'+' || c == U'-' || c == U'.' || digit(c) || c == U'I' || c == U'N') {
            node.kind = number();
            node.text = lexeme(start);
        } else throw ParseError("Expected value", pos);
        doc.nodes.push_back(std::move(node));
        if (!stack.empty()) doc.nodes[stack.back().node].children.push_back(index);
        if (container) stack.push_back(Frame{index, Phase::first});
        else doc.completed.push_back(index);
    }
    void close() {
        if (doc.completed.size() % 256 == 0) check_cancel(cancel);
        ++pos;
        doc.completed.push_back(stack.back().node);
        stack.pop_back();
    }
public:
    Parser(const std::u32string& text, std::size_t depth, const std::atomic<bool>* token)
        : source(text), max_depth(depth), cancel(token) {}
    Document run() {
        check_cancel(cancel);
        trivia();
        value();
        while (!stack.empty()) {
            trivia();
            if (pos == source.size()) throw ParseError("Unclosed container", pos);
            const auto index = stack.back().node;
            const auto phase = stack.back().phase;
            const bool object = doc.nodes[index].kind == Kind::object;
            const auto end = object ? U'}' : U']';
            const auto c = peek();
            if (phase == Phase::first || phase == Phase::key) {
                if (c == end) { close(); continue; }
                if (object) {
                    doc.nodes[index].key_positions.push_back(pos);
                    auto text = key();
                    doc.nodes[index].keys.push_back(std::move(text));
                    stack.back().phase = Phase::colon;
                } else {
                    stack.back().phase = Phase::comma;
                    value();
                }
            } else if (phase == Phase::colon) {
                if (!take(U':')) throw ParseError("Expected ':'", pos);
                stack.back().phase = Phase::value;
            } else if (phase == Phase::value) {
                stack.back().phase = Phase::comma;
                value();
            } else {
                if (c == end) close();
                else if (take(U',')) stack.back().phase = Phase::key;
                else throw ParseError("Expected ',' or closing delimiter", pos);
            }
        }
        trivia();
        if (pos != source.size()) throw ParseError("Extra data", pos);
        return std::move(doc);
    }
};
}  // namespace
Document parse(const std::u32string& source, std::size_t max_depth,
               const std::atomic<bool>* cancel) {
    return Parser(source, max_depth, cancel).run();
}
}  // namespace cjson5

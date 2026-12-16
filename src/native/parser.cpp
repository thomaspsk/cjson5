#include "parser.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <utility>

namespace cjson5 {
namespace {
enum class Phase { first, key, colon, value, comma };
struct Frame { ParsedNode node; Phase phase; Key pending; };
bool digit(char32_t c) { return c >= U'0' && c <= U'9'; }
int hex(char32_t c) {
    if (digit(c)) return static_cast<int>(c - U'0');
    if (c >= U'a' && c <= U'f') return static_cast<int>(c - U'a' + 10);
    if (c >= U'A' && c <= U'F') return static_cast<int>(c - U'A' + 10);
    return -1;
}
class Parser {
    ParsedDocument doc;
    std::u32string& source = doc.source;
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
    std::size_t string() {
        const auto quote = source[pos++];
        const auto start = pos;
        auto write = start;
        while (pos < source.size()) {
            poll();
            const auto at = pos;
            auto c = source[pos++];
            if (c == quote) return write - start;
            if (c == U'\r' || c == U'\n') throw ParseError("Unescaped line break", at);
            if (c != U'\\') {
                if ((c == 0x2028 || c == 0x2029) && doc.raw_separator == std::u32string::npos)
                    doc.raw_separator = at;
                // Escapes only shorten the token. Leave plain runs untouched
                // until the write cursor falls behind the read cursor.
                if (write != at) source[write] = c;
                ++write;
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
            source[write++] = c;
        }
        throw ParseError("Unterminated string", pos);
    }
    std::size_t key() {
        if (peek() == U'\'' || peek() == U'"') return string();
        const auto start = pos;
        auto write = start;
        while (pos < source.size()) {
            poll();
            const auto at = pos;
            auto c = source[pos];
            if (c == U'\\') {
                ++pos;
                if (!take(U'u')) throw ParseError("Expected identifier Unicode escape", pos);
                c = hex_escape(4);
                if (!(write == start ? identifier_start(c) : identifier_part(c)))
                    throw ParseError("Invalid escaped identifier character", at);
            } else {
                if (!(write == start ? identifier_start(c) : identifier_part(c))) break;
                ++pos;
            }
            if (write != at || source[at] != c) source[write] = c;
            ++write;
        }
        if (write == start) throw ParseError("Expected object key", pos);
        return write - start;
    }
    template<std::size_t N>
    bool word(const char32_t (&text)[N]) {
        // Compare the literal in place, preserving the EOF position for prefixes.
        if (peek() != text[0]) return false;
        constexpr auto length = N - 1;
        const auto count = std::min(length, source.size() - pos);
        if (source.compare(pos, count, text, count) != 0) return false;
        if (count < length) throw ParseError("Incomplete token", source.size());
        pos += length;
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
    void value() {
        if (pos == source.size()) throw ParseError("Expected value", pos);
        const auto start = pos;
        const auto c = peek();
        if ((doc.nodes.size() + stack.size()) % 256 == 0) check_cancel(cancel);
        ParsedNode node{Kind::null, start, 0, {}};
        if (!stack.empty()) {
            auto& parent = stack.back();
            ++parent.node.size;
            node.key = parent.pending;
        }
        const bool container = c == U'{' || c == U'[';
        if (container) {
            if (stack.size() >= max_depth) throw DepthError(pos, stack.size() + 1);
            node.kind = c == U'{' ? Kind::object : Kind::array;
            ++pos;
        } else if (c == U'\'' || c == U'"') {
            node.kind = Kind::string;
            node.size = string();
        } else if (word(U"true") || word(U"false")) {
            node.kind = Kind::boolean;
            node.size = pos - start;
        } else if (word(U"null")) node.kind = Kind::null;
        else if (c == U'+' || c == U'-' || c == U'.' || digit(c) || c == U'I' || c == U'N') {
            node.kind = number();
            node.size = pos - start;
        } else throw ParseError("Expected value", pos);
        if (container) stack.push_back({node, Phase::first, {}});
        else doc.nodes.push_back(node);
    }
    void close() {
        if (doc.nodes.size() % 256 == 0) check_cancel(cancel);
        ++pos;
        doc.nodes.push_back(stack.back().node);
        stack.pop_back();
    }
public:
    Parser(std::u32string&& text, std::size_t depth, const std::atomic<bool>* token)
        : max_depth(depth), cancel(token) { source = std::move(text); }
    ParsedDocument run() {
        check_cancel(cancel);
        trivia();
        value();
        while (!stack.empty()) {
            trivia();
            if (pos == source.size()) throw ParseError("Unclosed container", pos);
            const auto phase = stack.back().phase;
            const bool object = stack.back().node.kind == Kind::object;
            const auto end = object ? U'}' : U']';
            const auto c = peek();
            if (phase == Phase::first || phase == Phase::key) {
                if (c == end) { close(); continue; }
                if (object) {
                    const auto start = pos;
                    stack.back().pending = {start, key()};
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
TextView view(const std::u32string& source, std::size_t start, std::size_t length) {
    if (start > source.size() || length > source.size() - start)
        throw std::out_of_range("Invalid parsed text span");
    return {source.data() + start, length};
}
}  // namespace

TextView ParsedDocument::text(const ParsedNode& node) const {
    if (node.container() || node.pos >= source.size())
        throw std::invalid_argument("Invalid parsed text node");
    return view(source, node.pos + (node.kind == Kind::string), node.size);
}
TextView ParsedDocument::key(const ParsedNode& node) const {
    const auto first = source.at(node.key.pos);
    const bool quoted = first == U'"' || first == U'\'';
    return view(source, node.key.pos + quoted, node.key.length);
}
ParsedDocument parse(std::u32string&& source, std::size_t max_depth,
                     const std::atomic<bool>* cancel) {
    return Parser(std::move(source), max_depth, cancel).run();
}
ParsedDocument parse(const std::u32string& source, std::size_t max_depth,
                     const std::atomic<bool>* cancel) {
    // Native callers such as encoder validation retain their original text.
    // Keep the copy cancellable for large literals.
    check_cancel(cancel);
    std::u32string owned;
    owned.reserve(source.size());
    for (std::size_t at = 0; at < source.size(); at += 65536) {
        check_cancel(cancel);
        owned.append(source, at, std::min<std::size_t>(65536, source.size() - at));
    }
    return parse(std::move(owned), max_depth, cancel);
}
}  // namespace cjson5

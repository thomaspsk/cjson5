#include "parser.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <cstring>
#include <utility>

namespace cjson5 {
namespace {
enum class Phase { first, key, comma };
struct Frame { ParsedNode node; Phase phase; Key pending; std::size_t slot; };

template<class Char> class InputView {
    const Char* text = nullptr;
    std::size_t length = 0;
public:
    InputView() = default;
    InputView(const Char* data, std::size_t size) : text(data), length(size) {}
    const Char* data() const { return text; }
    const Char* begin() const { return text; }
    const Char* end() const { return text + length; }
    std::size_t size() const { return length; }
    Char operator[](std::size_t index) const { return text[index]; }
    Char at(std::size_t index) const {
        if (index >= length) throw std::out_of_range("Invalid source index");
        return text[index];
    }
};

// General conversion consumes completed children in postorder. The compact
// path reserves a container entry at open and fills its count at close.
template<class Char>
std::size_t record(ParsedDocument& doc, const ParsedNode& node, InputView<Char>) {
    if (!node.container()) doc.nodes.push_back(node);
    return 0;
}
void complete(ParsedDocument& doc, const Frame& frame) {
    doc.nodes.push_back(frame.node);
}
void escaped_unit(ParsedDocument&, char32_t) {}
template<class Char>
void escaped_unit(CompactDocument<Char>& doc, char32_t c) {
    if (sizeof(Char) == 1 && c > 127) doc.ascii_escapes = false;
}
template<class Char>
std::size_t record(CompactDocument<Char>& doc, const ParsedNode& node, InputView<Char> source) {
    static_assert(static_cast<unsigned>(Kind::null) < 8, "Too many compact node kinds");
    // Avoid growing large vectors one doubling at a time. Only speculate
    // after seeing a few hundred entries and cap the estimate at 4 MiB.
    if (doc.nodes.size() >= 255 && doc.nodes.capacity() <= 256)
        doc.nodes.reserve(std::min<std::size_t>(source.size() / 4, 512 * 1024));
    if (node.key.pos != std::u32string::npos) {
        const auto first = source.at(node.key.pos);
        const auto start = node.key.pos + (first == U'"' || first == U'\'');
        doc.nodes.push_back({static_cast<std::uint32_t>(start),
            static_cast<unsigned>(Kind::string), static_cast<unsigned>(node.key.length)});
    }
    const auto slot = doc.nodes.size();
    doc.nodes.push_back({static_cast<std::uint32_t>(node.pos + (node.kind == Kind::string)),
        static_cast<unsigned>(node.kind), static_cast<unsigned>(node.size)});
    return slot;
}
template<class Char>
void complete(CompactDocument<Char>& doc, const Frame& frame) {
    doc.nodes.at(frame.slot).size = static_cast<unsigned>(frame.node.size);
}
bool digit(char32_t c) { return c >= U'0' && c <= U'9'; }
bool surrogate(char32_t c) { return c >= 0xd800 && c <= 0xdfff; }
bool key_character(char32_t c, bool first) {
    if (c < 128)
        return (c >= U'A' && c <= U'Z') || (c >= U'a' && c <= U'z') ||
               c == U'_' || c == U'$' || (!first && digit(c));
    return first ? identifier_start(c) : identifier_part(c);
}
int hex(char32_t c) {
    if (digit(c)) return static_cast<int>(c - U'0');
    if (c >= U'a' && c <= U'f') return static_cast<int>(c - U'a' + 10);
    if (c >= U'A' && c <= U'F') return static_cast<int>(c - U'A' + 10);
    return -1;
}
template<class Document, bool Strict = false>
class Parser {
    Document doc;
    using Source = decltype(doc.source);
    InputView<typename Source::value_type> source;
    const std::size_t max_depth;
    const std::atomic<bool>* cancel;
    static constexpr bool strict = Strict;
    const bool source_escapes;
    std::size_t next_check = 0;
    void poll() {
        if (cancel && pos >= next_check) {
            check_cancel(cancel);
            next_check = pos + 65536;
        }
    }
    std::size_t pos = 0;
    std::vector<Frame> stack;

    char32_t unit(std::size_t at) const {
        return sizeof(typename Source::value_type) == 1 ?
            static_cast<unsigned char>(source[at]) : static_cast<char32_t>(source[at]);
    }
    char32_t peek() const { return pos < source.size() ? unit(pos) : U'\0'; }
    bool take(char32_t c) {
        if (pos < source.size() && unit(pos) == c) { ++pos; return true; }
        return false;
    }
    void trivia() {
        while (pos < source.size()) {
            poll();
            const char32_t c = unit(pos);
            if (c == U' ' || c == U'\t' || c == U'\r' || c == U'\n' ||
                (!strict && ((c >= U'\t' && c <= U'\r') || (c >= 128 && whitespace(c))))) ++pos;
            else if (!strict && c == U'/' && source.size() - pos >= 2) {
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
        const char32_t quote = source[pos++];
        if (strict && quote != U'"') throw ParseError("Expected double-quoted string", pos - 1);
        const auto start = pos;
        // For unescaped runs in an ASCII source, find
        // the quote in libc and check control characters in a vectorizable pass.
        if (sizeof(typename Source::value_type) == 1) {
            const auto* begin = reinterpret_cast<const char*>(source.data()) + pos;
            const auto* end = static_cast<const char*>(std::memchr(begin, static_cast<int>(quote), source.size() - pos));
            const auto length = end ? static_cast<std::size_t>(end - begin) : source.size() - pos;
            if (!source_escapes || !std::memchr(begin, '\\', length)) {
                unsigned invalid = 0;
                if (strict) {
                    for (std::size_t i = 0; i < length; ++i) invalid |= static_cast<unsigned char>(begin[i]) < 0x20;
                } else {
                    for (std::size_t i = 0; i < length; ++i) invalid |= begin[i] == '\r' || begin[i] == '\n';
                }
                if (invalid) {
                    for (std::size_t i = 0; i < length; ++i)
                        if (strict ? static_cast<unsigned char>(begin[i]) < 0x20 : begin[i] == '\r' || begin[i] == '\n')
                            throw ParseError("Unescaped control character", pos + i);
                }
                pos += length;
                if (!end) throw ParseError("Unterminated string", pos);
                ++pos;
                return length;
            }
        }
        if (sizeof(typename Source::value_type) > 1 && !source_escapes) {
            const auto begin = source.begin() + pos;
            const auto end = std::find(begin, source.end(), quote);
            {
                unsigned flags = 0;
                for (auto it = begin; it != end; ++it) {
                    const auto c = static_cast<char32_t>(*it);
                    flags |= (strict ? c < 0x20 : c == U'\r' || c == U'\n') |
                        ((!strict && (c == 0x2028 || c == 0x2029)) ? 2u : 0u) |
                        ((strict && surrogate(c)) ? 4u : 0u);
                }
                if (flags) {
                    for (auto it = begin; it != end; ++it) {
                        const auto c = static_cast<char32_t>(*it);
                        const auto at = static_cast<std::size_t>(it - source.begin());
                        if (strict ? c < 0x20 : c == U'\r' || c == U'\n')
                            throw ParseError("Unescaped control character", at);
                        if (strict && surrogate(c)) throw ParseError("Unpaired surrogate", at);
                        if (!strict && (c == 0x2028 || c == 0x2029) && doc.raw_separator == std::u32string::npos)
                            doc.raw_separator = at;
                    }
                }
                pos = static_cast<std::size_t>(end - source.begin());
                if (end == source.end()) throw ParseError("Unterminated string", pos);
                ++pos;
                return static_cast<std::size_t>(end - begin);
            }
        }
        auto write = start;
        while (pos < source.size()) {
            // Start with scalar work: short strings and dense escapes should
            // not pay for a block lookahead. An unchanged read/write gap proves
            // this block was plain; only then speculate on further plain runs.
            constexpr std::size_t block = 32;
            const auto scalar_end = pos + std::min(block, source.size() - pos);
            const auto gap = pos - write;
            while (pos < scalar_end) {
                poll();
                const auto at = pos;
                char32_t c = unit(pos++);
                if (c == quote) return write - start;
                if (c == U'\r' || c == U'\n') throw ParseError("Unescaped line break", at);
                if (strict && c < 0x20) throw ParseError("Unescaped control character", at);
                if (c != U'\\') {
                    if (strict && surrogate(c)) throw ParseError("Unpaired surrogate", at);
                    if ((c == 0x2028 || c == 0x2029) && !strict && doc.raw_separator == std::u32string::npos)
                        doc.raw_separator = at;
                    // Escapes only shorten the token. Leave plain runs untouched
                    // until the write cursor falls behind the read cursor.
                    if (write != at) doc.source[write] = static_cast<typename Source::value_type>(c);
                    ++write;
                    continue;
                }
                if (pos == source.size()) throw ParseError("Incomplete escape", pos);
                c = unit(pos++);
                if (line_end(c) && !strict) {
                    if (c == U'\r') take(U'\n');
                    continue;
                }
                if (strict && c != U'"' && c != U'\\' && c != U'/' && c != U'b' &&
                    c != U'f' && c != U'n' && c != U'r' && c != U't' && c != U'u')
                    throw ParseError("Invalid JSON escape", pos - 1);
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
                if (strict && surrogate(c)) throw ParseError("Unpaired surrogate", at);
                if ((sizeof(typename Source::value_type) == 1 && c > 0xff) ||
                    (sizeof(typename Source::value_type) == 2 && c > 0xffff)) throw RequiresUnicode();
                escaped_unit(doc, c);
                doc.source[write++] = static_cast<typename Source::value_type>(c);
            }
            if (pos - write != gap) continue;
            while (source.size() - pos >= block) {
                poll();
                unsigned flags = 0;
                for (std::size_t i = 0; i < block; ++i) {
                    const auto c = unit(pos + i);
                    flags |= (c == quote || c == U'\\') |
                        ((strict ? c < 0x20 : c == U'\r' || c == U'\n') ? 2u : 0u) |
                        ((!strict && (c == 0x2028 || c == 0x2029)) ? 4u : 0u) |
                        ((strict && surrogate(c)) ? 8u : 0u);
                }
                // Consume a flagged block scalarly before another lookahead,
                // preserving diagnostic/warning order and linear dense escapes.
                if (flags) break;
                if (write != pos)
                    std::memmove(&doc.source[write], source.data() + pos,
                                 block * sizeof(typename Source::value_type));
                write += block;
                pos += block;
            }
        }
        throw ParseError("Unterminated string", pos);
    }
    std::size_t key() {
        if (peek() == U'\'' || peek() == U'"') return string();
        if (strict) throw ParseError("Expected double-quoted object key", pos);
        const auto start = pos;
        auto write = start;
        while (pos < source.size()) {
            poll();
            const auto at = pos;
            char32_t c = unit(pos);
            if (c == U'\\') {
                ++pos;
                if (!take(U'u')) throw ParseError("Expected identifier Unicode escape", pos);
                c = hex_escape(4);
                if (!key_character(c, write == start))
                    throw ParseError("Invalid escaped identifier character", at);
                escaped_unit(doc, c);
            } else {
                if (!key_character(c, write == start)) break;
                ++pos;
            }
            if ((sizeof(typename Source::value_type) == 1 && c > 0xff) ||
                (sizeof(typename Source::value_type) == 2 && c > 0xffff)) throw RequiresUnicode();
            if (write != at || unit(at) != c)
                doc.source[write] = static_cast<typename Source::value_type>(c);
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
        for (std::size_t i = 0; i < count; ++i)
            if (static_cast<char32_t>(source[pos + i]) != text[i]) return false;
        if (count < length) throw ParseError("Incomplete token", source.size());
        pos += length;
        return true;
    }
    Kind number() {
        if (strict) {
            take(U'-');
            if (!digit(peek())) throw ParseError("Expected JSON number", pos);
        } else if (!take(U'+')) take(U'-');
        if (!strict && (word(U"Infinity") || word(U"NaN"))) return Kind::constant;
        if (take(U'0')) {
            if (!strict && (take(U'x') || take(U'X'))) {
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
            if (start == pos && (strict || start < 2 || !digit(source[start - 2])))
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
        if (cancel && (doc.nodes.size() + stack.size()) % 256 == 0) check_cancel(cancel);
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
        const auto slot = record(doc, node, source);
        if (container) stack.push_back({node, Phase::first, {}, slot});
    }
    void close() {
        if (cancel && doc.nodes.size() % 256 == 0) check_cancel(cancel);
        ++pos;
        complete(doc, stack.back());
        stack.pop_back();
    }
public:
    Parser(Source&& text, std::size_t depth, const std::atomic<bool>* token, bool /*strict_json*/, bool escapes = true)
        : max_depth(depth), cancel(token), source_escapes(escapes) {
        doc.source = std::move(text);
        source = {doc.source.data(), doc.source.size()};
    }
    Parser(BasicTextView<typename Source::value_type> text, std::size_t depth)
        : source(text.data, text.size), max_depth(depth), cancel(nullptr), source_escapes(false) {}
    Parser(const Source& text, const std::atomic<bool>* token)
        : source(text.data(), text.size()), max_depth(0), cancel(token), source_escapes(false) {}
    void literal() {
        check_cancel(cancel);
        const auto c = peek();
        if (word(U"true") || word(U"false") || word(U"null")) {}
        else if (c == U'+' || c == U'-' || c == U'.' || digit(c) || c == U'I' || c == U'N')
            number();
        else throw ParseError("Expected literal", pos);
        if (pos != source.size()) throw ParseError("Extra data", pos);
    }
    Document run() {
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
                if (c == end) {
                    if (strict && phase == Phase::key) throw ParseError("Trailing comma", pos);
                    close(); continue;
                }
                if (object) {
                    const auto start = pos;
                    stack.back().pending = {start, key()};
                    // A member's key, colon and value form one production.
                    // Preserve trivia/EOF checks without revisiting the outer
                    // state dispatch twice for every object member.
                    trivia();
                    if (pos == source.size()) throw ParseError("Unclosed container", pos);
                    if (!take(U':')) throw ParseError("Expected ':'", pos);
                    trivia();
                    if (pos == source.size()) throw ParseError("Unclosed container", pos);
                    stack.back().phase = Phase::comma;
                    value();
                } else {
                    stack.back().phase = Phase::comma;
                    value();
                }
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
template<class Document>
Document parse_owned(decltype(Document{}.source)&& source, std::size_t depth,
                     const std::atomic<bool>* cancel, bool strict, bool escapes = true) {
    if (strict) return Parser<Document, true>(std::move(source), depth, cancel, true, escapes).run();
    return Parser<Document, false>(std::move(source), depth, cancel, false, escapes).run();
}
TextView view(const std::u32string& source, std::size_t start, std::size_t length) {
    if (start > source.size() || length > source.size() - start)
        throw std::out_of_range("Invalid parsed text span");
    return {source.data() + start, length};
}
}  // namespace

CompactDocument<char> parse_ascii(std::string&& source, std::size_t max_depth, bool strict_json) {
    if (source.size() > CompactDocument<char>::max_length)
        throw std::length_error("Input too long for compact representation");
    // Validate the narrower representation before parsing. Accumulate flags
    // so the compiler can check multiple bytes per iteration.
    unsigned flags = 0;
    for (const unsigned char c : source)
        flags |= (c & 0x80) | (c == '\\');
    if (flags & 0x80) throw std::invalid_argument("Expected ASCII");
    return parse_owned<CompactDocument<char>>(std::move(source), max_depth, nullptr, strict_json, (flags & 1) != 0);
}
CompactDocument<char> parse_unescaped(BasicTextView<char> source, std::size_t max_depth, bool strict_json) {
    if (source.size > CompactDocument<char>::max_length)
        throw std::length_error("Input too long for compact representation");
    if (source.size && std::memchr(source.data, '\\', source.size))
        throw std::invalid_argument("Expected unescaped input");
    if (strict_json) return Parser<CompactDocument<char>, true>(source, max_depth).run();
    return Parser<CompactDocument<char>, false>(source, max_depth).run();
}
CompactDocument<char> parse_latin1(std::string&& source, std::size_t max_depth, bool strict_json) {
    if (source.size() > CompactDocument<char>::max_length)
        throw std::length_error("Input too long for compact representation");
    const bool escaped = source.find('\\') != std::string::npos;
    return parse_owned<CompactDocument<char>>(std::move(source), max_depth, nullptr, strict_json, escaped);
}
CompactDocument<char16_t> parse_bmp(std::u16string&& source, std::size_t max_depth, bool strict_json) {
    if (source.size() > CompactDocument<char16_t>::max_length)
        throw std::length_error("Input too long for compact representation");
    const bool escaped = source.find(u'\\') != std::u16string::npos;
    return parse_owned<CompactDocument<char16_t>>(std::move(source), max_depth, nullptr, strict_json, escaped);
}
CompactDocument<char32_t> parse_compact(std::u32string&& source, std::size_t max_depth, bool strict_json) {
    // All offsets, token lengths and child counts are bounded by source length.
    if (source.size() > CompactDocument<char32_t>::max_length)
        throw std::length_error("Input too long for compact representation");
    const bool escaped = source.find(U'\\') != std::u32string::npos;
    return parse_owned<CompactDocument<char32_t>>(std::move(source), max_depth, nullptr, strict_json, escaped);
}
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
                     const std::atomic<bool>* cancel, bool strict_json) {
    return parse_owned<ParsedDocument>(std::move(source), max_depth, cancel, strict_json);
}
ParsedDocument parse(const std::u32string& source, std::size_t max_depth,
                     const std::atomic<bool>* cancel, bool strict_json) {
    // Native callers such as encoder validation retain their original text.
    // Keep the copy cancellable for large literals.
    check_cancel(cancel);
    std::u32string owned;
    owned.reserve(source.size());
    for (std::size_t at = 0; at < source.size(); at += 65536) {
        check_cancel(cancel);
        owned.append(source, at, std::min<std::size_t>(65536, source.size() - at));
    }
    return parse(std::move(owned), max_depth, cancel, strict_json);
}
void validate_literal(const std::u32string& source, const std::atomic<bool>* cancel) {
    Parser<ParsedDocument>(source, cancel).literal();
}
}  // namespace cjson5

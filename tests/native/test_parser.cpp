#include "parser.hpp"
#include "unicode.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <random>
#include <utility>

namespace {
void require(bool condition) {
    if (!condition) { std::cerr << "Native parser check failed\n"; std::exit(1); }
}
void rejected(const std::u32string& text) {
    try { cjson5::parse(text); }
    catch (const cjson5::ParseError&) { return; }
    require(false);
}
std::u32string copy(cjson5::TextView view) {
    return {view.data, view.size};
}
template<class Char>
void compare_entries(const cjson5::ParsedDocument& full,
                     const cjson5::CompactDocument<Char>& compact) {
    require(full.raw_separator == compact.raw_separator);
    std::vector<const cjson5::ParsedNode*> order;
    for (const auto& node : full.nodes) order.push_back(&node);
    std::sort(order.begin(), order.end(), [](const auto* a, const auto* b) {
        return a->pos < b->pos;
    });
    std::size_t index = 0;
    auto check_text = [&](cjson5::TextView expected, const auto& entry) {
        const auto actual = compact.text(entry);
        require(actual.size == expected.size);
        for (std::size_t i = 0; i < actual.size; ++i)
            require((sizeof(Char) == 1 ? static_cast<unsigned char>(actual.data[i]) :
                    static_cast<char32_t>(actual.data[i])) == expected.data[i]);
    };
    for (const auto* node : order) {
        if (node->key.pos != std::u32string::npos) {
            const auto& key = compact.nodes.at(index++);
            require(key.kind() == cjson5::Kind::string);
            check_text(full.key(*node), key);
        }
        const auto& entry = compact.nodes.at(index++);
        require(entry.kind() == node->kind && entry.size == node->size);
        require(entry.pos == node->pos + (node->kind == cjson5::Kind::string));
        if (!node->container()) check_text(full.text(*node), entry);
    }
    require(index == compact.nodes.size());
}
void attempt(const std::u32string& text, bool strict = false) {
    bool literal = false;
    const bool plain = std::all_of(text.begin(), text.end(), [](char32_t c) {
        return c < 128;
    });
    std::size_t error = std::u32string::npos;
    cjson5::ParsedDocument doc;
    try {
        doc = cjson5::parse(text, 512, nullptr, strict);
        const auto& root = doc.nodes.back();
        literal = doc.nodes.size() == 1 && !root.container() &&
            root.kind != cjson5::Kind::string && root.pos == 0 &&
            (root.kind == cjson5::Kind::null ? text == U"null" : root.size == text.size());
        std::vector<const cjson5::ParsedNode*> values;
        for (const auto& node : doc.nodes) {
            require(node.pos < text.size());
            if (node.container()) {
                require(node.size <= values.size());
                const auto first = values.size() - node.size;
                auto previous = node.pos;
                for (auto j = first; j < values.size(); ++j) {
                    const auto& child = *values[j];
                    require(child.pos > previous);
                    if (node.kind == cjson5::Kind::object) {
                        require(child.key.pos > previous && child.key.pos < child.pos);
                        require(doc.key(child).size <= child.pos - child.key.pos);
                    } else require(child.key.pos == std::u32string::npos);
                    previous = child.pos;
                }
                values.resize(first);
            } else require(doc.text(node).size <= text.size() - node.pos);
            values.push_back(&node);
        }
        require(values.size() == 1 && values[0]->key.pos == std::u32string::npos);
    } catch (const cjson5::ParseError& e) { require(e.pos <= text.size()); error = e.pos; }
    auto compare = [&](auto parse) {
        try {
            const auto compact = parse();
            require(error == std::u32string::npos);
            compare_entries(doc, compact);
        } catch (const cjson5::ParseError& e) { require(error == e.pos); }
    };
    compare([&]{ return cjson5::parse_compact(std::u32string(text), 512, strict); });
    if (plain) {
        try { compare([&]{ return cjson5::parse_ascii(std::string(text.begin(), text.end()), 512, strict); }); }
        catch (const cjson5::RequiresUnicode&) {}  // Binding retries the already-compared UTF-32 path.
    }
    if (std::all_of(text.begin(), text.end(), [](char32_t c) { return c <= 0xff; })) {
        try { compare([&]{ return cjson5::parse_latin1(std::string(text.begin(), text.end()), 512, strict); }); }
        catch (const cjson5::RequiresUnicode&) {}
        if (text.find(U'\\') == std::u32string::npos) {
            const std::string input(text.begin(), text.end());
            compare([&] {
                auto borrowed = cjson5::parse_unescaped({input.data(), input.size()}, 512, strict);
                require(borrowed.source.empty());
                require(std::equal(input.begin(), input.end(), text.begin(),
                    [](unsigned char a, char32_t b) { return a == b; }));
                borrowed.source = input;  // Reuse the owned-span comparison below.
                return borrowed;
            });
        }
    }
    if (std::all_of(text.begin(), text.end(), [](char32_t c) { return c <= 0xffff; })) {
        try { compare([&]{ return cjson5::parse_bmp(std::u16string(text.begin(), text.end()), 512, strict); }); }
        catch (const cjson5::RequiresUnicode&) {}
    }
    if (strict) return;
    bool accepted = false;
    try { cjson5::validate_literal(text); accepted = true; }
    catch (const cjson5::ParseError&) {}
    require(accepted == literal);
}
}  // namespace
int main() {
    // Strict JSON requires Unicode scalar values; JSON5 keeps its documented
    // isolated-surrogate policy. Escaped pairs still combine into one scalar.
    for (const auto spelling : {U"\"\\ud800\"", U"\"\\udfff\"", U"\"\\ud800x\\udc00\""}) {
        const std::u32string text(spelling);
        require(cjson5::parse(text).nodes.size() == 1);
        try { cjson5::parse(text, 512, nullptr, true); require(false); }
        catch (const cjson5::ParseError& error) { require(error.pos == 1); }
        attempt(text); attempt(text, true);
    }
    for (const auto code : {0xd800u, 0xdbffu, 0xdc00u, 0xdfffu}) {
        const auto value = U"\"" + std::u32string(1, static_cast<char32_t>(code)) + U"\"";
        for (const auto& text : {value, U"{" + value + U":0}"}) {
            require(!cjson5::parse(text).nodes.empty());
            try { cjson5::parse(text, 512, nullptr, true); require(false); }
            catch (const cjson5::ParseError& error) { require(error.pos == (text[0] == U'{' ? 2u : 1u)); }
            attempt(text); attempt(text, true);
        }
    }
    for (const auto text : {U"\"\\ud800\\udc00\"", U"\"\\udbff\\udfff\"", U"\"\U00010000\U0010ffff\""}) {
        require(cjson5::parse(text, 512, nullptr, true).nodes.size() == 1);
        attempt(text, true);
    }
    // Borrowed input need not be NUL-terminated, and Latin-1 identifier scans
    // must never write to it (including on hosts where plain char is signed).
    const char input[] = {'{', static_cast<char>(0xe9), ':', '1', '}'};
    const auto borrowed = cjson5::parse_unescaped({input, sizeof(input)});
    require(borrowed.source.empty() && borrowed.nodes.at(0).size == 1);
    const auto key = borrowed.text({input, sizeof(input)}, borrowed.nodes.at(1));
    require(key.size == 1 && static_cast<unsigned char>(key.data[0]) == 0xe9);
    const std::string escaped = "\"\\n\"";
    try { cjson5::parse_unescaped({escaped.data(), escaped.size()}); require(false); }
    catch (const std::invalid_argument&) {}
    // ASY-06/07: cancellation and fresh-call recovery share native error cleanup.
    std::atomic<bool> cancel{true};
    try { cjson5::parse(U"/* large scans use this same token */[1]", 512, &cancel); require(false); }
    catch (const cjson5::Cancelled&) {}
    try { cjson5::validate_literal(U"1", &cancel); require(false); }
    catch (const cjson5::Cancelled&) {}
    cancel.store(false);
    require(cjson5::parse(U"[1]", 512, &cancel).nodes.size() == 2);
    for (const auto text : {U"null", U"true", U"false", U"-0Xff", U"+1", U"1.",
                            U".5", U"-0e0", U"1.e+2", U"+Infinity", U"-NaN",
                            U"1/*c*/", U"/*c*/1", U" 1", U"1 ", U"'1'", U"[]",
                            U"1e+", U"+", U"0x", U"01", U"undefined"})
        attempt(text);
    const std::u32string json = U"{\"x\":[0,-1,1.2e+3,true,null,\"a\\n\\uD83D\\uDE00\"],\"π\":\"x\u2028y\"}";
    for (std::size_t n = 0; n <= json.size(); ++n) attempt(json.substr(0, n), true);
    require(cjson5::parse(json, 512, nullptr, true).raw_separator == std::u32string::npos);
    for (const auto text : {U"{a:1}", U"[1,]", U"{'x':0}", U"0x1", U"+1", U".1", U"1.",
                            U"NaN", U"-Infinity", U"/*hi*/1", U"\v1", U"\"\\x41\"", U"\"\t\""}) {
        try { cjson5::parse(text, 512, nullptr, true); require(false); }
        catch (const cjson5::ParseError&) {}
        attempt(text, true);
    }
    // SAFE-01/02: independent of Python, including cleanup after parse failures.
    auto parsed = cjson5::parse(U"/*c*/{'a': [[], {}], '\\u0062': {},}//tail");
    const auto moved = std::move(parsed);
    const auto& nodes = moved.nodes;
    require(nodes.size() == 5);
    require(nodes[4].kind == cjson5::Kind::object && nodes[4].size == 2);
    require(nodes[2].kind == cjson5::Kind::array && nodes[2].size == 2);
    require(copy(moved.key(nodes[2])) == U"a" && copy(moved.key(nodes[3])) == U"b");
    const auto scalar = cjson5::parse(U"-0xFF");
    require(scalar.nodes[0].kind == cjson5::Kind::integer && copy(scalar.text(scalar.nodes[0])) == U"-0xFF");
    const auto pair = cjson5::parse(U"'\\uD83D\\uDE00'");
    require(copy(pair.text(pair.nodes[0])) == U"\U0001f600");
    require(cjson5::parse(U"'x\u2028y\u2029'").raw_separator == 2);
    auto small = cjson5::parse(U"'x'");
    const auto relocated = std::move(small);
    require(copy(relocated.text(relocated.nodes[0])) == U"x");
    const std::u32string original = U"{\\u0061bc:'a\\0b', c:123}";
    const auto spans = cjson5::parse(original);
    require(copy(spans.key(spans.nodes[0])) == U"abc");
    require(copy(spans.text(spans.nodes[0])) == std::u32string(U"a\0b", 3));
    require(spans.text(spans.nodes[1]).data == spans.source.data() + original.find(U"123"));
    require(original[1] == U'\\');
    for (const auto& invalid : {std::string("'\\u1234'"), std::string("'\xff'")}) {
        try { cjson5::parse_ascii(std::string(invalid)); require(false); }
        catch (const std::invalid_argument&) {}
    }
    const auto escaped_ascii = cjson5::parse_ascii(std::string("{\"\\u0061\":\"\\n\\t\\u0000\"}"), 512, true);
    require(escaped_ascii.nodes.size() == 3);
    require(escaped_ascii.text(escaped_ascii.nodes[2]).size == 3);
    require(escaped_ascii.ascii_escapes);
    require(!cjson5::parse_ascii(std::string("{\\u00e9:1}")).ascii_escapes);
    require(!cjson5::parse_ascii(std::string("[\"\\x80\"]")).ascii_escapes);
    const std::u32string escapes = U"{\"\\u0061\": [\"\\n\\t\\u0000\", \"\\uD83D\\uDE00\"]}";
    for (std::size_t n = 0; n <= escapes.size(); ++n) {
        attempt(escapes.substr(0, n));
        attempt(escapes.substr(0, n), true);
    }
    const std::u32string ascii = U"/*hi*/{a:['text',null,1.2e+3,true,{}],b:{'x':-0xFF},a:[]}";
    for (std::size_t n = 0; n <= ascii.size(); ++n) attempt(ascii.substr(0, n));
    attempt(std::u32string(512, U'[') + U"0" + std::u32string(512, U']'));
    const std::u32string nul = {U'[', U']', U'\0', U'[', U']'};
    rejected(nul);
    for (const auto text : {U"", U"/*", U"/**", U"[", U"{", U"[}", U"[,]", U"1e+", U"01",
                            U"{\"a\":}", U"[1,,]", U"{} []", U"[]/*", U"'\\x0'", U"'\\01'"}) rejected(text);
    cjson5::parse(std::u32string(512, U'[') + std::u32string(512, U']'));
    rejected(std::u32string(513, U'[') + std::u32string(513, U']'));
    cjson5::parse(std::u32string(10000, U'[') + U"0" + std::u32string(10000, U']'), 10000);
    // Check category table boundaries (also used by the future encoder).
    require(cjson5::identifier_start(U'π') && cjson5::identifier_start(U'\U00010400'));
    require(!cjson5::identifier_start(0x200c) && cjson5::identifier_part(0x200c));
    require(!cjson5::whitespace(0x85) && cjson5::whitespace(0x3000));

    // Bounded plain runs, overlapping unescape writes and flagged block edges.
    for (const char32_t width : {U'a', U'é', U'界', U'🙂'}) {
        for (const std::size_t length : {31u, 32u, 33u, 63u, 64u, 65u, 65537u}) {
            const std::u32string run(length, width);
            for (const auto tail : {U"\\n", U"\\\"", U"\\\\", U"\\u0000", U"\\uD83D\\uDE42",
                                    U"\\uD800", U"\ud7ff", U"\u2028", U"\n", U"\\u12xz"}) {
                const auto text = U"[\"" + run + tail + run + U"\",\"late\\n\"]";
                attempt(text);
                attempt(text, true);
            }
        }
    }
    // All prefix truncations, random lexical inputs and mutations of valid inputs.
    const std::u32string sample = U"/* lead */{\\u0061: [true,false,null,+1,-0xFF,.5,1.e-2,NaN,Infinity,'\\x41\\uD83D\\uDE00',], π: 'x\u2028y',}// end";
    for (std::size_t n = 0; n <= sample.size(); ++n) attempt(sample.substr(0, n));
    const char32_t characters[] = U"{}[],:/'\"*\\ \r\n\t_0129abefnrtuIxN+-.E\0\u2028\ud7ff\ue000\U0001f600";
    const std::u32string alphabet(characters, sizeof(characters) / sizeof(char32_t) - 1);
    std::mt19937 rng(20261214);
    for (int i = 0; i < 20000; ++i) {
        std::u32string text;
        const auto length = rng() % 256;
        for (unsigned j = 0; j < length; ++j) text.push_back(alphabet[rng() % alphabet.size()]);
        attempt(text);
        attempt(text, true);
        text = sample;
        for (unsigned j = 0, n = 1 + rng() % 4; j < n; ++j) {
            const auto at = rng() % text.size();
            if (rng() % 3 == 0) text.erase(at, 1);
            else text[at] = rng() % 2 ? alphabet[rng() % alphabet.size()] : rng() % 0x110000;
        }
        attempt(text);
        attempt(text, true);
    }
    std::cout << "Native checks, prefixes and 80000 seeded JSON5/JSON fuzz/mutation cases passed\n";
}
